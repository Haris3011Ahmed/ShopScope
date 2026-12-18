// Costing module: replays each product's stock history and works out
//   * FIFO cost layers still on the shelf, their value and their age
//   * FIFO cost of goods sold, alongside the moving weighted average
//
// Input (tab-separated, one product block after another, movements in time order):
//   asof     <unix seconds>
//   product  <id> <current stock> <current average cost> <created at, unix seconds>
//   move     <unix seconds> <R|S|T|A|W> <quantity> <unit cost>
//            R = received, S = sold, T = returned by customer,
//            A = stock added by an adjustment (count, found), W = stock written off (damaged, lost, count)
// Output, one line per product:
//   id, opening qty, weighted avg cost, FIFO value, FIFO unit cost, FIFO COGS,
//   average age (days), oldest age (days), qty aged 0-30 / 31-60 / 61-90 / 90+ days, flag
#include "costing_module.h"

#include <fstream>
#include <iostream>
#include <sstream>
#include <string>

#include "common.h"

// Types and helpers private to this module. The anonymous namespace keeps names such as
// Movement or Product from clashing with same-named structs in other modules (one
// definition rule), which would otherwise corrupt memory at link time.
namespace {

enum MovementType { MOVE_RECEIVED, MOVE_SOLD, MOVE_RETURNED, MOVE_ADDED, MOVE_WRITTEN_OFF };

enum CostFlag {
    FLAG_OK,
    FLAG_ESTIMATED_OPENING,  // the opening stock's cost could not be worked back exactly; today's average is used
    FLAG_NEGATIVE_OPENING,   // history does not add up to the current stock
    FLAG_SHORTFALL           // more was sold than the layers held at that moment
};

static const char* flag_name(CostFlag flag) {
    switch (flag) {
        case FLAG_ESTIMATED_OPENING: return "estimated_opening";
        case FLAG_NEGATIVE_OPENING: return "negative_opening";
        case FLAG_SHORTFALL: return "shortfall";
        default: return "ok";
    }
}

struct Movement {
    long long at;
    MovementType type;
    long long quantity;
    Scaled unit_cost;
};

struct ProductHistory {
    long long id;
    long long current_stock;
    Scaled current_avg_cost;
    long long created_at;
    DynArray<Movement>* moves;
};

// One batch of stock received at one cost. Layers form a singly linked queue:
// sales take from the head (oldest first), receipts join at the tail.
struct CostLayer {
    long long quantity;
    Scaled unit_cost;
    long long received_at;
    CostLayer* next;
};

struct LayerQueue {
    CostLayer* head;
    CostLayer* tail;

    LayerQueue() : head(nullptr), tail(nullptr) {}
    ~LayerQueue() {
        while (head != nullptr) pop();
    }
    void push(long long quantity, Scaled unit_cost, long long received_at) {
        if (quantity <= 0) return;
        CostLayer* layer = new CostLayer;
        layer->quantity = quantity;
        layer->unit_cost = unit_cost;
        layer->received_at = received_at;
        layer->next = nullptr;
        if (tail == nullptr) {
            head = tail = layer;
        } else {
            tail->next = layer;
            tail = layer;
        }
    }
    void pop() {
        CostLayer* old = head;
        head = head->next;
        if (head == nullptr) tail = nullptr;
        delete old;
    }
};

const int AGE_BUCKETS = 4;
const long long BUCKET_LIMIT_DAYS[AGE_BUCKETS] = {30, 60, 90, -1};  // -1 = no upper limit
const long long SECONDS_PER_DAY = 86400;

static Scaled rounded_divide(Scaled numerator, long long denominator) {
    if (denominator == 0) return 0;
    return (numerator + denominator / 2) / denominator;
}

// Undo each receipt's effect on the moving average, newest first, to recover the
// average cost of the opening stock. Exact unless costs were edited by hand; if the
// numbers stop making sense, fall back to today's average and flag it as an estimate.
static Scaled opening_average(const ProductHistory& product, CostFlag& flag) {
    Scaled average = product.current_avg_cost;
    long long on_hand = product.current_stock;
    for (std::size_t n = product.moves->size; n > 0; --n) {
        const Movement& move = (*product.moves)[n - 1];
        if (move.type == MOVE_SOLD || move.type == MOVE_WRITTEN_OFF) {
            on_hand += move.quantity;
        } else if (move.type == MOVE_RETURNED || move.type == MOVE_ADDED) {
            on_hand -= move.quantity;  // these go in at the average, so it is unchanged
        } else {
            long long before = on_hand - move.quantity;
            if (before > 0) {
                Scaled undone = rounded_divide(on_hand * average - move.quantity * move.unit_cost, before);
                if (undone < 0) {
                    if (flag == FLAG_OK) flag = FLAG_ESTIMATED_OPENING;
                    return product.current_avg_cost;
                }
                average = undone;
            }
            on_hand = before;
        }
    }
    return average;
}

static void replay(const ProductHistory& product, long long as_of, std::ofstream& out) {
    // Work back from today's stock to what must have been on hand before the first movement.
    long long added = 0, removed = 0;
    for (std::size_t i = 0; i < product.moves->size; ++i) {
        const Movement& move = (*product.moves)[i];
        if (move.type == MOVE_SOLD || move.type == MOVE_WRITTEN_OFF) {
            removed += move.quantity;
        } else {
            added += move.quantity;
        }
    }
    long long opening = product.current_stock - added + removed;
    CostFlag flag = FLAG_OK;
    if (opening < 0) {
        flag = FLAG_NEGATIVE_OPENING;
        opening = 0;
    }

    LayerQueue layers;
    long long on_hand = opening;
    Scaled average = opening_average(product, flag);
    if (opening > 0) {
        // Opening stock was on the shelf no later than the first recorded movement
        // (catalog imports can create the product after its sales history).
        long long opening_at = product.created_at;
        if (product.moves->size > 0 && (*product.moves)[0].at < opening_at) opening_at = (*product.moves)[0].at;
        layers.push(opening, average, opening_at);
    }
    Scaled fifo_cogs = 0;

    for (std::size_t i = 0; i < product.moves->size; ++i) {
        const Movement& move = (*product.moves)[i];
        if (move.type == MOVE_RECEIVED) {
            if (on_hand <= 0) {
                average = move.unit_cost;
            } else {
                average = rounded_divide(on_hand * average + move.quantity * move.unit_cost, on_hand + move.quantity);
            }
            layers.push(move.quantity, move.unit_cost, move.at);
            on_hand += move.quantity;
        } else if (move.type == MOVE_SOLD || move.type == MOVE_WRITTEN_OFF) {
            // Oldest stock leaves first. Only sales count towards cost of goods sold;
            // write-offs leave the shelf the same way but are a loss, not a sale.
            bool is_sale = move.type == MOVE_SOLD;
            long long remaining = move.quantity;
            while (remaining > 0 && layers.head != nullptr) {
                CostLayer* oldest = layers.head;
                long long taken = remaining < oldest->quantity ? remaining : oldest->quantity;
                if (is_sale) fifo_cogs += taken * oldest->unit_cost;
                oldest->quantity -= taken;
                remaining -= taken;
                if (oldest->quantity == 0) layers.pop();
            }
            if (remaining > 0) {
                if (is_sale) fifo_cogs += remaining * average;
                if (flag == FLAG_OK || flag == FLAG_ESTIMATED_OPENING) flag = FLAG_SHORTFALL;
            }
            on_hand -= move.quantity;
        } else {
            // Customer returns and stock found by a count go back on the shelf at the current average cost.
            layers.push(move.quantity, average, move.at);
            on_hand += move.quantity;
        }
    }

    Scaled fifo_value = 0;
    long long fifo_quantity = 0;
    long long weighted_age = 0, oldest_age = 0;
    long long buckets[AGE_BUCKETS] = {0, 0, 0, 0};
    for (CostLayer* layer = layers.head; layer != nullptr; layer = layer->next) {
        long long age = (as_of - layer->received_at) / SECONDS_PER_DAY;
        if (age < 0) age = 0;
        fifo_value += layer->quantity * layer->unit_cost;
        fifo_quantity += layer->quantity;
        weighted_age += layer->quantity * age;
        if (age > oldest_age) oldest_age = age;
        for (int b = 0; b < AGE_BUCKETS; ++b) {
            if (BUCKET_LIMIT_DAYS[b] < 0 || age <= BUCKET_LIMIT_DAYS[b]) {
                buckets[b] += layer->quantity;
                break;
            }
        }
    }
    Scaled fifo_unit = fifo_quantity > 0 ? rounded_divide(fifo_value, fifo_quantity) : 0;
    Scaled average_age_tenths = fifo_quantity > 0 ? rounded_divide(weighted_age * 10, fifo_quantity) : 0;

    out << product.id << '\t' << opening << '\t' << format_scaled(average, 4) << '\t' << format_scaled(fifo_value, 2)
        << '\t' << format_scaled(fifo_unit, 4) << '\t' << format_scaled(fifo_cogs, 2) << '\t'
        << average_age_tenths / 10 << '.' << average_age_tenths % 10 << '\t' << (fifo_quantity > 0 ? oldest_age : 0);
    for (int b = 0; b < AGE_BUCKETS; ++b) out << '\t' << buckets[b];
    out << '\t' << flag_name(flag) << '\n';
}

}  // namespace

int run_costing(int argc, char** argv) {
    if (argc != 4) return EXIT_USAGE;
    std::ifstream in(argv[2]);
    std::ofstream out(argv[3]);
    if (!in || !out) return EXIT_IO;

    long long as_of = 0;
    DynArray<ProductHistory> products;
    std::string line;
    int line_number = 0;
    bool valid = true;

    while (valid && std::getline(in, line)) {
        ++line_number;
        if (!line.empty() && line[line.size() - 1] == '\r') line.erase(line.size() - 1);
        if (line.empty()) continue;
        std::istringstream fields(line);
        std::string kind, a, b, c, d;
        std::getline(fields, kind, '\t');
        std::getline(fields, a, '\t');
        std::getline(fields, b, '\t');
        std::getline(fields, c, '\t');
        std::getline(fields, d, '\t');
        if (kind == "asof") {
            valid = parse_long(a, as_of);
        } else if (kind == "product") {
            ProductHistory product;
            product.moves = new DynArray<Movement>();
            products.push(product);
            ProductHistory& added = products[products.size - 1];
            valid = parse_long(a, added.id) && parse_long(b, added.current_stock) &&
                    parse_scaled(c, added.current_avg_cost) && parse_long(d, added.created_at);
        } else if (kind == "move" && products.size > 0) {
            Movement move;
            std::string type = b;
            if (type == "R") {
                move.type = MOVE_RECEIVED;
            } else if (type == "S") {
                move.type = MOVE_SOLD;
            } else if (type == "T") {
                move.type = MOVE_RETURNED;
            } else if (type == "A") {
                move.type = MOVE_ADDED;
            } else if (type == "W") {
                move.type = MOVE_WRITTEN_OFF;
            } else {
                valid = false;
            }
            valid = valid && parse_long(a, move.at) && parse_long(c, move.quantity) && move.quantity > 0 &&
                    parse_scaled(d, move.unit_cost);
            if (valid) products[products.size - 1].moves->push(move);
        } else {
            valid = false;
        }
    }

    int code = EXIT_OK;
    if (!valid) {
        std::cerr << "Invalid costing input on line " << line_number << "\n";
        code = EXIT_VALIDATION_FAILED;
    } else {
        for (std::size_t i = 0; i < products.size; ++i) replay(products[i], as_of, out);
    }
    for (std::size_t i = 0; i < products.size; ++i) delete products[i].moves;
    return code;
}

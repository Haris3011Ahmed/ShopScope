// Cart module: the till's arithmetic. Python sends the cart at checkout and stores
// exactly what this module returns, so receipts, reports and refunds all agree.
//
// Input (tab-separated):
//   settings <prices include tax 0|1> <cart discount: none|percent|amount> <value> <payment method> <cash tendered or empty>
//   line     <product id> <quantity> <unit price> <line discount %> <tax rate %>
// Output:
//   line     <product id> <quantity> <unit price> <gross> <discount> <amount paid> <tax>
//   total    <gross subtotal> <discount total> <tax total> <amount due> <tendered> <change>
//
// Rules:
//   * Amounts are worked out in whole cents (paisa) so every line adds up to the total.
//   * A line discount is a percentage of that line. A cart discount (a percentage or
//     a fixed amount) is shared across lines in proportion to their value; leftover
//     cents go to the lines with the largest remainders (largest remainder method).
//   * Prices either include tax (tax is the part of the price already paid) or
//     exclude it (tax is added on top), as set for the store.
//   * Cash payments must cover the amount due; change is given back.
#include "cart_module.h"

#include <fstream>
#include <string>

#include "common.h"

// Types and helpers private to this module. The anonymous namespace keeps names such as
// Movement or Product from clashing with same-named structs in other modules (one
// definition rule), which would otherwise corrupt memory at link time.
namespace {

enum CartDiscountKind { DISCOUNT_NONE, DISCOUNT_PERCENT, DISCOUNT_AMOUNT };

const long long MAX_QUANTITY = 100000;
const Scaled MAX_PRICE = 100000000LL * SCALE;
const Scaled HUNDRED_PERCENT = 100 * SCALE;
const int MAX_LINES = 500;

struct CartLine {
    long long product_id;
    long long quantity;
    Scaled unit_price;
    Scaled discount_percent;
    Scaled tax_rate;
    long long gross;          // cents
    long long line_discount;  // cents
    long long cart_share;     // cents of the cart discount given to this line
    long long remainder;      // used while sharing out the cart discount
    long long tax;            // cents
    long long paid;           // cents the customer pays for this line
};

struct CartSettings {
    bool prices_include_tax;
    CartDiscountKind discount_kind;
    Scaled discount_value;
    std::string payment_method;
    bool has_tendered;
    Scaled tendered;
};

static long long to_cents(Scaled value) { return mul_div(value, 1, 100); }
static std::string cents_text(long long cents) { return format_scaled(cents * 100, 2); }

// Sort pointers to lines by remainder, largest first (insertion sort: carts are short).
static void sort_by_remainder(CartLine** order, int count) {
    for (int i = 1; i < count; ++i) {
        CartLine* current = order[i];
        int j = i - 1;
        while (j >= 0 && order[j]->remainder < current->remainder) {
            order[j + 1] = order[j];
            --j;
        }
        order[j + 1] = current;
    }
}

static void share_cart_discount(DynArray<CartLine>& lines, long long discount) {
    long long base = 0;
    for (std::size_t i = 0; i < lines.size; ++i) base += lines[i].gross - lines[i].line_discount;
    if (discount <= 0 || base <= 0) return;
    long long given = 0;
    for (std::size_t i = 0; i < lines.size; ++i) {
        long long weight = lines[i].gross - lines[i].line_discount;
        __int128 exact = static_cast<__int128>(discount) * weight;
        lines[i].cart_share = static_cast<long long>(exact / base);
        lines[i].remainder = static_cast<long long>(exact % base);
        given += lines[i].cart_share;
    }
    // Hand the cents lost to rounding down to the lines with the largest remainders.
    CartLine** order = new CartLine*[lines.size];
    for (std::size_t i = 0; i < lines.size; ++i) order[i] = &lines[i];
    sort_by_remainder(order, static_cast<int>(lines.size));
    for (std::size_t i = 0; given < discount && i < lines.size; ++i) {
        order[i]->cart_share += 1;
        ++given;
    }
    delete[] order;
}

static bool read_settings(DynArray<std::string>& f, CartSettings& settings) {
    if (f.size != 6) return false;
    settings.prices_include_tax = f[1] == "1";
    if (f[2] == "none") {
        settings.discount_kind = DISCOUNT_NONE;
    } else if (f[2] == "percent") {
        settings.discount_kind = DISCOUNT_PERCENT;
    } else if (f[2] == "amount") {
        settings.discount_kind = DISCOUNT_AMOUNT;
    } else {
        return false;
    }
    settings.discount_value = 0;
    if (settings.discount_kind != DISCOUNT_NONE && !parse_scaled(f[3], settings.discount_value)) return false;
    settings.payment_method = trim(f[4]);
    settings.has_tendered = !trim(f[5]).empty();
    settings.tendered = 0;
    if (settings.has_tendered && !parse_scaled(f[5], settings.tendered)) return false;
    return true;
}

}  // namespace

int run_cart(int argc, char** argv) {
    if (argc != 5) return EXIT_USAGE;
    std::ifstream in(argv[2]);
    std::ofstream out(argv[3]);
    std::ofstream errors(argv[4]);
    if (!in || !out || !errors) return EXIT_IO;

    CartSettings settings = {false, DISCOUNT_NONE, 0, "cash", false, 0};
    bool have_settings = false;
    DynArray<CartLine> lines;
    DynArray<std::string> f;
    std::string line;
    int line_number = 0, problems = 0;

    while (std::getline(in, line)) {
        ++line_number;
        if (trim(line).empty()) continue;
        split_tabs(line, f);
        if (f[0] == "settings") {
            have_settings = read_settings(f, settings);
            if (!have_settings) {
                errors << "Line " << line_number << ": the checkout settings are not valid.\n";
                ++problems;
            }
        } else if (f[0] == "line" && f.size == 6) {
            CartLine item = {0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};
            if (!parse_long(f[1], item.product_id) || !parse_long(f[2], item.quantity) ||
                !parse_scaled(f[3], item.unit_price) || !parse_scaled(f[4], item.discount_percent) ||
                !parse_scaled(f[5], item.tax_rate)) {
                errors << "Line " << line_number << ": a cart line is not valid.\n";
                ++problems;
            } else if (item.quantity < 1 || item.quantity > MAX_QUANTITY) {
                errors << "Quantities must be from 1 to " << MAX_QUANTITY << ".\n";
                ++problems;
            } else if (item.unit_price < 0 || item.unit_price > MAX_PRICE) {
                errors << "A price is out of range.\n";
                ++problems;
            } else if (item.discount_percent < 0 || item.discount_percent > HUNDRED_PERCENT) {
                errors << "Line discounts must be from 0% to 100%.\n";
                ++problems;
            } else if (item.tax_rate < 0 || item.tax_rate > HUNDRED_PERCENT) {
                errors << "Tax rates must be from 0% to 100%.\n";
                ++problems;
            } else if (lines.size >= static_cast<std::size_t>(MAX_LINES)) {
                errors << "A sale can have at most " << MAX_LINES << " different products.\n";
                ++problems;
            } else {
                item.gross = to_cents(item.quantity * item.unit_price);
                item.line_discount = mul_div(item.gross, item.discount_percent, HUNDRED_PERCENT);
                lines.push(item);
            }
        } else {
            errors << "Line " << line_number << ": unknown record.\n";
            ++problems;
        }
    }
    if (!have_settings && problems == 0) {
        errors << "The checkout settings are missing.\n";
        ++problems;
    }
    if (lines.size == 0 && problems == 0) {
        errors << "A sale must contain at least one item.\n";
        ++problems;
    }
    if (problems > 0) return EXIT_VALIDATION_FAILED;

    long long after_line_discounts = 0;
    for (std::size_t i = 0; i < lines.size; ++i) after_line_discounts += lines[i].gross - lines[i].line_discount;

    long long cart_discount = 0;
    if (settings.discount_kind == DISCOUNT_PERCENT) {
        if (settings.discount_value < 0 || settings.discount_value > HUNDRED_PERCENT) {
            errors << "The cart discount must be from 0% to 100%.\n";
            return EXIT_VALIDATION_FAILED;
        }
        cart_discount = mul_div(after_line_discounts, settings.discount_value, HUNDRED_PERCENT);
    } else if (settings.discount_kind == DISCOUNT_AMOUNT) {
        cart_discount = to_cents(settings.discount_value);
        if (cart_discount < 0 || cart_discount > after_line_discounts) {
            errors << "The cart discount cannot be more than the cart total.\n";
            return EXIT_VALIDATION_FAILED;
        }
    }
    share_cart_discount(lines, cart_discount);

    long long gross_total = 0, discount_total = 0, tax_total = 0, due = 0;
    for (std::size_t i = 0; i < lines.size; ++i) {
        CartLine& item = lines[i];
        long long net = item.gross - item.line_discount - item.cart_share;
        if (settings.prices_include_tax) {
            item.tax = mul_div(net, item.tax_rate, HUNDRED_PERCENT + item.tax_rate);
            item.paid = net;
        } else {
            item.tax = mul_div(net, item.tax_rate, HUNDRED_PERCENT);
            item.paid = net + item.tax;
        }
        gross_total += item.gross;
        discount_total += item.line_discount + item.cart_share;
        tax_total += item.tax;
        due += item.paid;
    }

    long long tendered = due, change = 0;
    if (settings.payment_method == "cash" && settings.has_tendered) {
        tendered = to_cents(settings.tendered);
        if (tendered < due) {
            errors << "Cash received (" << cents_text(tendered) << ") is less than the amount due ("
                   << cents_text(due) << ").\n";
            return EXIT_VALIDATION_FAILED;
        }
        change = tendered - due;
    }

    for (std::size_t i = 0; i < lines.size; ++i) {
        const CartLine& item = lines[i];
        out << "line\t" << item.product_id << '\t' << item.quantity << '\t' << format_scaled(item.unit_price, 2) << '\t'
            << cents_text(item.gross) << '\t' << cents_text(item.line_discount + item.cart_share) << '\t'
            << cents_text(item.paid) << '\t' << cents_text(item.tax) << '\n';
    }
    out << "total\t" << cents_text(gross_total) << '\t' << cents_text(discount_total) << '\t' << cents_text(tax_total)
        << '\t' << cents_text(due) << '\t' << cents_text(tendered) << '\t' << cents_text(change) << '\n';
    return EXIT_OK;
}

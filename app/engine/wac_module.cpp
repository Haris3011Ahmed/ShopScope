// Weighted-average cost module: works out the new average unit cost of each
// product after stock is received (one purchase, or every line of a purchase order).
//
// Example: 10 units on hand at 100 each, 10 more bought at 120:
//     (10 * 100 + 10 * 120) / (10 + 10) = 110 per unit.
//
// Input, one receipt per line (tab-separated):
//     <product id> <stock before> <average cost before> <quantity received> <unit cost>
// When a product appears again further down, its stock and average carry on from
// the previous line (the "before" columns of the later line are ignored), so a
// purchase order that lists the same product twice is costed correctly.
// Output, one line per input line:
//     <product id> <stock after> <average cost after, 4 decimals>
#include "wac_module.h"

#include <fstream>
#include <string>

#include "common.h"

// Types and helpers private to this module. The anonymous namespace keeps names such as
// Movement or Product from clashing with same-named structs in other modules (one
// definition rule), which would otherwise corrupt memory at link time.
namespace {

// Running state of one product while the file is processed.
struct ProductCost {
    long long id;
    long long stock;
    Scaled average;
};

// Linear search: purchase orders hold a handful of lines, so this is the simplest choice.
static ProductCost* find_product(DynArray<ProductCost>& seen, long long id) {
    for (std::size_t i = 0; i < seen.size; ++i) {
        if (seen[i].id == id) return &seen[i];
    }
    return nullptr;
}

// Same rules as the Python version it replaces:
//   nothing received      -> average unchanged
//   nothing on hand before -> average is the new unit cost
//   otherwise              -> quantity-weighted average, rounded half up to 4 decimals
static Scaled new_average(long long stock, Scaled average, long long quantity, Scaled unit_cost) {
    if (quantity == 0) return average;
    if (stock == 0) return unit_cost;
    Scaled total = stock * average + quantity * unit_cost;
    return mul_div(total, 1, stock + quantity);
}

}  // namespace

int run_wac(int argc, char** argv) {
    if (argc != 5) return EXIT_USAGE;
    std::ifstream in(argv[2]);
    std::ofstream out(argv[3]);
    std::ofstream errors(argv[4]);
    if (!in || !out || !errors) return EXIT_IO;

    DynArray<ProductCost> seen;
    DynArray<std::string> fields;
    std::string line;
    int line_number = 0;
    int problems = 0;
    while (std::getline(in, line)) {
        ++line_number;
        if (trim(line).empty()) continue;
        split_tabs(line, fields);
        long long id = 0, stock = 0, quantity = 0;
        Scaled average = 0, unit_cost = 0;
        if (fields.size != 5 || !parse_long(fields[0], id) || !parse_long(fields[1], stock) ||
            !parse_scaled(fields[2], average) || !parse_long(fields[3], quantity) ||
            !parse_scaled(fields[4], unit_cost)) {
            errors << "Line " << line_number << ": expected id, stock, average, quantity and unit cost.\n";
            ++problems;
            continue;
        }
        if (stock < 0 || quantity < 0) {
            errors << "Line " << line_number << ": stock and quantity cannot be negative.\n";
            ++problems;
            continue;
        }
        if (average < 0 || unit_cost < 0) {
            errors << "Line " << line_number << ": costs cannot be negative.\n";
            ++problems;
            continue;
        }
        ProductCost* product = find_product(seen, id);
        if (product == nullptr) {
            ProductCost fresh = {id, stock, average};
            seen.push(fresh);
            product = &seen[seen.size - 1];
        }
        product->average = new_average(product->stock, product->average, quantity, unit_cost);
        product->stock += quantity;
        out << product->id << '\t' << product->stock << '\t' << format_scaled(product->average, 4) << '\n';
    }
    return problems > 0 ? EXIT_VALIDATION_FAILED : EXIT_OK;
}

// Import module: reads an uploaded CSV, maps its headers, validates every row,
// and writes clean tab-separated rows for Python to insert.
// All row errors are collected (up to MAX_ERRORS) instead of stopping at the first.
#include "import_module.h"

#include <cstring>
#include <fstream>
#include <string>

#include "common.h"
#include "csv_reader.h"

// Types and helpers private to this module. The anonymous namespace keeps names such as
// Movement or Product from clashing with same-named structs in other modules (one
// definition rule), which would otherwise corrupt memory at link time.
namespace {

enum ImportKind { IMPORT_PRODUCTS, IMPORT_SALES };

const int MAX_ERRORS = 50;
const std::size_t MAX_PRODUCT_ROWS = 10000;
const std::size_t MAX_SALES_ROWS = 50000;
const Scaled MAX_MONEY = 100000000LL * SCALE;

// A canonical column and every header spelling we accept for it.
struct ColumnSpec {
    const char* canonical;
    const char* aliases[7];  // fixed array, nullptr-terminated
    bool required;
};

const int PRODUCT_COLUMNS = 7;
const ColumnSpec PRODUCT_SPEC[PRODUCT_COLUMNS] = {
    {"name", {"name", "product", "product_name", "item", "item_name", "title", nullptr}, true},
    {"category", {"category", "category_name", "cat", "department", nullptr}, false},
    {"cost_price", {"cost_price", "cost", "unit_cost", "purchase_price", "buying_price", nullptr}, false},
    {"sell_price", {"sell_price", "price", "unit_price", "selling_price", "retail_price", nullptr}, true},
    {"stock_quantity", {"stock_quantity", "stock", "quantity", "qty", "on_hand", nullptr}, false},
    {"min_threshold", {"min_threshold", "threshold", "min_stock", "reorder_level", "min_qty", nullptr}, false},
    {"is_active", {"is_active", "active", "enabled", nullptr}, false},
};

const int SALES_COLUMNS = 8;
const ColumnSpec SALES_SPEC[SALES_COLUMNS] = {
    {"receipt_key", {"receipt_key", nullptr}, true},
    {"sold_at", {"sold_at", nullptr}, true},
    {"product_name", {"product_name", nullptr}, true},
    {"quantity", {"quantity", nullptr}, true},
    {"unit_price", {"unit_price", nullptr}, false},
    {"cashier_username", {"cashier_username", nullptr}, false},
    {"customer_name", {"customer_name", nullptr}, false},
    {"payment_method", {"payment_method", nullptr}, false},
};

struct ErrorLog {
    std::ofstream* out;
    int count;
};

static void report(ErrorLog& log, const std::string& message) {
    if (log.count < MAX_ERRORS) *log.out << message << "\n";
    ++log.count;
}

// "Product Name" / "product-name" -> "product_name"
static std::string normalise_header(const std::string& raw) {
    std::string lowered = to_lower(trim(raw));
    std::string out;
    bool pending_gap = false;
    for (std::size_t i = 0; i < lowered.size(); ++i) {
        char c = lowered[i];
        if (c == ' ' || c == '-' || c == '\t') {
            pending_gap = !out.empty();
        } else {
            if (pending_gap) out += '_';
            pending_gap = false;
            out += c;
        }
    }
    return out;
}

// column_of[k] = index of the CSV column holding spec[k], or -1.
static void map_headers(const DynArray<std::string>& header, const ColumnSpec* spec, int spec_count, int* column_of) {
    for (int k = 0; k < spec_count; ++k) {
        column_of[k] = -1;
        for (std::size_t col = 0; col < header.size && column_of[k] == -1; ++col) {
            std::string name = normalise_header(header[col]);
            for (int a = 0; spec[k].aliases[a] != nullptr; ++a) {
                if (name == spec[k].aliases[a]) {
                    column_of[k] = static_cast<int>(col);
                    break;
                }
            }
        }
    }
}

static std::string cell(const CsvRecord& record, int column) {
    if (column < 0 || static_cast<std::size_t>(column) >= record.fields->size) return "";
    return trim((*record.fields)[column]);
}

static std::string row_prefix(int line) { return "Row " + std::to_string(line) + ": "; }

// Money field: blank -> default (or error when required), 0..100,000,000.
static bool money_field(const std::string& raw, const char* field, int line, bool required, Scaled& out, ErrorLog& log) {
    if (raw.empty()) {
        if (required) {
            report(log, row_prefix(line) + "'" + field + "' is required.");
            return false;
        }
        out = 0;
        return true;
    }
    if (!parse_scaled(raw, out)) {
        report(log, row_prefix(line) + "'" + field + "' must be a number (got '" + raw + "').");
        return false;
    }
    if (out < 0 || out > MAX_MONEY) {
        report(log, row_prefix(line) + "'" + field + "' must be between 0 and 100,000,000.");
        return false;
    }
    return true;
}

// Whole-number field: accepts "5", "5.0", "1,000"; blank -> default.
static bool whole_field(const std::string& raw, const char* field, int line, long long low, long long high,
                        long long fallback, long long& out, ErrorLog& log) {
    if (raw.empty()) {
        out = fallback;
        return true;
    }
    Scaled scaled = 0;
    if (!parse_scaled(raw, scaled) || scaled % SCALE != 0) {
        report(log, row_prefix(line) + "'" + field + "' must be a whole number (got '" + raw + "').");
        return false;
    }
    out = scaled / SCALE;
    if (out < low || out > high) {
        report(log, row_prefix(line) + "'" + field + "' must be between " + std::to_string(low) + " and " +
                        std::to_string(high) + ".");
        return false;
    }
    return true;
}

static bool active_value(const std::string& raw) {
    std::string text = to_lower(raw);
    if (text == "false" || text == "0" || text == "no" || text == "n" || text == "inactive") return false;
    return true;  // blank and anything else count as active, as before
}

static void validate_products(const CsvTable& table, const int* column_of, std::ofstream& out, ErrorLog& log) {
    for (std::size_t r = 1; r < table.records.size; ++r) {
        const CsvRecord& record = table.records[r];
        int line = record.line;
        std::string name = cell(record, column_of[0]);
        std::string category = cell(record, column_of[1]);
        bool ok = true;
        if (name.empty()) {
            report(log, row_prefix(line) + "product name cannot be empty.");
            ok = false;
        } else if (name.size() > 200) {
            report(log, row_prefix(line) + "product name exceeds 200 characters.");
            ok = false;
        }
        if (category.empty()) category = "Uncategorized";
        if (category.size() > 100) {
            report(log, row_prefix(line) + "category name exceeds 100 characters.");
            ok = false;
        }
        Scaled sell = 0, cost = 0;
        long long stock = 0, threshold = 0;
        ok = money_field(cell(record, column_of[3]), "sell_price", line, true, sell, log) && ok;
        ok = money_field(cell(record, column_of[2]), "cost_price", line, false, cost, log) && ok;
        ok = whole_field(cell(record, column_of[4]), "stock_quantity", line, 0, 1000000, 0, stock, log) && ok;
        ok = whole_field(cell(record, column_of[5]), "min_threshold", line, 0, 1000000, 0, threshold, log) && ok;
        bool active = column_of[6] == -1 ? true : active_value(cell(record, column_of[6]));
        if (ok) {
            out << tsv_safe(name) << '\t' << tsv_safe(category) << '\t' << format_scaled(cost, 4) << '\t'
                << format_scaled(sell, 4) << '\t' << stock << '\t' << threshold << '\t' << (active ? 1 : 0) << '\n';
        }
    }
}

static void validate_sales(const CsvTable& table, const int* column_of, std::ofstream& out, ErrorLog& log) {
    for (std::size_t r = 1; r < table.records.size; ++r) {
        const CsvRecord& record = table.records[r];
        int line = record.line;
        bool ok = true;
        std::string key = cell(record, column_of[0]);
        std::string sold_at = cell(record, column_of[1]);
        std::string product = cell(record, column_of[2]);
        std::string customer = cell(record, column_of[6]);
        std::string method = to_lower(cell(record, column_of[7]));
        if (key.empty()) {
            report(log, row_prefix(line) + "receipt_key cannot be empty.");
            ok = false;
        }
        if (sold_at.empty()) {
            report(log, row_prefix(line) + "sold_at cannot be empty.");
            ok = false;
        }
        if (product.empty()) {
            report(log, row_prefix(line) + "product_name cannot be empty.");
            ok = false;
        }
        long long quantity = 0;
        std::string raw_quantity = cell(record, column_of[3]);
        if (raw_quantity.empty()) {
            report(log, row_prefix(line) + "quantity must be a whole number.");
            ok = false;
        } else {
            ok = whole_field(raw_quantity, "quantity", line, 1, 10000, 0, quantity, log) && ok;
        }
        std::string raw_price = cell(record, column_of[4]);
        Scaled price = -1;  // -1 means "use the catalog price"
        if (!raw_price.empty()) ok = money_field(raw_price, "unit_price", line, false, price, log) && ok;
        if (method.empty()) method = "cash";
        if (method != "cash" && method != "card" && method != "mobile" && method != "bank") {
            report(log, row_prefix(line) + "payment_method must be cash, card, mobile or bank.");
            ok = false;
        }
        if (customer.size() > 200) {
            report(log, row_prefix(line) + "customer_name exceeds 200 characters.");
            ok = false;
        }
        if (ok) {
            out << line << '\t' << tsv_safe(key) << '\t' << tsv_safe(sold_at) << '\t' << tsv_safe(product) << '\t'
                << quantity << '\t' << (price < 0 ? std::string("") : format_scaled(price, 4)) << '\t'
                << tsv_safe(cell(record, column_of[5])) << '\t' << tsv_safe(customer) << '\t' << method << '\n';
        }
    }
}

}  // namespace

int run_import(int argc, char** argv) {
    // argv: ssengine import <products|sales> <in.csv> <out.tsv> <errors.txt>
    if (argc != 6) return EXIT_USAGE;
    ImportKind kind;
    if (std::strcmp(argv[2], "products") == 0) {
        kind = IMPORT_PRODUCTS;
    } else if (std::strcmp(argv[2], "sales") == 0) {
        kind = IMPORT_SALES;
    } else {
        return EXIT_USAGE;
    }
    std::ofstream out(argv[4]);
    std::ofstream errors(argv[5]);
    if (!out || !errors) return EXIT_IO;
    ErrorLog log;
    log.out = &errors;
    log.count = 0;

    CsvTable table;
    std::string parse_error;
    if (!read_csv_file(argv[3], table, parse_error)) return EXIT_IO;
    if (!parse_error.empty()) {
        report(log, parse_error);
        return EXIT_VALIDATION_FAILED;
    }
    if (table.records.size < 2) {
        report(log, kind == IMPORT_PRODUCTS ? "File must include a header row and at least one product row."
                                            : "The file needs a header row and at least one sale line.");
        return EXIT_VALIDATION_FAILED;
    }
    std::size_t limit = kind == IMPORT_PRODUCTS ? MAX_PRODUCT_ROWS : MAX_SALES_ROWS;
    if (table.records.size - 1 > limit) {
        report(log, kind == IMPORT_PRODUCTS ? "The import is limited to 10,000 products."
                                            : "The file is limited to 50,000 sale lines.");
        return EXIT_VALIDATION_FAILED;
    }

    const ColumnSpec* spec = kind == IMPORT_PRODUCTS ? PRODUCT_SPEC : SALES_SPEC;
    int spec_count = kind == IMPORT_PRODUCTS ? PRODUCT_COLUMNS : SALES_COLUMNS;
    int* column_of = new int[spec_count];
    map_headers(*table.records[0].fields, spec, spec_count, column_of);

    std::string missing;
    for (int k = 0; k < spec_count; ++k) {
        if (spec[k].required && column_of[k] == -1) {
            missing += (missing.empty() ? "" : ", ") + std::string(spec[k].canonical);
        }
    }
    if (!missing.empty()) {
        report(log, "Missing required column(s): " + missing + ".");
        delete[] column_of;
        return EXIT_VALIDATION_FAILED;
    }

    if (kind == IMPORT_PRODUCTS) {
        validate_products(table, column_of, out, log);
    } else {
        validate_sales(table, column_of, out, log);
    }
    delete[] column_of;
    if (log.count > MAX_ERRORS) errors << "... and " << (log.count - MAX_ERRORS) << " more errors.\n";
    return log.count == 0 ? EXIT_OK : EXIT_VALIDATION_FAILED;
}

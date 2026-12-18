// Shift module: the till's X report (mid-shift) and Z report (end of shift).
//
// Input (tab-separated):
//   shift  <opening float> <counted cash, or empty while the shift is open>
//   sale   <local unix seconds> <payment method> <amount due> <discount> <tax> <items> 
//   refund <payment method> <amount refunded>
//   cash   <in|out> <amount>                    money paid into or taken out of the drawer
// Output:
//   total  <name> <value>                       one line per figure (see FIGURES)
//   method <payment method> <sales count> <sales amount> <refund count> <refund amount>
//   hour   <0-23> <sales count> <sales amount>
#include "shift_module.h"

#include <fstream>
#include <string>

#include "common.h"

// Types and helpers private to this module. The anonymous namespace keeps names such as
// Movement or Product from clashing with same-named structs in other modules (one
// definition rule), which would otherwise corrupt memory at link time.
namespace {

enum Figure {
    FIG_RECEIPTS, FIG_ITEMS, FIG_SALES, FIG_DISCOUNTS, FIG_TAX, FIG_REFUNDS, FIG_NET,
    FIG_AVERAGE_SALE, FIG_OPENING_FLOAT, FIG_CASH_SALES, FIG_CASH_REFUNDS, FIG_PAID_IN,
    FIG_PAID_OUT, FIG_EXPECTED_CASH, FIG_COUNTED_CASH, FIG_VARIANCE, FIGURE_COUNT
};

static const char* FIGURE_NAMES[FIGURE_COUNT] = {
    "receipts", "items", "sales", "discounts", "tax", "refunds", "net_sales",
    "average_sale", "opening_float", "cash_sales", "cash_refunds", "paid_in",
    "paid_out", "expected_cash", "counted_cash", "variance",
};

// Figures that are counts, not money.
static bool is_count(int figure) { return figure == FIG_RECEIPTS || figure == FIG_ITEMS; }

const int MAX_METHODS = 8;
const int HOURS = 24;

struct MethodTotals {
    std::string name;
    long long sales_count;
    Scaled sales_amount;
    long long refund_count;
    Scaled refund_amount;
};

struct MethodTable {
    MethodTotals rows[MAX_METHODS];
    int count;
};

static MethodTotals* method_row(MethodTable& table, const std::string& name) {
    for (int i = 0; i < table.count; ++i) {
        if (table.rows[i].name == name) return &table.rows[i];
    }
    if (table.count == MAX_METHODS) return nullptr;
    MethodTotals* row = &table.rows[table.count++];
    row->name = name;
    row->sales_count = row->refund_count = 0;
    row->sales_amount = row->refund_amount = 0;
    return row;
}

}  // namespace

int run_shift(int argc, char** argv) {
    if (argc != 5) return EXIT_USAGE;
    std::ifstream in(argv[2]);
    std::ofstream out(argv[3]);
    std::ofstream errors(argv[4]);
    if (!in || !out || !errors) return EXIT_IO;

    Scaled figures[FIGURE_COUNT];
    for (int i = 0; i < FIGURE_COUNT; ++i) figures[i] = 0;
    bool counted = false;
    MethodTable methods;
    methods.count = 0;
    long long hour_count[HOURS];
    Scaled hour_amount[HOURS];
    for (int h = 0; h < HOURS; ++h) {
        hour_count[h] = 0;
        hour_amount[h] = 0;
    }

    DynArray<std::string> f;
    std::string line;
    int line_number = 0, problems = 0;
    while (std::getline(in, line)) {
        ++line_number;
        if (trim(line).empty()) continue;
        split_tabs(line, f);
        bool ok = false;
        if (f[0] == "shift" && f.size == 3) {
            ok = parse_scaled(f[1], figures[FIG_OPENING_FLOAT]);
            counted = !trim(f[2]).empty();
            if (ok && counted) ok = parse_scaled(f[2], figures[FIG_COUNTED_CASH]);
        } else if (f[0] == "sale" && f.size == 7) {
            long long at = 0, items = 0;
            Scaled due = 0, discount = 0, tax = 0;
            ok = parse_long(f[1], at) && parse_scaled(f[3], due) && parse_scaled(f[4], discount) &&
                 parse_scaled(f[5], tax) && parse_long(f[6], items);
            MethodTotals* row = ok ? method_row(methods, trim(f[2])) : nullptr;
            ok = ok && row != nullptr;
            if (ok) {
                figures[FIG_RECEIPTS] += 1;
                figures[FIG_ITEMS] += items;
                figures[FIG_SALES] += due;
                figures[FIG_DISCOUNTS] += discount;
                figures[FIG_TAX] += tax;
                row->sales_count += 1;
                row->sales_amount += due;
                if (row->name == "cash") figures[FIG_CASH_SALES] += due;
                long long seconds_of_day = at % 86400;
                if (seconds_of_day < 0) seconds_of_day += 86400;
                int hour = static_cast<int>(seconds_of_day / 3600);
                hour_count[hour] += 1;
                hour_amount[hour] += due;
            }
        } else if (f[0] == "refund" && f.size == 3) {
            Scaled amount = 0;
            ok = parse_scaled(f[2], amount);
            MethodTotals* row = ok ? method_row(methods, trim(f[1])) : nullptr;
            ok = ok && row != nullptr;
            if (ok) {
                figures[FIG_REFUNDS] += amount;
                row->refund_count += 1;
                row->refund_amount += amount;
                if (row->name == "cash") figures[FIG_CASH_REFUNDS] += amount;
            }
        } else if (f[0] == "cash" && f.size == 3) {
            Scaled amount = 0;
            ok = parse_scaled(f[2], amount) && amount >= 0 && (f[1] == "in" || f[1] == "out");
            if (ok) figures[f[1] == "in" ? FIG_PAID_IN : FIG_PAID_OUT] += amount;
        }
        if (!ok) {
            errors << "Line " << line_number << ": not a valid shift record.\n";
            ++problems;
        }
    }
    if (problems > 0) return EXIT_VALIDATION_FAILED;

    figures[FIG_NET] = figures[FIG_SALES] - figures[FIG_REFUNDS];
    figures[FIG_AVERAGE_SALE] = figures[FIG_RECEIPTS] > 0 ? mul_div(figures[FIG_SALES], 1, figures[FIG_RECEIPTS]) : 0;
    figures[FIG_EXPECTED_CASH] = figures[FIG_OPENING_FLOAT] + figures[FIG_CASH_SALES] - figures[FIG_CASH_REFUNDS] +
                                 figures[FIG_PAID_IN] - figures[FIG_PAID_OUT];
    figures[FIG_VARIANCE] = counted ? figures[FIG_COUNTED_CASH] - figures[FIG_EXPECTED_CASH] : 0;

    for (int i = 0; i < FIGURE_COUNT; ++i) {
        if ((i == FIG_COUNTED_CASH || i == FIG_VARIANCE) && !counted) {
            out << "total\t" << FIGURE_NAMES[i] << "\t\n";
        } else if (is_count(i)) {
            out << "total\t" << FIGURE_NAMES[i] << '\t' << figures[i] << '\n';
        } else {
            out << "total\t" << FIGURE_NAMES[i] << '\t' << format_scaled(figures[i], 2) << '\n';
        }
    }
    for (int i = 0; i < methods.count; ++i) {
        const MethodTotals& row = methods.rows[i];
        out << "method\t" << tsv_safe(row.name) << '\t' << row.sales_count << '\t' << format_scaled(row.sales_amount, 2)
            << '\t' << row.refund_count << '\t' << format_scaled(row.refund_amount, 2) << '\n';
    }
    for (int h = 0; h < HOURS; ++h) {
        if (hour_count[h] > 0) out << "hour\t" << h << '\t' << hour_count[h] << '\t' << format_scaled(hour_amount[h], 2) << '\n';
    }
    return EXIT_OK;
}

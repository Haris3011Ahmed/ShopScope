// Analytics module: every number and chart on the Analytics, product and
// customer pages. Python only fetches raw rows; all grouping, netting of
// returns, ranking, classification and forecasting happens here.
//
// Times arrive as "local seconds": the store's wall-clock time written as if it
// were UTC, so day = seconds / 86400 and hour = (seconds % 86400) / 3600 are the
// store's own calendar day and hour.
//
// Input (tab-separated, products sorted by id):
//   config  <today (day number)> <period days, 0 = all time> <supplier lead time days>
//           <review period days> <focus product id, 0 = none> <focus history days>
//   product <id> <stock> <unit cost> <sell price> <low-stock threshold> <created day> <category>
//   sale    <local seconds> <sale id> <product id> <qty> <revenue excl. tax> <cost> <payment>
//           <cashier id> <discount> <customer id, 0 = none>
//   return  <local seconds> <product id> <qty> <revenue excl. tax> <cost>
//   receive <local seconds> <product id> <qty>
//   adjust  <local seconds> <product id> <signed qty>
//   expense <day number> <amount> <category>
// Output: one record per line, first field names the record (see write_* functions).
#include "analytics_module.h"

#include <cmath>
#include <cstdlib>
#include <fstream>
#include <string>

#include "common.h"

// Types and helpers private to this module. The anonymous namespace keeps names such as
// Movement or Product from clashing with same-named structs in other modules (one
// definition rule), which would otherwise corrupt memory at link time.
namespace {

const long long SECONDS_PER_DAY = 86400;
const int DEMAND_WINDOW_DAYS = 90;    // history used for forecasts and reorder points
const int FORECAST_DAYS = 30;
const int DEAD_STOCK_DAYS = 90;       // in stock but unsold this long = dead stock
const int OVERSTOCK_COVER_DAYS = 180; // more than this many days of cover = overstocked
const double SERVICE_LEVEL_Z = 1.65;  // about 95% of lead times without running out
const double SMOOTHING_ALPHA = 0.3;   // exponential smoothing weight of the newest day
const double CROSTON_ALPHA = 0.15;    // smoothing weight for sizes and gaps of occasional sales
const int BASKET_BINS = 8;
const int WEEKDAYS = 7;
const int HOURS = 24;
const long long MAX_PERIOD_DAYS = 3660;  // "all time" covers at most ten years

enum StockStatus { STATUS_OK, STATUS_OUT, STATUS_LOW, STATUS_REORDER, STATUS_DEAD, STATUS_OVERSTOCK };

static const char* status_name(StockStatus status) {
    switch (status) {
        case STATUS_OUT: return "out";
        case STATUS_LOW: return "low";
        case STATUS_REORDER: return "reorder";
        case STATUS_DEAD: return "dead";
        case STATUS_OVERSTOCK: return "overstock";
        default: return "ok";
    }
}

enum RecordType { REC_SALE, REC_RETURN, REC_RECEIVE, REC_ADJUST };

// One sale line, return line, receipt or adjustment, kept in memory for the passes below.
struct Movement {
    RecordType type;
    long long at;          // local seconds
    long long day;         // local day number
    long long sale_id;
    long long product_id;
    long long quantity;    // signed for adjustments
    Scaled revenue;
    Scaled cost;
    Scaled discount;
    long long cashier_id;
    long long customer_id;
    std::string payment;
};

struct Totals {
    Scaled revenue;
    Scaled cost;
    long long units;
    long long receipts;
    Scaled returns;
};

static void clear_totals(Totals& t) {
    t.revenue = t.cost = t.returns = 0;
    t.units = t.receipts = 0;
}

struct Product {
    long long id;
    long long stock;
    Scaled unit_cost;
    Scaled price;
    long long threshold;
    long long created_day;
    std::string category;
    Totals period;            // within the selected period, net of returns
    long long returned_units; // within the period
    long long last_sale_day;  // -1 = never sold
    long long* daily_units;   // DEMAND_WINDOW_DAYS days ending today (dynamic memory)
    char abc;
};

struct Config {
    long long today;
    long long period_days;
    long long lead_days;
    long long review_days;
    long long focus_id;
    long long focus_days;
};

// A labelled total such as a payment method, category or month.
struct Group {
    std::string key;
    Totals totals;
    Scaled extra;  // expenses for months
};

static Group* find_group(DynArray<Group>& groups, const std::string& key) {
    for (std::size_t i = 0; i < groups.size; ++i) {
        if (groups[i].key == key) return &groups[i];
    }
    Group fresh;
    fresh.key = key;
    clear_totals(fresh.totals);
    fresh.extra = 0;
    groups.push(fresh);
    return &groups[groups.size - 1];
}

// Products arrive sorted by id, so lookups use binary search over the array.
static Product* find_product(DynArray<Product>& products, long long id) {
    std::size_t low = 0, high = products.size;
    while (low < high) {
        std::size_t mid = low + (high - low) / 2;
        if (products[mid].id == id) return &products[mid];
        if (products[mid].id < id) {
            low = mid + 1;
        } else {
            high = mid;
        }
    }
    return nullptr;
}

// ------------------------------------------------------------------ helpers

static std::string money(Scaled value) { return format_scaled(value, 2); }

static std::string percent_of(Scaled part, Scaled whole) {
    if (whole == 0) return "0.0";
    return format_scaled(mul_div(part, 100 * SCALE, whole), 1);
}

static std::string decimal(double value, int places) {
    char buffer[48];
    std::snprintf(buffer, sizeof buffer, "%.*f", places, value);
    return buffer;
}

static std::string month_key(long long day) {
    return iso_date(day).substr(0, 7);
}

static long long week_start(long long day) { return day - weekday_of(day); }

// qsort comparators (function pointers): products by revenue, money values ascending.
static int by_revenue_desc(const void* a, const void* b) {
    const Product* x = *static_cast<Product* const*>(a);
    const Product* y = *static_cast<Product* const*>(b);
    if (x->period.revenue != y->period.revenue) return x->period.revenue > y->period.revenue ? -1 : 1;
    return x->id < y->id ? -1 : (x->id > y->id ? 1 : 0);
}

static int scaled_ascending(const void* a, const void* b) {
    Scaled x = *static_cast<const Scaled*>(a), y = *static_cast<const Scaled*>(b);
    return x < y ? -1 : (x > y ? 1 : 0);
}

// 1, 2 or 5 times a power of ten, at least `raw` (a readable histogram step).
static Scaled nice_step(Scaled raw) {
    Scaled step = SCALE / 100;  // one cent
    while (true) {
        if (step >= raw) return step;
        if (step * 2 >= raw) return step * 2;
        if (step * 5 >= raw) return step * 5;
        step *= 10;
    }
}

// ---------------------------------------------------------------- parsing

static bool parse_record(DynArray<std::string>& f, Movement& m) {
    m.sale_id = m.cashier_id = m.customer_id = 0;
    m.revenue = m.cost = m.discount = 0;
    m.quantity = 0;
    m.payment = "";
    if (f[0] == "sale" && f.size == 11) {
        m.type = REC_SALE;
        m.payment = trim(f[7]);
        return parse_long(f[1], m.at) && parse_long(f[2], m.sale_id) && parse_long(f[3], m.product_id) &&
               parse_long(f[4], m.quantity) && parse_scaled(f[5], m.revenue) && parse_scaled(f[6], m.cost) &&
               parse_long(f[8], m.cashier_id) && parse_scaled(f[9], m.discount) && parse_long(f[10], m.customer_id);
    }
    if (f[0] == "return" && f.size == 6) {
        m.type = REC_RETURN;
        return parse_long(f[1], m.at) && parse_long(f[2], m.product_id) && parse_long(f[3], m.quantity) &&
               parse_scaled(f[4], m.revenue) && parse_scaled(f[5], m.cost);
    }
    if (f[0] == "receive" && f.size == 4) {
        m.type = REC_RECEIVE;
        return parse_long(f[1], m.at) && parse_long(f[2], m.product_id) && parse_long(f[3], m.quantity);
    }
    if (f[0] == "adjust" && f.size == 4) {
        m.type = REC_ADJUST;
        return parse_long(f[1], m.at) && parse_long(f[2], m.product_id) && parse_long(f[3], m.quantity);
    }
    return false;
}

// ----------------------------------------------------------- forecasting

// How a product sells decides which forecasting method fits it.
enum DemandPattern {
    DEMAND_NONE,          // no sales in the window
    DEMAND_STEADY,        // sells on most days: weekday-adjusted exponential smoothing
    DEMAND_INTERMITTENT,  // sells now and then: Croston's method (SBA correction)
};

struct Forecast {
    DemandPattern pattern;
    double level;          // smoothed units per day, weekday effect removed
    double weekday[WEEKDAYS];
    double sigma;          // spread of daily demand
    long long reorder_point;
    long long suggested;
    double days_of_cover;  // -1 = no demand, cover is unlimited
};

// Weekday-adjusted exponential smoothing over the demand window.
static Forecast forecast_product(const Product& p, const Config& config) {
    Forecast result;
    long long window = DEMAND_WINDOW_DAYS;
    long long age = config.today - p.created_day + 1;
    // Sales imported from before the product was added to ShopScope still count as history.
    for (long long i = 0; i < DEMAND_WINDOW_DAYS; ++i) {
        if (p.daily_units[i] > 0) {
            long long sold_since = DEMAND_WINDOW_DAYS - i;
            if (sold_since > age) age = sold_since;
            break;
        }
    }
    if (age < window) window = age < 7 ? 7 : age;  // ignore days before the product existed
    long long offset = DEMAND_WINDOW_DAYS - window;

    double total = 0;
    double weekday_sum[WEEKDAYS] = {0, 0, 0, 0, 0, 0, 0};
    int weekday_n[WEEKDAYS] = {0, 0, 0, 0, 0, 0, 0};
    for (long long i = offset; i < DEMAND_WINDOW_DAYS; ++i) {
        long long day = config.today - (DEMAND_WINDOW_DAYS - 1) + i;
        double units = static_cast<double>(p.daily_units[i]);
        total += units;
        weekday_sum[weekday_of(day)] += units;
        weekday_n[weekday_of(day)] += 1;
    }
    double mean = total / static_cast<double>(window);
    for (int w = 0; w < WEEKDAYS; ++w) {
        // Shrink towards 1 so a single busy Saturday does not swing the forecast.
        const double k = 2.0;
        result.weekday[w] = mean > 0 ? ((weekday_sum[w] + k * mean) / (weekday_n[w] + k)) / mean : 1.0;
    }

    long long selling_days = 0;
    for (long long i = offset; i < DEMAND_WINDOW_DAYS; ++i) {
        if (p.daily_units[i] > 0) ++selling_days;
    }
    if (selling_days == 0) {
        result.pattern = DEMAND_NONE;
    } else if (selling_days * 2 < window) {
        result.pattern = DEMAND_INTERMITTENT;
    } else {
        result.pattern = DEMAND_STEADY;
    }

    double variance = 0;
    double level = mean;
    bool started = false;
    for (long long i = offset; i < DEMAND_WINDOW_DAYS; ++i) {
        long long day = config.today - (DEMAND_WINDOW_DAYS - 1) + i;
        double units = static_cast<double>(p.daily_units[i]);
        variance += (units - mean) * (units - mean);
        double adjusted = units / result.weekday[weekday_of(day)];
        if (!started) {
            level = mean;
            started = true;
        }
        level = SMOOTHING_ALPHA * adjusted + (1 - SMOOTHING_ALPHA) * level;
    }
    if (result.pattern == DEMAND_INTERMITTENT) {
        // Croston: smooth the size of each sale day and the gap between sale days separately,
        // so a run of quiet days does not drag the forecast to zero. SBA trims Croston's bias.
        // Start from the window's averages, then let each sale day pull the estimates towards it.
        double size = total / static_cast<double>(selling_days);
        double gap = static_cast<double>(window) / static_cast<double>(selling_days);
        long long last = -1;
        for (long long i = offset; i < DEMAND_WINDOW_DAYS; ++i) {
            if (p.daily_units[i] <= 0) continue;
            double units = static_cast<double>(p.daily_units[i]);
            size = CROSTON_ALPHA * units + (1 - CROSTON_ALPHA) * size;
            if (last >= 0) gap = CROSTON_ALPHA * static_cast<double>(i - last) + (1 - CROSTON_ALPHA) * gap;
            last = i;
        }
        // A long silence since the last sale also counts as a gap that is still open.
        double open_gap = static_cast<double>(DEMAND_WINDOW_DAYS - 1 - last);
        if (open_gap > gap) gap = CROSTON_ALPHA * open_gap + (1 - CROSTON_ALPHA) * gap;
        level = gap > 0 ? (1 - CROSTON_ALPHA / 2) * size / gap : 0;
    } else if (result.pattern == DEMAND_NONE) {
        level = 0;
    }
    result.level = level < 0 ? 0 : level;
    result.sigma = window > 1 ? std::sqrt(variance / static_cast<double>(window - 1)) : 0;

    double lead = static_cast<double>(config.lead_days);
    double safety = SERVICE_LEVEL_Z * result.sigma * std::sqrt(lead);
    double reorder = result.level * lead + safety;
    result.reorder_point = result.level > 0 ? static_cast<long long>(std::ceil(reorder)) : 0;
    double target = result.level * (lead + static_cast<double>(config.review_days)) + safety;
    long long wanted = static_cast<long long>(std::ceil(target)) - p.stock;
    result.suggested = (result.level > 0 && p.stock <= result.reorder_point && wanted > 0) ? wanted : 0;
    result.days_of_cover = result.level > 0.0001 ? static_cast<double>(p.stock) / result.level : -1;
    return result;
}

static double forecast_units(const Forecast& f, long long day) { return f.level * f.weekday[weekday_of(day)]; }

// ------------------------------------------------------------------- main

}  // namespace

int run_analytics(int argc, char** argv) {
    if (argc != 5) return EXIT_USAGE;
    std::ifstream in(argv[2]);
    std::ofstream out(argv[3]);
    std::ofstream errors(argv[4]);
    if (!in || !out || !errors) return EXIT_IO;

    Config config = {0, 30, 7, 14, 0, 180};
    bool have_config = false;
    DynArray<Product> products;
    DynArray<Movement> moves;
    DynArray<Group> expense_categories;
    DynArray<Group> months;
    Scaled expenses_in_period = 0;
    DynArray<long long> expense_days;
    DynArray<Scaled> expense_amounts;
    DynArray<std::string> expense_names;

    DynArray<std::string> f;
    std::string line;
    int line_number = 0, problems = 0;
    long long earliest_day = -1;

    while (std::getline(in, line)) {
        ++line_number;
        if (trim(line).empty()) continue;
        split_tabs(line, f);
        bool ok = true;
        if (f[0] == "config" && f.size == 7) {
            ok = parse_long(f[1], config.today) && parse_long(f[2], config.period_days) &&
                 parse_long(f[3], config.lead_days) && parse_long(f[4], config.review_days) &&
                 parse_long(f[5], config.focus_id) && parse_long(f[6], config.focus_days) &&
                 config.period_days >= 0 && config.lead_days >= 0 && config.review_days >= 0 && config.focus_days >= 1;
            have_config = ok;
        } else if (f[0] == "product" && f.size == 8) {
            Product p;
            ok = parse_long(f[1], p.id) && parse_long(f[2], p.stock) && parse_scaled(f[3], p.unit_cost) &&
                 parse_scaled(f[4], p.price) && parse_long(f[5], p.threshold) && parse_long(f[6], p.created_day);
            if (ok && products.size > 0 && products[products.size - 1].id >= p.id) ok = false;  // must be sorted
            if (ok) {
                p.category = f[7];
                clear_totals(p.period);
                p.returned_units = 0;
                p.last_sale_day = -1;
                p.daily_units = new long long[DEMAND_WINDOW_DAYS];
                for (int i = 0; i < DEMAND_WINDOW_DAYS; ++i) p.daily_units[i] = 0;
                p.abc = 'C';
                products.push(p);
            }
        } else if (f[0] == "expense" && f.size == 4) {
            long long day = 0;
            Scaled amount = 0;
            ok = parse_long(f[1], day) && parse_scaled(f[2], amount);
            if (ok) {
                expense_days.push(day);
                expense_amounts.push(amount);
                expense_names.push(f[3]);
                if (earliest_day < 0 || day < earliest_day) earliest_day = day;
            }
        } else {
            Movement m;
            ok = parse_record(f, m);
            if (ok) {
                m.day = floor_div(m.at, SECONDS_PER_DAY);
                moves.push(m);
                if (m.type == REC_SALE && (earliest_day < 0 || m.day < earliest_day)) earliest_day = m.day;
            }
        }
        if (!ok) {
            if (problems < 20) errors << "Line " << line_number << ": not a valid analytics record.\n";
            ++problems;
        }
    }
    if (!have_config && problems == 0) {
        errors << "The analytics settings line is missing.\n";
        ++problems;
    }
    if (problems > 0) {
        for (std::size_t i = 0; i < products.size; ++i) delete[] products[i].daily_units;
        return EXIT_VALIDATION_FAILED;
    }

    // ---- the period and the one before it (for comparisons)
    long long last_day = config.today;
    long long first_day;
    if (config.period_days > 0) {
        first_day = config.today - config.period_days + 1;
    } else {
        first_day = earliest_day >= 0 && earliest_day < config.today ? earliest_day : config.today;
        if (config.today - first_day > MAX_PERIOD_DAYS) first_day = config.today - MAX_PERIOD_DAYS;
    }
    long long period_len = last_day - first_day + 1;
    long long prev_first = first_day - period_len, prev_last = first_day - 1;
    bool has_previous = config.period_days > 0;

    Totals *days = new Totals[period_len];
    for (long long i = 0; i < period_len; ++i) clear_totals(days[i]);
    Totals total, previous;
    clear_totals(total);
    clear_totals(previous);
    Scaled discounts = 0;
    long long returned_units = 0;

    Scaled heat_revenue[WEEKDAYS][HOURS];
    long long heat_receipts[WEEKDAYS][HOURS];
    for (int w = 0; w < WEEKDAYS; ++w) {
        for (int h = 0; h < HOURS; ++h) {
            heat_revenue[w][h] = 0;
            heat_receipts[w][h] = 0;
        }
    }
    DynArray<Group> payments, cashiers, customers, categories, weeks;
    DynArray<Scaled> baskets;

    Product* focus = config.focus_id > 0 ? find_product(products, config.focus_id) : nullptr;
    long long focus_first = config.today - config.focus_days + 1;
    Totals* focus_days = nullptr;
    long long* focus_net_change = nullptr;   // stock change per day, for rebuilding stock levels
    long long* focus_received = nullptr;
    long long focus_heat[WEEKDAYS][HOURS];
    for (int w = 0; w < WEEKDAYS; ++w) {
        for (int h = 0; h < HOURS; ++h) focus_heat[w][h] = 0;
    }
    long long focus_change_after = 0;         // net change after today (future-dated rows)
    if (focus != nullptr) {
        focus_days = new Totals[config.focus_days];
        focus_net_change = new long long[config.focus_days];
        focus_received = new long long[config.focus_days];
        for (long long i = 0; i < config.focus_days; ++i) {
            clear_totals(focus_days[i]);
            focus_net_change[i] = 0;
            focus_received[i] = 0;
        }
    }

    // ---- one pass over every movement
    long long current_sale = -1;
    Scaled current_basket = 0;
    bool basket_in_period = false;
    for (std::size_t i = 0; i < moves.size; ++i) {
        const Movement& m = moves[i];
        Product* p = find_product(products, m.product_id);
        bool in_period = m.day >= first_day && m.day <= last_day;
        bool in_previous = has_previous && m.day >= prev_first && m.day <= prev_last;
        int weekday = weekday_of(m.day);
        long long seconds = m.at - m.day * SECONDS_PER_DAY;
        int hour = static_cast<int>(seconds / 3600);

        if (m.type == REC_SALE) {
            bool new_receipt = m.sale_id != current_sale;
            if (new_receipt) {
                if (current_sale >= 0 && basket_in_period) baskets.push(current_basket);
                current_sale = m.sale_id;
                current_basket = 0;
                basket_in_period = in_period;
            }
            if (p != nullptr) {
                if (p->last_sale_day < m.day) p->last_sale_day = m.day;
                long long window_index = m.day - (config.today - (DEMAND_WINDOW_DAYS - 1));
                if (window_index >= 0 && window_index < DEMAND_WINDOW_DAYS) p->daily_units[window_index] += m.quantity;
            }
            if (in_previous) {
                previous.revenue += m.revenue;
                previous.cost += m.cost;
                if (new_receipt) previous.receipts += 1;
            }
            if (in_period) {
                current_basket += m.revenue;
                Totals& d = days[m.day - first_day];
                d.revenue += m.revenue;
                d.cost += m.cost;
                d.units += m.quantity;
                total.revenue += m.revenue;
                total.cost += m.cost;
                total.units += m.quantity;
                discounts += m.discount;
                heat_revenue[weekday][hour] += m.revenue;
                Group* pay = find_group(payments, m.payment);
                Group* cashier = find_group(cashiers, std::to_string(m.cashier_id));
                Group* week = find_group(weeks, iso_date(week_start(m.day)));
                Group* month = find_group(months, month_key(m.day));
                Group* customer = m.customer_id > 0 ? find_group(customers, std::to_string(m.customer_id)) : nullptr;
                Group* touched[5] = {pay, cashier, week, month, customer};
                for (int g = 0; g < 5; ++g) {
                    if (touched[g] == nullptr) continue;
                    touched[g]->totals.revenue += m.revenue;
                    touched[g]->totals.cost += m.cost;
                    touched[g]->totals.units += m.quantity;
                    if (new_receipt) touched[g]->totals.receipts += 1;
                }
                if (new_receipt) {
                    d.receipts += 1;
                    total.receipts += 1;
                    heat_receipts[weekday][hour] += 1;
                }
                if (p != nullptr) {
                    p->period.revenue += m.revenue;
                    p->period.cost += m.cost;
                    p->period.units += m.quantity;
                    Group* category = find_group(categories, p->category);
                    category->totals.revenue += m.revenue;
                    category->totals.cost += m.cost;
                    category->totals.units += m.quantity;
                }
            }
        } else if (m.type == REC_RETURN) {
            if (in_previous) {
                previous.revenue -= m.revenue;
                previous.cost -= m.cost;
            }
            if (in_period) {
                Totals& d = days[m.day - first_day];
                d.revenue -= m.revenue;
                d.cost -= m.cost;
                d.returns += m.revenue;
                total.revenue -= m.revenue;
                total.cost -= m.cost;
                total.returns += m.revenue;
                returned_units += m.quantity;
                Group* week = find_group(weeks, iso_date(week_start(m.day)));
                Group* month = find_group(months, month_key(m.day));
                week->totals.revenue -= m.revenue;
                week->totals.cost -= m.cost;
                month->totals.revenue -= m.revenue;
                month->totals.cost -= m.cost;
                if (p != nullptr) {
                    p->period.revenue -= m.revenue;
                    p->period.cost -= m.cost;
                    p->returned_units += m.quantity;
                    Group* category = find_group(categories, p->category);
                    category->totals.revenue -= m.revenue;
                    category->totals.cost -= m.cost;
                }
            }
        }

        // The focus product's own day-by-day history.
        if (focus != nullptr && m.product_id == focus->id) {
            long long index = m.day - focus_first;
            long long change = 0;
            if (m.type == REC_SALE) change = -m.quantity;
            if (m.type == REC_RETURN || m.type == REC_RECEIVE) change = m.quantity;
            if (m.type == REC_ADJUST) change = m.quantity;
            if (m.day > config.today) {
                focus_change_after += change;
            } else if (index >= 0) {
                focus_net_change[index] += change;
                Totals& d = focus_days[index];
                if (m.type == REC_SALE) {
                    d.units += m.quantity;
                    d.revenue += m.revenue;
                    d.cost += m.cost;
                    focus_heat[weekday][hour] += m.quantity;
                } else if (m.type == REC_RETURN) {
                    d.revenue -= m.revenue;
                    d.cost -= m.cost;
                    d.returns += m.quantity;
                } else if (m.type == REC_RECEIVE) {
                    focus_received[index] += m.quantity;
                }
            }
        }
    }
    if (current_sale >= 0 && basket_in_period) baskets.push(current_basket);

    // ---- expenses
    for (std::size_t i = 0; i < expense_days.size; ++i) {
        long long day = expense_days[i];
        if (day < first_day || day > last_day) continue;
        expenses_in_period += expense_amounts[i];
        find_group(months, month_key(day))->extra += expense_amounts[i];
        find_group(expense_categories, expense_names[i])->extra += expense_amounts[i];
    }

    // ---- products: ABC classes, stock value, forecasts
    Product** ranked = new Product*[products.size > 0 ? products.size : 1];
    for (std::size_t i = 0; i < products.size; ++i) ranked[i] = &products[i];
    std::qsort(ranked, products.size, sizeof(Product*), by_revenue_desc);
    Scaled positive_revenue = 0;
    for (std::size_t i = 0; i < products.size; ++i) {
        if (ranked[i]->period.revenue > 0) positive_revenue += ranked[i]->period.revenue;
    }
    Scaled running = 0;
    for (std::size_t i = 0; i < products.size; ++i) {
        Product* p = ranked[i];
        if (p->period.revenue <= 0 || positive_revenue == 0) {
            p->abc = 'C';
            continue;
        }
        // A product's class is decided by where its revenue starts in the running total.
        Scaled share_before = mul_div(running, 100 * SCALE, positive_revenue);
        p->abc = share_before < 80 * SCALE ? 'A' : (share_before < 95 * SCALE ? 'B' : 'C');
        running += p->period.revenue;
    }

    Scaled stock_cost = 0, stock_retail = 0, dead_value = 0;
    long long low_count = 0, out_count = 0, dead_count = 0, reorder_count = 0;
    for (std::size_t i = 0; i < products.size; ++i) {
        Product& p = products[i];
        long long stock = p.stock > 0 ? p.stock : 0;
        stock_cost += stock * p.unit_cost;
        stock_retail += stock * p.price;
        Forecast fc = forecast_product(p, config);
        StockStatus status = STATUS_OK;
        long long idle_days = p.last_sale_day >= 0 ? config.today - p.last_sale_day : config.today - p.created_day;
        if (p.stock <= 0) {
            status = STATUS_OUT;
            ++out_count;
        } else if (p.stock <= p.threshold) {
            status = STATUS_LOW;
            ++low_count;
        } else if (idle_days >= DEAD_STOCK_DAYS) {
            status = STATUS_DEAD;
            ++dead_count;
            dead_value += p.stock * p.unit_cost;
        } else if (fc.suggested > 0) {
            status = STATUS_REORDER;
        } else if (fc.days_of_cover > OVERSTOCK_COVER_DAYS) {
            status = STATUS_OVERSTOCK;
        }
        if (fc.suggested > 0) ++reorder_count;
        long long sold = p.period.units;
        std::string sell_through = sold + stock > 0 ? decimal(100.0 * sold / static_cast<double>(sold + stock), 1) : "0.0";
        double forecast_30 = 0;
        for (int d = 1; d <= FORECAST_DAYS; ++d) forecast_30 += forecast_units(fc, config.today + d);
        out << "product\t" << p.id << '\t' << p.period.units << '\t' << money(p.period.revenue) << '\t'
            << money(p.period.revenue - p.period.cost) << '\t' << percent_of(p.period.revenue - p.period.cost, p.period.revenue)
            << '\t' << p.returned_units << '\t' << p.abc << '\t' << decimal(fc.level, 3) << '\t' << decimal(forecast_30, 1)
            << '\t' << (fc.days_of_cover < 0 ? std::string("") : decimal(fc.days_of_cover, 1)) << '\t' << fc.reorder_point
            << '\t' << fc.suggested << '\t' << sell_through << '\t'
            << (p.last_sale_day >= 0 ? std::to_string(config.today - p.last_sale_day) : std::string("")) << '\t'
            << status_name(status) << '\n';

        if (focus == &p) {
            // Stock at the end of each day, worked backwards from today's stock.
            long long* end_stock = new long long[config.focus_days];
            long long level = p.stock - focus_change_after;
            for (long long d = config.focus_days - 1; d >= 0; --d) {
                end_stock[d] = level;
                level -= focus_net_change[d];
            }
            for (long long d = 0; d < config.focus_days; ++d) {
                const Totals& t = focus_days[d];
                out << "pday\t" << iso_date(focus_first + d) << '\t' << t.units << '\t' << money(t.revenue) << '\t'
                    << money(t.revenue - t.cost) << '\t' << end_stock[d] << '\t' << focus_received[d] << '\t' << t.returns
                    << '\n';
            }
            delete[] end_stock;
            long long projected = p.stock;
            for (int d = 1; d <= FORECAST_DAYS; ++d) {
                double units = forecast_units(fc, config.today + d);
                projected -= static_cast<long long>(std::floor(units + 0.5));
                out << "pforecast\t" << iso_date(config.today + d) << '\t' << decimal(units, 2) << '\t'
                    << (projected > 0 ? projected : 0) << '\n';
            }
            for (int w = 0; w < WEEKDAYS; ++w) {
                for (int h = 0; h < HOURS; ++h) {
                    if (focus_heat[w][h] > 0) out << "pheat\t" << w << '\t' << h << '\t' << focus_heat[w][h] << '\n';
                }
            }
            out << "pstat\tsigma\t" << decimal(fc.sigma, 3) << '\n';
            out << "pstat\tpattern\t" << static_cast<int>(fc.pattern) << '\n';
            for (int w = 0; w < WEEKDAYS; ++w) out << "pweekday\t" << w << '\t' << decimal(fc.weekday[w], 3) << '\n';
        }
    }

    // ---- days, weeks, months
    long long ma_window = 7;
    for (long long i = 0; i < period_len; ++i) {
        Scaled sum = 0;
        long long n = 0;
        for (long long j = i; j >= 0 && j > i - ma_window; --j) {
            sum += days[j].revenue;
            ++n;
        }
        const Totals& d = days[i];
        out << "day\t" << iso_date(first_day + i) << '\t' << money(d.revenue) << '\t' << money(d.revenue - d.cost) << '\t'
            << d.receipts << '\t' << d.units << '\t' << money(d.returns) << '\t' << money(n > 0 ? mul_div(sum, 1, n) : 0)
            << '\n';
    }
    for (std::size_t i = 0; i < weeks.size; ++i) {
        const Totals& t = weeks[i].totals;
        out << "week\t" << weeks[i].key << '\t' << money(t.revenue) << '\t' << money(t.revenue - t.cost) << '\t'
            << t.receipts << '\t' << t.units << '\n';
    }
    for (std::size_t i = 0; i < months.size; ++i) {
        const Group& g = months[i];
        out << "month\t" << g.key << '\t' << money(g.totals.revenue) << '\t' << money(g.totals.revenue - g.totals.cost)
            << '\t' << money(g.extra) << '\t' << g.totals.receipts << '\n';
    }

    // ---- groups
    const char* group_names[4] = {"payment", "cashier", "customer", "category"};
    DynArray<Group>* group_lists[4] = {&payments, &cashiers, &customers, &categories};
    for (int g = 0; g < 4; ++g) {
        DynArray<Group>& list = *group_lists[g];
        for (std::size_t i = 0; i < list.size; ++i) {
            const Totals& t = list[i].totals;
            out << group_names[g] << '\t' << tsv_safe(list[i].key) << '\t' << t.receipts << '\t' << money(t.revenue) << '\t'
                << money(t.revenue - t.cost) << '\t' << t.units << '\n';
        }
    }
    for (std::size_t i = 0; i < expense_categories.size; ++i) {
        if (expense_categories[i].extra != 0) {
            out << "expense\t" << tsv_safe(expense_categories[i].key) << '\t' << money(expense_categories[i].extra) << '\n';
        }
    }
    for (int w = 0; w < WEEKDAYS; ++w) {
        for (int h = 0; h < HOURS; ++h) {
            if (heat_receipts[w][h] > 0 || heat_revenue[w][h] != 0) {
                out << "heat\t" << w << '\t' << h << '\t' << money(heat_revenue[w][h]) << '\t' << heat_receipts[w][h] << '\n';
            }
        }
    }

    // ---- basket size histogram
    if (baskets.size > 0) {
        std::qsort(baskets.data, baskets.size, sizeof(Scaled), scaled_ascending);
        std::size_t p95 = (baskets.size * 95) / 100;
        if (p95 >= baskets.size) p95 = baskets.size - 1;
        Scaled top = baskets[p95] > 0 ? baskets[p95] : SCALE;
        Scaled step = nice_step((top + BASKET_BINS - 1) / BASKET_BINS);
        long long counts[BASKET_BINS + 1];
        for (int b = 0; b <= BASKET_BINS; ++b) counts[b] = 0;
        for (std::size_t i = 0; i < baskets.size; ++i) {
            long long bin = baskets[i] <= 0 ? 0 : (baskets[i] - 1) / step;
            if (bin > BASKET_BINS) bin = BASKET_BINS;
            counts[bin] += 1;
        }
        for (int b = 0; b <= BASKET_BINS; ++b) {
            out << "basket\t" << money(step * b) << '\t' << (b == BASKET_BINS ? std::string("") : money(step * (b + 1)))
                << '\t' << counts[b] << '\n';
        }
    }

    // ---- summary figures
    Scaled gross_profit = total.revenue - total.cost;
    out << "summary\trevenue\t" << money(total.revenue) << '\n';
    out << "summary\tcogs\t" << money(total.cost) << '\n';
    out << "summary\tgross_profit\t" << money(gross_profit) << '\n';
    out << "summary\tmargin\t" << percent_of(gross_profit, total.revenue) << '\n';
    out << "summary\texpenses\t" << money(expenses_in_period) << '\n';
    out << "summary\tnet_profit\t" << money(gross_profit - expenses_in_period) << '\n';
    out << "summary\treceipts\t" << total.receipts << '\n';
    out << "summary\tunits\t" << total.units << '\n';
    out << "summary\taverage_basket\t" << money(total.receipts > 0 ? mul_div(total.revenue, 1, total.receipts) : 0) << '\n';
    out << "summary\titems_per_basket\t"
        << (total.receipts > 0 ? decimal(static_cast<double>(total.units) / total.receipts, 2) : std::string("0.00")) << '\n';
    out << "summary\treturns_value\t" << money(total.returns) << '\n';
    out << "summary\treturned_units\t" << returned_units << '\n';
    out << "summary\treturn_rate\t" << percent_of(total.returns, total.revenue + total.returns) << '\n';
    out << "summary\tdiscounts\t" << money(discounts) << '\n';
    out << "summary\tinventory_cost\t" << money(stock_cost) << '\n';
    out << "summary\tinventory_retail\t" << money(stock_retail) << '\n';
    out << "summary\tproduct_count\t" << products.size << '\n';
    out << "summary\tlow_stock_count\t" << low_count + out_count << '\n';
    out << "summary\tout_of_stock_count\t" << out_count << '\n';
    out << "summary\tdead_stock_count\t" << dead_count << '\n';
    out << "summary\tdead_stock_value\t" << money(dead_value) << '\n';
    out << "summary\treorder_count\t" << reorder_count << '\n';
    // Inventory turnover and GMROI per year (scaled up from the period), using today's stock as the average inventory.
    double days_in_period = static_cast<double>(period_len);
    double cost_now = static_cast<double>(stock_cost) / SCALE;
    double cogs = static_cast<double>(total.cost) / SCALE;
    double profit = static_cast<double>(gross_profit) / SCALE;
    out << "summary\tturnover\t" << (cost_now > 0 ? decimal(cogs / cost_now * 365.0 / days_in_period, 2) : "0.00") << '\n';
    out << "summary\tgmroi\t" << (cost_now > 0 ? decimal(profit / cost_now * 365.0 / days_in_period, 2) : "0.00") << '\n';
    out << "summary\tfirst_day\t" << iso_date(first_day) << '\n';
    out << "summary\tlast_day\t" << iso_date(last_day) << '\n';
    out << "summary\tperiod_days\t" << period_len << '\n';
    if (has_previous) {
        out << "summary\tprev_revenue\t" << money(previous.revenue) << '\n';
        out << "summary\tprev_gross_profit\t" << money(previous.revenue - previous.cost) << '\n';
        out << "summary\tprev_receipts\t" << previous.receipts << '\n';
    }

    delete[] ranked;
    delete[] days;
    delete[] focus_days;
    delete[] focus_net_change;
    delete[] focus_received;
    for (std::size_t i = 0; i < products.size; ++i) delete[] products[i].daily_units;
    return EXIT_OK;
}

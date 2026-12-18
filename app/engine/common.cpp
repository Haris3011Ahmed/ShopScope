#include "common.h"

#include <cctype>
#include <cstdio>

std::string to_lower(const std::string& text) {
    std::string out = text;
    for (std::size_t i = 0; i < out.size(); ++i) {
        out[i] = static_cast<char>(std::tolower(static_cast<unsigned char>(out[i])));
    }
    return out;
}

std::string trim(const std::string& text) {
    std::size_t start = 0;
    std::size_t end = text.size();
    while (start < end && (text[start] == ' ' || text[start] == '\t' || text[start] == '\r' || text[start] == '\n')) ++start;
    while (end > start && (text[end - 1] == ' ' || text[end - 1] == '\t' || text[end - 1] == '\r' || text[end - 1] == '\n')) --end;
    return text.substr(start, end - start);
}

std::string tsv_safe(const std::string& text) {
    std::string out = text;
    for (std::size_t i = 0; i < out.size(); ++i) {
        if (out[i] == '\t' || out[i] == '\n' || out[i] == '\r') out[i] = ' ';
    }
    return out;
}

bool parse_scaled(const std::string& raw, Scaled& out) {
    std::string text = trim(raw);
    if (text.empty()) return false;
    std::size_t i = 0;
    bool negative = false;
    if (text[i] == '-' || text[i] == '+') {
        negative = text[i] == '-';
        ++i;
    }
    Scaled whole = 0;
    Scaled fraction = 0;
    int fraction_digits = 0;
    bool seen_digit = false;
    bool seen_point = false;
    bool round_up = false;
    int extra_digits = 0;
    for (; i < text.size(); ++i) {
        char c = text[i];
        if (c == ',' && !seen_point) {
            continue;  // thousands separator
        } else if (c == '.' && !seen_point) {
            seen_point = true;
        } else if (c >= '0' && c <= '9') {
            seen_digit = true;
            if (seen_point) {
                if (fraction_digits == 4) {
                    // We store 4 decimals: the 5th digit rounds half up, later digits are dropped.
                    if (extra_digits == 0 && c >= '5') round_up = true;
                    ++extra_digits;
                    continue;
                }
                fraction = fraction * 10 + (c - '0');
                ++fraction_digits;
            } else {
                if (whole > 100000000000LL) return false;  // overflow guard
                whole = whole * 10 + (c - '0');
            }
        } else {
            return false;
        }
    }
    if (!seen_digit) return false;
    while (fraction_digits < 4) {
        fraction *= 10;
        ++fraction_digits;
    }
    out = whole * SCALE + fraction + (round_up ? 1 : 0);
    if (negative) out = -out;
    return true;
}

std::string format_scaled(Scaled value, int decimals) {
    bool negative = value < 0;
    if (negative) value = -value;
    Scaled divisor = 1;
    for (int d = decimals; d < 4; ++d) divisor *= 10;
    Scaled rounded = (value + divisor / 2) / divisor;  // half up
    Scaled unit = 1;
    for (int d = 0; d < decimals; ++d) unit *= 10;
    std::string text = std::to_string(rounded / unit);
    if (decimals > 0) {
        std::string frac = std::to_string(rounded % unit);
        while (static_cast<int>(frac.size()) < decimals) frac = "0" + frac;
        text += "." + frac;
    }
    return negative && rounded != 0 ? "-" + text : text;
}

bool parse_long(const std::string& raw, long long& out) {
    std::string text = trim(raw);
    if (text.empty()) return false;
    std::size_t i = 0;
    bool negative = false;
    if (text[0] == '-' || text[0] == '+') {
        negative = text[0] == '-';
        i = 1;
    }
    if (i == text.size()) return false;
    long long value = 0;
    for (; i < text.size(); ++i) {
        char c = text[i];
        if (c < '0' || c > '9') return false;
        if (value > 922337203685477580LL) return false;  // overflow guard
        value = value * 10 + (c - '0');
    }
    out = negative ? -value : value;
    return true;
}

void split_tabs(const std::string& line, DynArray<std::string>& fields) {
    fields.clear();
    std::size_t end = line.size();
    if (end > 0 && line[end - 1] == '\r') --end;
    std::size_t start = 0;
    for (std::size_t i = 0; i <= end; ++i) {
        if (i == end || line[i] == '\t') {
            fields.push(line.substr(start, i - start));
            start = i + 1;
        }
    }
}

Scaled mul_div(Scaled a, Scaled b, Scaled c) {
    if (c == 0) return 0;
    __int128 product = static_cast<__int128>(a) * b;
    bool negative = (product < 0) != (c < 0);
    if (product < 0) product = -product;
    __int128 divisor = c < 0 ? -static_cast<__int128>(c) : c;
    __int128 result = (product + divisor / 2) / divisor;
    return static_cast<Scaled>(negative ? -result : result);
}

long long floor_div(long long a, long long b) {
    long long q = a / b;
    if ((a % b != 0) && ((a < 0) != (b < 0))) --q;
    return q;
}

// Howard Hinnant's civil calendar algorithms.
long long days_from_civil(long long y, unsigned m, unsigned d) {
    y -= m <= 2;
    const long long era = floor_div(y, 400);
    const unsigned yoe = static_cast<unsigned>(y - era * 400);
    const unsigned doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
    const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return era * 146097 + static_cast<long long>(doe) - 719468;
}

void civil_from_days(long long z, long long& year, unsigned& month, unsigned& day) {
    z += 719468;
    const long long era = floor_div(z, 146097);
    const unsigned doe = static_cast<unsigned>(z - era * 146097);
    const unsigned yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    const unsigned doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    const unsigned mp = (5 * doy + 2) / 153;
    day = doy - (153 * mp + 2) / 5 + 1;
    month = mp < 10 ? mp + 3 : mp - 9;
    year = static_cast<long long>(yoe) + era * 400 + (month <= 2);
}

std::string iso_date(long long days) {
    long long y;
    unsigned m, d;
    civil_from_days(days, y, m, d);
    char buffer[16];
    std::snprintf(buffer, sizeof buffer, "%04lld-%02u-%02u", y, m, d);
    return buffer;
}

int weekday_of(long long days) {
    // 1970-01-01 was a Thursday (3 when Monday is 0).
    long long w = (days + 3) % 7;
    if (w < 0) w += 7;
    return static_cast<int>(w);
}

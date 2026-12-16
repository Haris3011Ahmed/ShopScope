#include "common.h"

#include <cctype>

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

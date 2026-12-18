// Shared building blocks for the ShopScope engine (ssengine).
//
// Course concepts used throughout the engine:
//   * structs and enums for every record and status type
//   * fixed arrays for small lookup tables (column aliases, age buckets)
//   * dynamic memory: DynArray grows with new[] / delete[]
//   * pointers: cost layers form a linked queue (see costing.cpp)
//   * file handling: every module reads an input file and writes output files
#ifndef SSENGINE_COMMON_H
#define SSENGINE_COMMON_H

#include <cstddef>
#include <fstream>
#include <string>

// Exit codes returned to Python.
enum ExitCode {
    EXIT_OK = 0,
    EXIT_VALIDATION_FAILED = 1,  // input was readable but has invalid rows (see errors file)
    EXIT_USAGE = 2,              // wrong arguments
    EXIT_IO = 3,                 // a file could not be opened or read
};

// Growable array that owns its memory. Grows by doubling with new[]/delete[].
// Copying is disabled so two arrays never free the same block.
template <typename T>
struct DynArray {
    T* data;
    std::size_t size;
    std::size_t capacity;

    DynArray() : data(nullptr), size(0), capacity(0) {}
    ~DynArray() { delete[] data; }
    DynArray(const DynArray&) = delete;
    DynArray& operator=(const DynArray&) = delete;

    void reserve(std::size_t wanted) {
        if (wanted <= capacity) return;
        std::size_t next = capacity == 0 ? 8 : capacity;
        while (next < wanted) next *= 2;
        T* grown = new T[next];
        for (std::size_t i = 0; i < size; ++i) grown[i] = static_cast<T&&>(data[i]);
        delete[] data;
        data = grown;
        capacity = next;
    }
    void push(const T& value) {
        if (size == capacity) reserve(size + 1);
        data[size++] = value;
    }
    void clear() { size = 0; }
    T& operator[](std::size_t i) { return data[i]; }
    const T& operator[](std::size_t i) const { return data[i]; }
};

// Money and quantities are fixed-point integers, never float:
// 1 unit of "Scaled" is 1/10,000 (four decimal places), so 12.5 -> 125000.
typedef long long Scaled;
const Scaled SCALE = 10000;

// Parse a plain decimal such as "1,250.75" or "-3" into Scaled.
// Returns false for anything that is not a number. A 5th decimal rounds half up.
bool parse_scaled(const std::string& raw, Scaled& out);

// Write a Scaled value with exactly `decimals` digits after the point, rounding half up.
std::string format_scaled(Scaled value, int decimals);

// Lower-case copy, and trimmed copy (spaces, tabs, CR).
std::string to_lower(const std::string& text);
std::string trim(const std::string& text);

// Replace tabs and line breaks so a value is safe inside a TSV output field.
std::string tsv_safe(const std::string& text);

// Whole number such as "42" or "-7"; false for anything else.
bool parse_long(const std::string& text, long long& out);

// Split one line on tabs into `fields` (cleared first). A trailing CR is dropped.
void split_tabs(const std::string& line, DynArray<std::string>& fields);

// a * b / c rounded half away from zero, without overflowing 64 bits in between.
Scaled mul_div(Scaled a, Scaled b, Scaled c);

// Days since 1970-01-01 <-> calendar date (proleptic Gregorian), and "YYYY-MM-DD".
long long days_from_civil(long long year, unsigned month, unsigned day);
void civil_from_days(long long days, long long& year, unsigned& month, unsigned& day);
std::string iso_date(long long days);

// 0 = Monday ... 6 = Sunday for a day number (1970-01-01 was a Thursday).
int weekday_of(long long days);

// Floor division that rounds towards minus infinity (for dates before 1970).
long long floor_div(long long a, long long b);

#endif

// RFC 4180 CSV reader: quoted fields, "" escapes, quoted line breaks, CRLF, UTF-8 BOM.
#ifndef SSENGINE_CSV_READER_H
#define SSENGINE_CSV_READER_H

#include <string>

#include "common.h"

// One parsed record. `line` is the 1-based line where the record starts,
// so error messages point at the row a person sees in a spreadsheet.
struct CsvRecord {
    DynArray<std::string>* fields;
    int line;
};

// States of the character-by-character parser.
enum ParseState {
    FIELD_START,     // at the start of a field
    IN_UNQUOTED,     // inside a plain field
    IN_QUOTED,       // inside "..."
    QUOTE_IN_QUOTED  // saw a " inside a quoted field: either "" or the closing quote
};

struct CsvTable {
    DynArray<CsvRecord> records;
    ~CsvTable();
};

// Reads the whole file. Blank records are skipped.
// Returns false if the file cannot be opened; sets `error` for malformed quoting.
bool read_csv_file(const char* path, CsvTable& table, std::string& error);

#endif

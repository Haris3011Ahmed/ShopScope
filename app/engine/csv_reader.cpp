#include "csv_reader.h"

#include <fstream>
#include <sstream>

CsvTable::~CsvTable() {
    for (std::size_t i = 0; i < records.size; ++i) delete records[i].fields;
}

static bool record_is_blank(const DynArray<std::string>* fields) {
    for (std::size_t i = 0; i < fields->size; ++i) {
        if (!trim((*fields)[i]).empty()) return false;
    }
    return true;
}

static void finish_record(CsvTable& table, DynArray<std::string>*& fields, int start_line) {
    if (record_is_blank(fields)) {
        delete fields;
    } else {
        CsvRecord record;
        record.fields = fields;
        record.line = start_line;
        table.records.push(record);
    }
    fields = new DynArray<std::string>();
}

bool read_csv_file(const char* path, CsvTable& table, std::string& error) {
    std::ifstream in(path, std::ios::binary);
    if (!in) return false;
    std::stringstream buffer;
    buffer << in.rdbuf();
    std::string text = buffer.str();

    std::size_t i = 0;
    if (text.size() >= 3 && static_cast<unsigned char>(text[0]) == 0xEF &&
        static_cast<unsigned char>(text[1]) == 0xBB && static_cast<unsigned char>(text[2]) == 0xBF) {
        i = 3;  // skip the UTF-8 byte order mark Excel adds
    }

    ParseState state = FIELD_START;
    DynArray<std::string>* fields = new DynArray<std::string>();
    std::string field;
    int line = 1;
    int record_line = 1;

    for (; i < text.size(); ++i) {
        char c = text[i];
        if (state == IN_QUOTED) {
            if (c == '"') {
                state = QUOTE_IN_QUOTED;
            } else {
                if (c == '\n') ++line;
                field += c;
            }
        } else if (state == QUOTE_IN_QUOTED) {
            if (c == '"') {  // "" is an escaped quote
                field += '"';
                state = IN_QUOTED;
            } else if (c == ',') {
                fields->push(field);
                field.clear();
                state = FIELD_START;
            } else if (c == '\r' || c == '\n') {
                if (c == '\r' && i + 1 < text.size() && text[i + 1] == '\n') ++i;
                fields->push(field);
                field.clear();
                finish_record(table, fields, record_line);
                ++line;
                record_line = line;
                state = FIELD_START;
            } else {
                error = "Line " + std::to_string(line) + ": unexpected character after a closing quote.";
                delete fields;
                return true;
            }
        } else {  // FIELD_START or IN_UNQUOTED
            if (c == '"' && state == FIELD_START) {
                state = IN_QUOTED;
            } else if (c == ',') {
                fields->push(field);
                field.clear();
                state = FIELD_START;
            } else if (c == '\r' || c == '\n') {
                if (c == '\r' && i + 1 < text.size() && text[i + 1] == '\n') ++i;
                fields->push(field);
                field.clear();
                finish_record(table, fields, record_line);
                ++line;
                record_line = line;
                state = FIELD_START;
            } else {
                field += c;
                state = IN_UNQUOTED;
            }
        }
    }
    if (state == IN_QUOTED) {
        error = "Line " + std::to_string(record_line) + ": a quoted field is never closed.";
        delete fields;
        return true;
    }
    if (state != FIELD_START || !field.empty() || fields->size > 0) {
        fields->push(field);
    }
    finish_record(table, fields, record_line);
    delete fields;
    return true;
}

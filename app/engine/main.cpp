// ssengine: ShopScope's C++ engine. One binary, one module per sub-command.
// Every module reads input files and writes output files; Python stores the results.
#include <cstring>
#include <iostream>

#include "common.h"
#include "costing_module.h"
#include "import_module.h"

enum Module { MODULE_UNKNOWN, MODULE_IMPORT, MODULE_COSTING };

static Module module_from_name(const char* name) {
    if (std::strcmp(name, "import") == 0) return MODULE_IMPORT;
    if (std::strcmp(name, "costing") == 0) return MODULE_COSTING;
    return MODULE_UNKNOWN;
}

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "usage: ssengine <import|costing> ...\n";
        return EXIT_USAGE;
    }
    switch (module_from_name(argv[1])) {
        case MODULE_IMPORT: return run_import(argc, argv);
        case MODULE_COSTING: return run_costing(argc, argv);
        default:
            std::cerr << "unknown module: " << argv[1] << "\n";
            return EXIT_USAGE;
    }
}

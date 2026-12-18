// ssengine: ShopScope's C++ engine. One binary, one module per sub-command.
// Every module reads input files and writes output files; Python stores the results.
//
//   import     validate an uploaded catalog or sales CSV
//   costing    FIFO cost layers and stock age (nightly)
//   wac        weighted-average cost after stock is received
//   cart       POS totals: discounts, tax, change
//   shift      X and Z reports for a till shift
//   analytics  sales, profit, products, forecasts and reorder points
#include <cstring>
#include <iostream>

#include "analytics_module.h"
#include "cart_module.h"
#include "common.h"
#include "costing_module.h"
#include "import_module.h"
#include "shift_module.h"
#include "wac_module.h"

enum Module { MODULE_UNKNOWN, MODULE_IMPORT, MODULE_COSTING, MODULE_WAC, MODULE_CART, MODULE_SHIFT, MODULE_ANALYTICS };

// Fixed table of module names, searched with a loop.
struct ModuleName {
    const char* name;
    Module module;
};

const int MODULE_COUNT = 6;
const ModuleName MODULES[MODULE_COUNT] = {
    {"import", MODULE_IMPORT}, {"costing", MODULE_COSTING}, {"wac", MODULE_WAC},
    {"cart", MODULE_CART},     {"shift", MODULE_SHIFT},     {"analytics", MODULE_ANALYTICS},
};

static Module module_from_name(const char* name) {
    for (int i = 0; i < MODULE_COUNT; ++i) {
        if (std::strcmp(name, MODULES[i].name) == 0) return MODULES[i].module;
    }
    return MODULE_UNKNOWN;
}

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "usage: ssengine <import|costing|wac|cart|shift|analytics> ...\n";
        return EXIT_USAGE;
    }
    switch (module_from_name(argv[1])) {
        case MODULE_IMPORT: return run_import(argc, argv);
        case MODULE_COSTING: return run_costing(argc, argv);
        case MODULE_WAC: return run_wac(argc, argv);
        case MODULE_CART: return run_cart(argc, argv);
        case MODULE_SHIFT: return run_shift(argc, argv);
        case MODULE_ANALYTICS: return run_analytics(argc, argv);
        default:
            std::cerr << "unknown module: " << argv[1] << "\n";
            return EXIT_USAGE;
    }
}

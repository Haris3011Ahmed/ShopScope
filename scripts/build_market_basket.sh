#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
g++ -std=c++17 -O2 app/cpp/market_basket.cpp -o app/cpp/market_basket
chmod +x app/cpp/market_basket
g++ -std=c++17 -O2 app/cpp/costing.cpp -o app/cpp/costing
chmod +x app/cpp/costing
g++ -std=c++17 -O2 app/cpp/summary.cpp -o app/cpp/summary
chmod +x app/cpp/summary
g++ -std=c++17 -O2 app/cpp/inventory_filter.cpp -o app/cpp/inventory_filter
chmod +x app/cpp/inventory_filter
g++ -std=c++17 -O2 app/cpp/csv_rows.cpp -o app/cpp/csv_rows
chmod +x app/cpp/csv_rows
echo "ShopScope C++ engines built successfully."

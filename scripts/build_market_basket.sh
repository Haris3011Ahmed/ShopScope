#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
g++ -std=c++17 -O2 app/cpp/market_basket.cpp -o app/cpp/market_basket
chmod +x app/cpp/market_basket
echo "C++ Market Basket engine built successfully."

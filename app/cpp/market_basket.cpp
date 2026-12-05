// ShopScope Market Basket Analysis: pairwise association mining in standard C++17.
// Input: one transaction per line: transaction_id<TAB>product_id<TAB>product_name
// Output: CSV rows: product_a,product_b,pair_count,a_count,b_count,transactions
#include <algorithm>
#include <iomanip>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

struct Product { std::string name; int count = 0; };

int main() {
    std::map<std::string, std::set<int>> baskets;
    std::map<int, Product> products;
    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.empty()) continue;
        std::stringstream ss(line);
        std::string transaction, id_text, name;
        if (!std::getline(ss, transaction, '\t') || !std::getline(ss, id_text, '\t') || !std::getline(ss, name)) continue;
        try {
            int id = std::stoi(id_text);
            baskets[transaction].insert(id);
            products[id].name = name;
        } catch (...) { continue; }
    }
    const int total = static_cast<int>(baskets.size());
    std::map<std::pair<int,int>, int> pairs;
    for (const auto& basket : baskets) {
        for (int id : basket.second) products[id].count++;
        for (auto a = basket.second.begin(); a != basket.second.end(); ++a)
            for (auto b = std::next(a); b != basket.second.end(); ++b)
                pairs[{*a, *b}]++;
    }
    std::cout << "product_a\tproduct_b\tpair_count\ta_count\tb_count\ttransactions\n";
    for (const auto& entry : pairs) {
        int a = entry.first.first, b = entry.first.second;
        std::cout << a << '\t' << b << '\t' << entry.second << '\t'
                  << products[a].count << '\t' << products[b].count << '\t' << total << '\n';
    }
    return 0;
}

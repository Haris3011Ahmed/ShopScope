"""Write a matching demo catalog and demo sales history for ShopScope.

Run from the project root:  python scripts/generate_demo_dataset.py
Outputs data/demo_catalog.csv (for Import Data) and data/demo_sales.csv
(for Product Pair Insights -> Import historical sales). No database needed.
"""
import argparse
import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

PKT = timezone(timedelta(hours=5))

# name, category, cost, price, stock, min_threshold, popularity weight
CATALOG = [
    ("Basmati Rice 5kg", "Staples", 1650, 1950, 38, 10, 5),
    ("Chakki Atta 10kg", "Staples", 1180, 1380, 22, 8, 6),
    ("Cooking Oil 1L", "Staples", 520, 610, 45, 12, 6),
    ("Desi Ghee 1kg", "Staples", 1850, 2150, 6, 8, 2),
    ("White Sugar 1kg", "Staples", 150, 175, 60, 20, 7),
    ("Red Lentils 1kg", "Staples", 290, 340, 30, 10, 3),
    ("Iodised Salt 800g", "Staples", 45, 60, 70, 15, 3),
    ("Fresh Milk 1L", "Dairy & Eggs", 210, 240, 40, 15, 10),
    ("Farm Eggs (12)", "Dairy & Eggs", 330, 380, 25, 10, 8),
    ("Salted Butter 200g", "Dairy & Eggs", 360, 420, 14, 6, 4),
    ("Plain Yogurt 1kg", "Dairy & Eggs", 230, 270, 18, 8, 5),
    ("Cheddar Cheese Slices", "Dairy & Eggs", 480, 560, 4, 5, 2),
    ("White Bread Large", "Bakery", 140, 170, 30, 10, 9),
    ("Rusk 300g", "Bakery", 160, 195, 26, 8, 4),
    ("Plain Cake Slice Pack", "Bakery", 210, 250, 12, 5, 2),
    ("Black Tea 450g", "Beverages", 820, 950, 28, 8, 6),
    ("Cola 1.5L", "Beverages", 170, 210, 48, 15, 7),
    ("Mineral Water 1.5L", "Beverages", 75, 100, 80, 20, 8),
    ("Mango Juice 1L", "Beverages", 230, 280, 20, 8, 3),
    ("Instant Coffee 100g", "Beverages", 620, 740, 3, 4, 1),
    ("Potato Chips Large", "Snacks", 90, 120, 55, 15, 7),
    ("Chocolate Biscuits", "Snacks", 55, 75, 64, 20, 6),
    ("Salted Peanuts 200g", "Snacks", 140, 180, 20, 8, 2),
    ("Chocolate Bar", "Snacks", 95, 130, 40, 12, 4),
    ("Spaghetti 500g", "Pantry", 210, 260, 24, 8, 3),
    ("Tomato Ketchup 800g", "Pantry", 330, 395, 18, 6, 4),
    ("Mayonnaise 500ml", "Pantry", 390, 460, 9, 6, 2),
    ("Instant Noodles 5-pack", "Pantry", 230, 280, 42, 12, 5),
    ("Biryani Masala", "Pantry", 95, 120, 35, 10, 4),
    ("Toothpaste 150g", "Personal Care", 260, 310, 22, 8, 3),
    ("Toothbrush Medium", "Personal Care", 110, 150, 30, 10, 2),
    ("Shampoo 400ml", "Personal Care", 690, 820, 16, 6, 3),
    ("Conditioner 400ml", "Personal Care", 710, 850, 5, 6, 1),
    ("Bath Soap 3-pack", "Personal Care", 340, 400, 27, 8, 4),
    ("Baby Diapers Size 4", "Baby Care", 2350, 2700, 10, 4, 2),
    ("Baby Wipes 80", "Baby Care", 380, 450, 15, 6, 2),
    ("Dishwashing Liquid 500ml", "Household", 260, 310, 21, 8, 3),
    ("Laundry Detergent 1kg", "Household", 560, 650, 19, 6, 3),
    ("Tissue Box", "Household", 140, 180, 33, 10, 3),
    ("Garbage Bags Roll", "Household", 190, 240, 2, 5, 1),
]

# Products that are often bought together: (a, b, chance a pair basket picks it).
PAIRS = [
    ("White Bread Large", "Salted Butter 200g", 9),
    ("White Bread Large", "Farm Eggs (12)", 8),
    ("Black Tea 450g", "Fresh Milk 1L", 10),
    ("Rusk 300g", "Fresh Milk 1L", 5),
    ("Basmati Rice 5kg", "Biryani Masala", 6),
    ("Chakki Atta 10kg", "Cooking Oil 1L", 6),
    ("Potato Chips Large", "Cola 1.5L", 9),
    ("Spaghetti 500g", "Tomato Ketchup 800g", 5),
    ("Shampoo 400ml", "Conditioner 400ml", 4),
    ("Toothpaste 150g", "Toothbrush Medium", 4),
    ("Baby Diapers Size 4", "Baby Wipes 80", 4),
    ("Dishwashing Liquid 500ml", "Laundry Detergent 1kg", 3),
    ("Instant Noodles 5-pack", "Cola 1.5L", 3),
]

CASHIERS = ["admin"]
CUSTOMERS = [f"DEMO Customer {n:02d}" for n in range(1, 61)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipts", type=int, default=900)
    parser.add_argument("--days", type=int, default=150)
    parser.add_argument("--end", default="2026-12-14", help="last sale date (YYYY-MM-DD)")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--out", default="data")
    args = parser.parse_args()
    rng = random.Random(args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    with (out / "demo_catalog.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["name", "category", "cost_price", "sell_price", "stock_quantity", "min_threshold"])
        for name, category, cost, price, stock, threshold, _ in CATALOG:
            writer.writerow([name, category, cost, price, stock, threshold])

    names = [row[0] for row in CATALOG]
    weights = [row[6] for row in CATALOG]
    end = datetime.fromisoformat(args.end).replace(tzinfo=PKT)
    start = end - timedelta(days=args.days - 1)

    # Spread receipts over days with weekend peaks and gentle month-on-month growth.
    day_weights = []
    for offset in range(args.days):
        day = start + timedelta(days=offset)
        weekend = 1.45 if day.weekday() in (4, 5, 6) else 1.0  # Fri to Sun
        growth = 0.75 + 0.5 * offset / max(args.days - 1, 1)
        day_weights.append(weekend * growth * rng.uniform(0.8, 1.2))
    days = sorted(rng.choices(range(args.days), weights=day_weights, k=args.receipts))

    rows = []
    for n, offset in enumerate(days, start=1):
        basket = {}
        if rng.random() < 0.7:
            a, b, _ = rng.choices(PAIRS, weights=[p[2] for p in PAIRS])[0]
            basket[a] = rng.choices([1, 2], [0.85, 0.15])[0]
            basket[b] = rng.choices([1, 2], [0.85, 0.15])[0]
        for name in rng.choices(names, weights=weights, k=rng.choices([0, 1, 2, 3], [0.2, 0.4, 0.28, 0.12])[0]):
            basket.setdefault(name, rng.choices([1, 2, 3], [0.8, 0.16, 0.04])[0])
        if not basket:
            basket[rng.choices(names, weights=weights)[0]] = 1
        hour = rng.choices(range(9, 23), weights=[2, 3, 4, 4, 3, 3, 4, 5, 7, 9, 9, 7, 4, 2])[0]
        sold_at = (start + timedelta(days=offset)).replace(hour=hour, minute=rng.randrange(60),
                                                            second=rng.randrange(60), microsecond=n)
        key = f"DEMO-{n:05d}"
        customer = rng.choice(CUSTOMERS) if rng.random() < 0.6 else "DEMO Walk-in"
        method = "card" if rng.random() < 0.3 else "cash"
        for name, quantity in basket.items():
            rows.append([key, sold_at.isoformat(), rng.choice(CASHIERS), customer, method, name, quantity])

    with (out / "demo_sales.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["receipt_key", "sold_at", "cashier_username", "customer_name",
                         "payment_method", "product_name", "quantity"])
        writer.writerows(rows)
    print(f"Wrote {len(CATALOG)} products and {args.receipts} receipts ({len(rows)} lines) to {out}/")


if __name__ == "__main__":
    main()

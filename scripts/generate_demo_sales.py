"""Generate realistic, clearly labelled historical demo sales from the live catalog.
Run from the project root: python scripts/generate_demo_sales.py --receipts 240
"""
import argparse, csv, random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from app import create_app
from app.extensions import db
from app.models import Product, User

parser = argparse.ArgumentParser()
parser.add_argument('--receipts', type=int, default=240)
parser.add_argument('--seed', type=int, default=42)
parser.add_argument('--output', default='data/demo_sales_import.csv')
args = parser.parse_args()
if not 1 <= args.receipts <= 5000:
    raise SystemExit('Choose between 1 and 5,000 receipts.')
random.seed(args.seed)
app = create_app()
with app.app_context():
    products = db.session.query(Product).filter(Product.is_active.is_(True)).all()
    users = db.session.query(User).filter(User.is_active.is_(True), User.role.in_(['owner','cashier'])).all()
    if len(products) < 2: raise SystemExit('Import at least two active products before generating sales.')
    if not users: raise SystemExit('Create an active owner or cashier account first.')
    cashier = next((u for u in users if u.role == 'cashier'), users[0])
    # Product pairs recur deliberately, while the remaining basket items are random.
    ordered = sorted(products, key=lambda p: p.id)
    pairs = [(ordered[i], ordered[(i+1) % len(ordered)]) for i in range(min(10, len(ordered)))]
    now = datetime.now(timezone.utc)
    path = Path(args.output); path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8-sig') as handle:
        writer = csv.writer(handle)
        writer.writerow(['receipt_key','sold_at','cashier_username','customer_name','payment_method','product_name','quantity'])
        for n in range(args.receipts):
            basket = {}
            if random.random() < .72:
                a,b = random.choice(pairs)
                basket[a.id] = (a, random.choices([1,2,3],[.78,.19,.03])[0])
                basket[b.id] = (b, random.choices([1,2,3],[.82,.16,.02])[0])
            extras = random.randint(0,3)
            for product in random.sample(products, min(extras, len(products))):
                if product.id in basket: continue
                basket[product.id] = (product, random.choices([1,2,3],[.84,.14,.02])[0])
            sold_at = now - timedelta(days=random.randint(0,89), minutes=random.randint(0,1439))
            key = f'DEMO-{now:%Y%m%d}-{n+1:05d}'
            customer = f'DEMO Customer {random.randint(1,75):02d}' if random.random() < .65 else 'DEMO Walk-in'
            method = random.choices(['cash','card'],[.72,.28])[0]
            for product, qty in basket.values():
                writer.writerow([key, sold_at.isoformat(), cashier.username, customer, method, product.name, qty])
    print(f'Created {path} with {args.receipts} demo receipts using {len(products)} active products and cashier {cashier.username!r}.')

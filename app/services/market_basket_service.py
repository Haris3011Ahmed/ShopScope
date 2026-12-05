"""Bridge between ShopScope's sale records and the C++ market-basket engine."""
import csv
import os
import shutil
import subprocess
from pathlib import Path
from sqlalchemy import func, select
from app.models import Product, Return, ReturnItem, SaleItem

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "app" / "cpp" / "market_basket.cpp"


class MarketBasketError(RuntimeError):
    pass


def _binary_path():
    configured = os.getenv("SHOPSCOPE_MARKET_BASKET_BIN")
    if configured:
        return Path(configured)
    return SOURCE.with_name("market_basket.exe" if os.name == "nt" else "market_basket")


def _ensure_binary():
    binary = _binary_path()
    if binary.exists():
        return binary
    compiler = shutil.which("g++") or shutil.which("clang++")
    if not compiler:
        raise MarketBasketError("C++ compiler not found. Install MinGW-w64 (g++) and run scripts\\build_market_basket.bat, then refresh this page.")
    command = [compiler, "-std=c++17", "-O2", str(SOURCE), "-o", str(binary)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise MarketBasketError("Could not compile the C++ engine: " + (result.stderr.strip() or "compiler error"))
    return binary


def analyse_market_basket(db_session, min_support=0.02, min_confidence=0.15):
    """Analyse completed POS receipts directly from PostgreSQL on every page load.

    Fully returned product lines are excluded. Partially returned lines remain
    in the basket because the customer did purchase that product.
    """
    rows = db_session.execute(
        select(
            SaleItem.sale_id,
            SaleItem.product_id,
            Product.name,
            SaleItem.quantity,
        )
        .join(Product, Product.id == SaleItem.product_id)
        .order_by(SaleItem.sale_id, SaleItem.product_id)
    ).all()
    if not rows:
        return {"transactions": 0, "rules": [], "min_support": min_support,
                "min_confidence": min_confidence}

    returned_rows = db_session.execute(
        select(Return.sale_id, ReturnItem.product_id, func.sum(ReturnItem.quantity))
        .join(ReturnItem, ReturnItem.return_id == Return.id)
        .group_by(Return.sale_id, ReturnItem.product_id)
    ).all()
    returned = {(sale_id, product_id): int(quantity or 0)
                for sale_id, product_id, quantity in returned_rows}

    names = {}
    lines = []
    for sale_id, product_id, product_name, sold_quantity in rows:
        # Ignore a line only when its entire sold quantity has been returned.
        if returned.get((sale_id, product_id), 0) >= int(sold_quantity):
            continue
        name = product_name or f"Product #{product_id}"
        names[product_id] = name
        safe_name = name.replace("\t", " ").replace("\n", " ").replace("\r", " ")
        lines.append(f"{sale_id}\t{product_id}\t{safe_name}")

    if not lines:
        return {"transactions": 0, "rules": [], "min_support": min_support,
                "min_confidence": min_confidence}

    binary = _ensure_binary()
    result = subprocess.run([str(binary)], input="\n".join(lines) + "\n",
                            capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise MarketBasketError(result.stderr.strip() or "C++ analysis failed")

    reader = csv.DictReader(result.stdout.splitlines(), delimiter="\t")
    rules = []
    for row in reader:
        pair_count = int(row["pair_count"])
        a_count = int(row["a_count"])
        b_count = int(row["b_count"])
        total = int(row["transactions"])
        if not total or not a_count or not b_count:
            continue
        support = pair_count / total
        if support < min_support:
            continue
        for source_id, target_id, source_count, target_count in (
            (int(row["product_a"]), int(row["product_b"]), a_count, b_count),
            (int(row["product_b"]), int(row["product_a"]), b_count, a_count),
        ):
            confidence = pair_count / source_count
            lift = confidence / (target_count / total)
            if confidence >= min_confidence:
                rules.append({
                    "source": names.get(source_id, f"Product #{source_id}"),
                    "target": names.get(target_id, f"Product #{target_id}"),
                    "support": support,
                    "confidence": confidence,
                    "lift": lift,
                    "pair_count": pair_count,
                    "transactions": total,
                })
    rules.sort(key=lambda rule: (rule["lift"], rule["confidence"], rule["support"]),
               reverse=True)
    return {"transactions": len({line.split("\t", 1)[0] for line in lines}),
            "rules": rules[:50], "min_support": min_support,
            "min_confidence": min_confidence}

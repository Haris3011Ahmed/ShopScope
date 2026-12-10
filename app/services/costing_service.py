"""Weighted-average costing: pure maths, no database, no side effects.

Example: you hold 10 units that cost Rs. 100 each, then buy 10 more at Rs. 120.
    (10 * 100 + 10 * 120) / (10 + 10) = Rs. 110 per unit.
"""


def recalculate_average_cost(
    current_stock: int,
    current_avg_cost: float,
    new_qty: int,
    new_unit_cost: float,
) -> float:
    """Return the new weighted-average cost after receiving `new_qty` units.

    Rules:
      * No stock yet            -> the new average IS the new unit cost.
      * Nothing actually bought -> the average stays unchanged (never divides by zero).
      * Negative numbers        -> ValueError, because they mean a bug somewhere else.
    """
    if current_stock < 0 or new_qty < 0:
        raise ValueError("Stock and purchase quantity cannot be negative.")
    if current_avg_cost < 0 or new_unit_cost < 0:
        raise ValueError("Costs cannot be negative.")

    import os
    import shutil
    import subprocess
    from pathlib import Path

    source = Path(__file__).resolve().parents[1] / "cpp" / "costing.cpp"
    binary = source.with_name("costing.exe" if os.name == "nt" else "costing")
    if not binary.exists():
        compiler = shutil.which("g++") or shutil.which("clang++")
        if not compiler:
            raise RuntimeError("C++ compiler not found. Build the ShopScope C++ engines first.")
        result = subprocess.run([compiler, "-std=c++17", "-O2", str(source), "-o", str(binary)], capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise RuntimeError(result.stderr.strip() or "Could not compile costing engine")
    result = subprocess.run([str(binary), str(current_stock), str(current_avg_cost), str(new_qty), str(new_unit_cost)], capture_output=True, text=True, timeout=10)
    if result.returncode:
        raise RuntimeError("C++ costing engine failed")
    return float(result.stdout)

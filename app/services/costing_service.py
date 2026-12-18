"""Weighted-average costing, worked out by the C++ engine's `wac` module.

Example: you hold 10 units that cost Rs. 100 each, then buy 10 more at Rs. 120.
    (10 * 100 + 10 * 120) / (10 + 10) = Rs. 110 per unit.

This runs inside the purchase transaction, so stock and cost always change together.
The engine's costing module replays the full history later (FIFO layers, stock age).
"""
from __future__ import annotations

from app.services import engine


class CostingError(ValueError):
    pass


def average_costs(receipts: list[tuple[int, int, float, int, float]]) -> list[float]:
    """New average cost after each receipt, in order.

    Each receipt is (product id, stock before, average before, quantity, unit cost). A product
    that appears again continues from the previous line's result, like a purchase order with
    the same product listed twice.
    """
    for _, stock, average, quantity, unit_cost in receipts:
        if stock < 0 or quantity < 0:
            raise CostingError("Stock and purchase quantity cannot be negative.")
        if average < 0 or unit_cost < 0:
            raise CostingError("Costs cannot be negative.")
    lines = "".join(f"{pid}\t{stock}\t{float(average):.4f}\t{quantity}\t{float(unit_cost):.4f}\n"
                    for pid, stock, average, quantity, unit_cost in receipts)
    result = engine.run("wac", input_name="receipts.tsv", input_bytes=lines.encode("utf-8"))
    if result.code != engine.EXIT_OK:
        raise CostingError("; ".join(result.errors))
    return [float(fields[2]) for fields in engine.tsv_rows(result.output)]


def recalculate_average_cost(current_stock: int, current_avg_cost: float, new_qty: int, new_unit_cost: float) -> float:
    """Return the new weighted-average cost (4 decimal places) after receiving `new_qty` units.

    Rules (applied in the engine):
      * No stock yet            -> the new average IS the new unit cost.
      * Nothing actually bought -> the average stays unchanged (never divides by zero).
      * Negative numbers        -> ValueError, because they mean a bug somewhere else.
    """
    return average_costs([(0, current_stock, current_avg_cost, new_qty, new_unit_cost)])[0]

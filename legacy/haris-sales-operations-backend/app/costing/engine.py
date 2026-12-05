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

    if new_qty == 0:
        return float(current_avg_cost)
    if current_stock == 0:
        return float(new_unit_cost)

    total_value = current_stock * current_avg_cost + new_qty * new_unit_cost
    return total_value / (current_stock + new_qty)

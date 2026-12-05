"""Pure unit tests for the costing engine (no database needed)."""

import pytest

from app.costing.engine import recalculate_average_cost


def test_first_purchase_sets_cost_to_unit_cost():
    assert recalculate_average_cost(0, 0, 100, 50) == 50.0


def test_second_purchase_gives_weighted_average():
    # By hand: (100 * 50 + 50 * 60) / 150 = 8000 / 150 = 53.333...
    result = recalculate_average_cost(100, 50, 50, 60)
    assert result == pytest.approx(53.33, abs=0.01)


def test_ten_at_100_plus_ten_at_120_is_110():
    assert recalculate_average_cost(10, 100, 10, 120) == pytest.approx(110.0)


def test_zero_quantity_purchase_leaves_average_unchanged():
    assert recalculate_average_cost(100, 50, 0, 60) == 50.0


def test_zero_stock_ignores_the_old_average():
    # An old leftover average must not affect a product that has no stock.
    assert recalculate_average_cost(0, 999, 5, 20) == 20.0


def test_zero_stock_and_zero_quantity_does_not_crash():
    assert recalculate_average_cost(0, 0, 0, 0) == 0.0


def test_buying_at_the_same_cost_keeps_the_average():
    assert recalculate_average_cost(30, 40, 70, 40) == pytest.approx(40.0)


@pytest.mark.parametrize(
    "args",
    [(-1, 10, 5, 10), (10, 10, -5, 10), (10, -10, 5, 10), (10, 10, 5, -10)],
)
def test_negative_inputs_are_rejected(args):
    with pytest.raises(ValueError):
        recalculate_average_cost(*args)

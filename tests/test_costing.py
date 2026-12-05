import pytest
from app.services.costing_service import recalculate_average_cost


def test_weighted_average_cost():
    assert recalculate_average_cost(10, 100, 10, 120) == 110


def test_first_purchase_sets_cost():
    assert recalculate_average_cost(0, 0, 5, 125) == 125


def test_zero_quantity_preserves_cost():
    assert recalculate_average_cost(10, 100, 0, 120) == 100


def test_negative_stock_or_cost_is_rejected():
    with pytest.raises(ValueError):
        recalculate_average_cost(-1, 100, 1, 120)

from app.services.import_parser import parse_import_file, ImportParseError


def test_csv_import_accepts_documented_aliases_and_defaults():
    data = parse_import_file(
        "stock.csv",
        b"product,department,cost,price,qty\\nTea,Pantry,12,18,4\\n",
    )
    assert data.categories == ["Pantry"]
    row = data.products[0]
    assert (row.name, row.category, row.cost_price, row.sell_price) == ("Tea", "Pantry", 12.0, 18.0)
    assert row.stock_quantity == 4
    assert row.min_threshold == 0
    assert row.is_active is True


def test_csv_import_rejects_missing_sell_price():
    try:
        parse_import_file("bad.csv", b"name,category\\nTea,Pantry\\n")
    except ImportParseError as exc:
        assert "sell_price" in str(exc)
    else:
        raise AssertionError("Expected invalid import to be rejected")

"""Contract tests for ssengine: every module is fed files and its output files are checked."""
import time

from app.services import engine


def _import(kind, text):
    return engine.run("import", kind, input_name="in.csv", input_bytes=text.encode("utf-8"))


def test_product_import_handles_quotes_bom_crlf_and_line_breaks():
    text = ('﻿Product Name,Department,Cost,Price,Qty,active\r\n'
            'Tea,Pantry,12,18,4,\r\n'
            '"Milk, full ""cream""",Dairy,1.5,"2,000.25",3.0,no\r\n'
            '"Two\nlines",Snacks,0.12345,2,1,yes\n')
    result = _import("products", text)
    assert result.code == engine.EXIT_OK, result.errors
    assert engine.tsv_rows(result.output) == [
        ["Tea", "Pantry", "12.0000", "18.0000", "4", "0", "1"],
        ['Milk, full "cream"', "Dairy", "1.5000", "2000.2500", "3", "0", "0"],
        ["Two lines", "Snacks", "0.1235", "2.0000", "1", "0", "1"],
    ]


def test_product_import_reports_every_bad_row_with_its_line_number():
    result = _import("products", "name,price,cost,stock\n,5,1,1\nOk,5,1,1\nBad,-1,x,2.5\n")
    assert result.code == engine.EXIT_VALIDATION_FAILED
    assert result.errors == [
        "Row 2: product name cannot be empty.",
        "Row 4: 'sell_price' must be between 0 and 100,000,000.",
        "Row 4: 'cost_price' must be a number (got 'x').",
        "Row 4: 'stock_quantity' must be a whole number (got '2.5').",
    ]


def test_product_import_requires_name_and_price_columns():
    result = _import("products", "title,category\nTea,Pantry\n")
    assert result.errors == ["Missing required column(s): sell_price."]


def test_unclosed_quote_is_reported():
    result = _import("products", 'name,price\n"Tea,5\n')
    assert result.code == engine.EXIT_VALIDATION_FAILED
    assert "never closed" in result.errors[0]


def test_sales_import_validates_and_normalises_rows():
    text = ("receipt_key,sold_at,product_name,quantity,payment_method,unit_price\n"
            "R1,2026-10-01T10:00:00+05:00,Tea,2,,\n"
            "R1,2026-10-01T10:00:00+05:00,Milk,1,CARD,99.5\n")
    result = _import("sales", text)
    assert result.code == engine.EXIT_OK
    assert engine.tsv_rows(result.output) == [
        ["2", "R1", "2026-10-01T10:00:00+05:00", "Tea", "2", "", "", "", "cash"],
        ["3", "R1", "2026-10-01T10:00:00+05:00", "Milk", "1", "99.5000", "", "", "card"],
    ]


def test_import_has_no_fixed_row_limit_below_the_documented_maximum():
    rows = "".join(f"Product {i},{i % 50 + 1}.25\n" for i in range(10000))
    started = time.perf_counter()
    result = _import("products", "name,price\n" + rows)
    assert result.code == engine.EXIT_OK
    assert len(engine.tsv_rows(result.output)) == 10000
    assert time.perf_counter() - started < 10
    too_many = _import("products", "name,price\n" + rows + "One more,1\n")
    assert too_many.errors == ["The import is limited to 10,000 products."]


def _costing(lines):
    result = engine.run("costing", input_name="moves.tsv", input_bytes=("\n".join(lines) + "\n").encode(),
                        with_errors=False)
    assert result.code == engine.EXIT_OK, result.errors
    return {row[0]: row for row in engine.tsv_rows(result.output)}


DAY = 86400


def test_costing_replays_fifo_layers_and_weighted_average():
    rows = _costing([
        f"asof\t{100 * DAY}",
        "product\t1\t10\t100\t0",           # 10 on hand today, average cost 100
        f"move\t{10 * DAY}\tR\t10\t120",    # received 10 at 120
        f"move\t{20 * DAY}\tS\t5\t0",       # sold 5
        f"move\t{30 * DAY}\tT\t1\t0",       # 1 returned by a customer
    ])
    # Opening stock = 10 - 10 + 5 - 1 = 4. Undoing the receipt from today's average of 100:
    # (14 x 100 - 10 x 120) / 4 = 50, so the opening layer is 4 at 50.
    # FIFO: the sale takes 4 x 50 + 1 x 120 = 320. The return goes back at the average (100).
    # Left: 9 x 120 + 1 x 100 = 1180, and the replayed average ends at today's 100.
    pid, opening, avg, fifo_value, fifo_unit, fifo_cogs, avg_age, oldest, b30, b60, b90, b90p, flag = rows["1"]
    assert (opening, avg, fifo_value, fifo_unit, fifo_cogs) == ("4", "100.0000", "1180.00", "118.0000", "320.00")
    assert (avg_age, oldest) == ("88.0", "90")  # 9 units aged 90 days, 1 aged 70 days
    assert (b30, b60, b90, b90p) == ("0", "0", "10", "0")
    assert flag == "ok"


def test_costing_falls_back_when_costs_were_edited_by_hand():
    rows = _costing([
        f"asof\t{10 * DAY}",
        "product\t3\t10\t1\t0",           # average edited down to 1 after buying at 120
        f"move\t{DAY}\tR\t5\t120",
    ])
    # Undoing the receipt would need a negative opening cost, so the opening 5 units are
    # costed at today's 1; the replayed average (5 x 1 + 5 x 120) / 10 then differs from it.
    assert rows["3"][2] == "60.5000" and rows["3"][-1] == "estimated_opening"


def test_costing_flags_history_that_does_not_add_up():
    rows = _costing([
        f"asof\t{5 * DAY}",
        "product\t7\t0\t10\t0",
        f"move\t{DAY}\tR\t2\t10",
        f"move\t{2 * DAY}\tS\t1\t0",
    ])
    assert rows["7"][1] == "0" and rows["7"][-1] == "negative_opening"


def test_costing_handles_many_products_and_movements():
    lines = [f"asof\t{400 * DAY}"]
    for pid in range(1, 2001):
        lines.append(f"product\t{pid}\t50\t10\t0")
        for day in range(1, 41):
            lines.append(f"move\t{day * DAY}\tR\t5\t{10 + day % 3}")
            lines.append(f"move\t{day * DAY + 1}\tS\t5\t0")
    started = time.perf_counter()
    rows = _costing(lines)
    assert len(rows) == 2000
    assert time.perf_counter() - started < 20


def test_rejects_malformed_costing_input():
    result = engine.run("costing", input_name="m.tsv", input_bytes=b"product\t1\tnot-a-number\t1\t0\n",
                        with_errors=False)
    assert result.code == engine.EXIT_VALIDATION_FAILED

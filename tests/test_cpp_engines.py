"""Regression tests for the C++ engines and the services that call them."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CPP = ROOT / "app" / "cpp"

needs_compiler = pytest.mark.skipif(not shutil.which("g++"), reason="g++ is not installed")


def _build(tmp_path, name):
    binary = tmp_path / name
    subprocess.run(["g++", "-std=c++17", "-O2", str(CPP / f"{name}.cpp"), "-o", str(binary)], check=True)
    return binary


def _run(binary, args, stdin="", stack_kb=None):
    command = [str(binary), *args]
    if stack_kb:
        # Mimic a small default stack (Windows gives the main thread about 1 MB).
        command = ["bash", "-c", f'ulimit -s {stack_kb} && exec "$@"', "_", *command]
    return subprocess.run(command, input=stdin, text=True, capture_output=True)


@needs_compiler
def test_inventory_filter_reads_six_field_rows(tmp_path):
    binary = _build(tmp_path, "inventory_filter")
    rows = "1\t4\t5\t2\t1\tTea\n2\t4\t1\t3\t1\tMilk\n3\t7\t0\t3\t0\tOld stock\n"
    assert _run(binary, ["-1", "", "0", "0"], rows).stdout.split() == ["1", "2"]
    assert _run(binary, ["-1", "", "1", "0"], rows).stdout.split() == ["2"]
    assert _run(binary, ["-1", "mIl", "0", "0"], rows).stdout.split() == ["2"]
    assert _run(binary, ["7", "", "0", "1"], rows).stdout.split() == ["3"]


@needs_compiler
def test_costing_keeps_full_precision(tmp_path):
    binary = _build(tmp_path, "costing")
    out = _run(binary, ["7", "123.456789", "3", "99999.99"]).stdout
    assert float(out) == pytest.approx((7 * 123.456789 + 3 * 99999.99) / 10, abs=1e-9)
    assert float(_run(binary, ["1000", "1234567.5", "1", "10"]).stdout) == pytest.approx(
        (1000 * 1234567.5 + 10) / 1001, abs=1e-6)


@needs_compiler
def test_summary_keeps_full_precision(tmp_path):
    binary = _build(tmp_path, "summary")
    out = _run(binary, ["summary"], "Rent\t1234567.89\nFood\t0.5\n").stdout.splitlines()
    total, average, highest, count = out[0].split("\t")
    assert float(total) == pytest.approx(1234568.39, abs=1e-6)
    assert float(highest) == pytest.approx(1234567.89, abs=1e-6)
    assert int(count) == 2
    assert out[1].split("\t")[0] == "Rent"
    assert float(out[1].split("\t")[1]) == pytest.approx(1234567.89, abs=1e-6)


@needs_compiler
@pytest.mark.parametrize("name,args,stdin", [
    ("summary", ["summary"], "a\t1\n"),
    ("inventory_filter", ["-1", "", "0", "0"], "1\t0\t1\t1\t1\tx\n"),
])
def test_engines_survive_a_small_stack(tmp_path, name, args, stdin):
    if not shutil.which("bash"):
        pytest.skip("bash is needed to limit the stack size")
    result = _run(_build(tmp_path, name), args, stdin, stack_kb=1024)
    assert result.returncode == 0, result.stderr


@needs_compiler
def test_list_products_returns_catalog_rows():
    from app import create_app
    from app.extensions import db
    from app.models import Category, Product
    from app.services.inventory_service import list_products
    from tests.test_app import TestConfig

    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        pantry = Category(name="Pantry")
        db.session.add(pantry)
        db.session.flush()
        db.session.add_all([
            Product(name="Tea", category_id=pantry.id, sell_price=10, stock_quantity=5, min_threshold=2),
            Product(name="Milk", category_id=pantry.id, sell_price=5, stock_quantity=1, min_threshold=3),
            Product(name="Archived", category_id=pantry.id, sell_price=5, stock_quantity=0, is_active=False),
        ])
        db.session.commit()
        assert [p.name for p in list_products(db.session)] == ["Milk", "Tea"]
        assert [p.name for p in list_products(db.session, low_stock_only=True)] == ["Milk"]
        assert [p.name for p in list_products(db.session, search="te")] == ["Tea"]
        assert len(list_products(db.session, include_inactive=True)) == 3

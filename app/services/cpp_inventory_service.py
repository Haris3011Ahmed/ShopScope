"""Run bounded catalog filtering in the course-level C++ engine."""
import os, shutil, subprocess
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "cpp" / "inventory_filter.cpp"

def filter_products(rows, category_id=None, search=None, low_stock_only=False, include_inactive=False):
    binary=SOURCE.with_name("inventory_filter.exe" if os.name=="nt" else "inventory_filter")
    if not binary.exists():
        compiler=shutil.which("g++") or shutil.which("clang++")
        if not compiler: raise RuntimeError("C++ compiler not found; build ShopScope engines first.")
        built=subprocess.run([compiler,"-std=c++17","-O2",str(SOURCE),"-o",str(binary)],capture_output=True,text=True,timeout=60)
        if built.returncode: raise RuntimeError(built.stderr.strip() or "Could not compile C++ inventory filter")
    payload="".join(f"{p.id}\t{p.category_id or 0}\t{p.stock_quantity}\t{p.min_threshold}\t{int(p.is_active)}\t{p.name.replace(chr(9),' ')}\n" for p in rows)
    args=[str(binary),str(category_id if category_id is not None else -1),search or "",str(int(low_stock_only)),str(int(include_inactive))]
    result=subprocess.run(args,input=payload,capture_output=True,text=True,timeout=30)
    if result.returncode: raise RuntimeError(result.stderr.strip() or "C++ inventory filter failed")
    ids={int(value) for value in result.stdout.splitlines() if value.strip()}
    return [p for p in rows if p.id in ids]

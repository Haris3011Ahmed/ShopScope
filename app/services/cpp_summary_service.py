"""Adapter for C++ fixed-array summary calculations."""
import os
import shutil
import subprocess
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "cpp" / "summary.cpp"


def summarize(rows):
    binary = SOURCE.with_name("summary.exe" if os.name == "nt" else "summary")
    if not binary.exists():
        compiler = shutil.which("g++") or shutil.which("clang++")
        if not compiler:
            raise RuntimeError("C++ compiler not found; build ShopScope C++ engines first.")
        built = subprocess.run([compiler, "-std=c++17", "-O2", str(SOURCE), "-o", str(binary)], capture_output=True, text=True, timeout=60)
        if built.returncode:
            raise RuntimeError(built.stderr.strip() or "Could not compile C++ summary engine")
    payload = "".join(f"{str(label).replace(chr(9), ' ').replace(chr(10), ' ')}\t{float(value)}\n" for label, value in rows)
    result = subprocess.run([str(binary), "summary"], input=payload, capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "C++ summary engine failed")
    lines = result.stdout.splitlines()
    total, average, highest, count = lines[0].split("\t")
    grouped = [(row.rsplit("\t", 1)[0], float(row.rsplit("\t", 1)[1])) for row in lines[1:]]
    return {"total": float(total), "average": float(average), "highest": float(highest), "count": int(count), "groups": grouped}

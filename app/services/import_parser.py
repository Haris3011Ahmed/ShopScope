"""Parse CSV and XLSX files into normalized category and product records."""

from __future__ import annotations

import csv
import io
import zipfile
import os
import shutil
import subprocess
from dataclasses import dataclass
from xml.etree import ElementTree as ET

_XLSX_NS = {"main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


class ImportParseError(ValueError):
    """Raised when an uploaded file cannot be parsed or fails row validation."""


@dataclass
class ParsedProductRow:
    name: str
    category: str
    cost_price: float
    sell_price: float
    stock_quantity: int
    min_threshold: int
    is_active: bool = True


@dataclass
class ParsedImportData:
    categories: list[str]
    products: list[ParsedProductRow]


def _norm_header(raw: str) -> str:
    return "_".join(raw.strip().lower().replace("-", " ").split())


_COL_ALIASES: dict[str, tuple[str, ...]] = {
    "name": ("name", "product", "product_name", "item", "item_name", "title"),
    "category": ("category", "category_name", "cat", "department"),
    "cost_price": ("cost_price", "cost", "unit_cost", "purchase_price", "buying_price"),
    "sell_price": ("sell_price", "price", "unit_price", "selling_price", "retail_price"),
    "stock_quantity": ("stock_quantity", "stock", "quantity", "qty", "on_hand"),
    "min_threshold": ("min_threshold", "threshold", "min_stock", "reorder_level", "min_qty"),
    "is_active": ("is_active", "active", "enabled"),
}


def _map_headers(headers: list[str]) -> dict[str, int]:
    normalized = [_norm_header(h) for h in headers]
    mapping: dict[str, int] = {}
    for canonical, aliases in _COL_ALIASES.items():
        for idx, col in enumerate(normalized):
            if col in aliases and canonical not in mapping:
                mapping[canonical] = idx
                break
    return mapping


def _parse_float(raw: str, field: str, row_num: int, default: float | None = None) -> float:
    text = raw.strip()
    if not text:
        if default is not None:
            return default
        raise ImportParseError(f"Row {row_num}: '{field}' is required.")
    try:
        val = float(text.replace(",", ""))
    except ValueError:
        raise ImportParseError(
            f"Row {row_num}: '{field}' must be a number (got {raw!r})."
        ) from None
    if val < 0 or val > 100_000_000:
        raise ImportParseError(f"Row {row_num}: '{field}' must be between 0 and 100,000,000.")
    return val


def _parse_int(raw: str, field: str, row_num: int, default: int = 0) -> int:
    text = raw.strip()
    if not text:
        return default
    try:
        fval = float(text.replace(",", ""))
        if not fval.is_integer():
            raise ImportParseError(
                f"Row {row_num}: '{field}' must be a whole number (got {raw!r})."
            )
        val = int(fval)
    except ValueError:
        raise ImportParseError(
            f"Row {row_num}: '{field}' must be a whole number (got {raw!r})."
        ) from None
    if val < 0 or val > 1_000_000:
        raise ImportParseError(f"Row {row_num}: '{field}' must be between 0 and 1,000,000.")
    return val


def _parse_bool(raw: str) -> bool:
    text = raw.strip().lower()
    if not text:
        return True
    if text in ("true", "1", "yes", "y", "active"):
        return True
    if text in ("false", "0", "no", "n", "inactive"):
        return False
    return True


def _col_ref_to_index(ref: str) -> int:
    letters = "".join(ch for ch in ref if ch.isalpha()).upper()
    idx = 0
    for ch in letters:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(0, idx - 1)


def _read_xlsx_sheets(content: bytes) -> dict[str, list[list[str]]]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(content))
    except zipfile.BadZipFile:
        raise ImportParseError("Invalid .xlsx file: unable to open spreadsheet archive.") from None

    with zf:
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.findall("main:si", _XLSX_NS):
                parts = [t.text or "" for t in si.iter(f"{{{_XLSX_NS['main']}}}t")]
                shared_strings.append("".join(parts))

        sheet_names: list[tuple[str, str]] = []
        if "xl/workbook.xml" in zf.namelist() and "xl/_rels/workbook.xml.rels" in zf.namelist():
            wb_root = ET.fromstring(zf.read("xl/workbook.xml"))
            rels_root = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            rel_map = {
                rel.attrib["Id"]: rel.attrib["Target"].lstrip("/")
                for rel in rels_root
                if "Id" in rel.attrib and "Target" in rel.attrib
            }
            for sheet in wb_root.findall(".//main:sheet", _XLSX_NS):
                name = sheet.attrib.get("name", "Sheet")
                rid = sheet.attrib.get(
                    "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id", ""
                )
                target = rel_map.get(rid, "")
                if target and not target.startswith("xl/"):
                    target = f"xl/{target}"
                if target in zf.namelist():
                    sheet_names.append((name, target))

        if not sheet_names:
            for name in sorted(zf.namelist()):
                if name.startswith("xl/worksheets/sheet") and name.endswith(".xml"):
                    sheet_names.append((name, name))

        if not sheet_names:
            raise ImportParseError("The .xlsx workbook contains no worksheets.")

        sheets: dict[str, list[list[str]]] = {}
        for name, path in sheet_names:
            root = ET.fromstring(zf.read(path))
            rows: list[list[str]] = []
            for row_el in root.findall(".//main:sheetData/main:row", _XLSX_NS):
                row_vals: dict[int, str] = {}
                max_col = -1
                for cell in row_el.findall("main:c", _XLSX_NS):
                    ref = cell.attrib.get("r", "")
                    col_idx = _col_ref_to_index(ref) if ref else (max_col + 1)
                    max_col = max(max_col, col_idx)
                    ctype = cell.attrib.get("t", "")
                    if ctype == "inlineStr":
                        parts = [t.text or "" for t in cell.iter(f"{{{_XLSX_NS['main']}}}t")]
                        val = "".join(parts)
                    else:
                        v_el = cell.find("main:v", _XLSX_NS)
                        raw_v = v_el.text if v_el is not None and v_el.text is not None else ""
                        if ctype == "s" and raw_v:
                            s_idx = int(raw_v)
                            val = shared_strings[s_idx] if 0 <= s_idx < len(shared_strings) else ""
                        else:
                            val = raw_v
                    row_vals[col_idx] = val
                if max_col >= 0:
                    row = [row_vals.get(i, "") for i in range(max_col + 1)]
                    if any(cell.strip() for cell in row):
                        rows.append(row)
            sheets[name] = rows
        return sheets


def _read_csv_rows(content: bytes) -> list[list[str]]:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")
    quoted = False
    multiline = False
    for index, char in enumerate(text):
        if char == '"':
            if quoted and index + 1 < len(text) and text[index + 1] == '"':
                continue
            quoted = not quoted
        elif char == "\n" and quoted:
            multiline = True
            break
    if multiline or "\t" in text:
        # These valid CSV forms need a richer field-boundary protocol than TSV.
        reader = csv.reader(io.StringIO(text))
        return [row for row in reader if any(cell.strip() for cell in row)]
    source = __import__("pathlib").Path(__file__).resolve().parents[1] / "cpp" / "csv_rows.cpp"
    binary = source.with_name("csv_rows.exe" if os.name == "nt" else "csv_rows")
    if not binary.exists():
        compiler = shutil.which("g++") or shutil.which("clang++")
        if not compiler:
            raise ImportParseError("C++ compiler not found; build ShopScope C++ engines first.")
        built = subprocess.run([compiler, "-std=c++17", "-O2", str(source), "-o", str(binary)], capture_output=True, text=True, timeout=60)
        if built.returncode:
            raise ImportParseError(built.stderr.strip() or "Could not compile CSV parser")
    parsed = subprocess.run([str(binary)], input=text, capture_output=True, text=True, timeout=30)
    if parsed.returncode:
        raise ImportParseError("C++ CSV parser failed")
    return [line.split("\t") for line in parsed.stdout.splitlines() if any(cell.strip() for cell in line.split("\t"))]


def _rows_to_import_data(
    product_rows: list[list[str]], extra_categories: list[str] | None = None
) -> ParsedImportData:
    if len(product_rows) < 2:
        raise ImportParseError("File must include a header row and at least one product row.")

    headers = product_rows[0]
    col_map = _map_headers(headers)
    if "name" not in col_map:
        raise ImportParseError("Missing required 'name' (or 'product_name') column in header.")
    if "sell_price" not in col_map:
        raise ImportParseError("Missing required 'sell_price' (or 'price') column in header.")

    categories_seen: dict[str, str] = {}
    for cat in extra_categories or []:
        cleaned = cat.strip()
        if cleaned and cleaned.lower() not in categories_seen:
            categories_seen[cleaned.lower()] = cleaned

    products: list[ParsedProductRow] = []
    for offset, row in enumerate(product_rows[1:], start=2):
        def cell(key: str, current_row: list[str] = row) -> str:
            idx = col_map.get(key)
            return current_row[idx] if idx is not None and idx < len(current_row) else ""

        name = cell("name").strip()
        if not name:
            raise ImportParseError(f"Row {offset}: product name cannot be empty.")
        if len(name) > 200:
            raise ImportParseError(f"Row {offset}: product name exceeds 200 characters.")

        raw_cat = cell("category").strip() or "Uncategorized"
        if len(raw_cat) > 100:
            raise ImportParseError(f"Row {offset}: category name exceeds 100 characters.")
        cat_key = raw_cat.lower()
        if cat_key not in categories_seen:
            categories_seen[cat_key] = raw_cat
        canonical_cat = categories_seen[cat_key]

        sell_price = _parse_float(cell("sell_price"), "sell_price", offset)
        cost_price = _parse_float(cell("cost_price"), "cost_price", offset, default=0.0)
        stock_quantity = _parse_int(cell("stock_quantity"), "stock_quantity", offset, default=0)
        min_threshold = _parse_int(cell("min_threshold"), "min_threshold", offset, default=0)
        is_active = _parse_bool(cell("is_active")) if "is_active" in col_map else True

        products.append(
            ParsedProductRow(
                name=name,
                category=canonical_cat,
                cost_price=cost_price,
                sell_price=sell_price,
                stock_quantity=stock_quantity,
                min_threshold=min_threshold,
                is_active=is_active,
            )
        )

    return ParsedImportData(categories=list(categories_seen.values()), products=products)


def parse_import_file(filename: str, content: bytes) -> ParsedImportData:
    """Parse a .csv or .xlsx upload into validated categories and products."""
    lower = filename.lower()
    if lower.endswith(".csv"):
        rows = _read_csv_rows(content)
        return _rows_to_import_data(rows)

    if lower.endswith(".xlsx"):
        sheets = _read_xlsx_sheets(content)
        # Prefer a sheet named "products" if present, otherwise use the first sheet.
        product_sheet_rows: list[list[str]] | None = None
        extra_cats: list[str] = []
        for sname, srows in sheets.items():
            norm_s = sname.strip().lower()
            if norm_s in ("categories", "category") and srows:
                header_idx = 0
                if srows[0] and _norm_header(srows[0][0]) in ("name", "category", "category_name"):
                    header_idx = 1
                for r in srows[header_idx:]:
                    if r and r[0].strip():
                        extra_cats.append(r[0].strip())
            elif (
                norm_s in ("products", "product", "catalog", "inventory")
                and product_sheet_rows is None
            ):
                product_sheet_rows = srows

        if product_sheet_rows is None:
            product_sheet_rows = next(iter(sheets.values()))
        return _rows_to_import_data(product_sheet_rows, extra_categories=extra_cats)

    raise ImportParseError("Unsupported file format. Please upload a .csv or .xlsx file.")

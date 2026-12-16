"""Parse CSV and XLSX files into normalized category and product records."""

from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import dataclass
from xml.etree import ElementTree as ET

from app.services import engine

MAX_XLSX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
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
        # A small .xlsx can expand to gigabytes (a "zip bomb"); refuse before reading anything.
        if sum(info.file_size for info in zf.infolist()) > MAX_XLSX_UNCOMPRESSED_BYTES:
            raise ImportParseError("The .xlsx file is too large once uncompressed.")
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


def _validate_with_engine(csv_bytes: bytes, extra_categories: list[str] | None = None) -> ParsedImportData:
    """Validate product rows in the C++ engine and turn its clean output into records."""
    try:
        result = engine.run("import", "products", input_name="products.csv", input_bytes=csv_bytes)
    except engine.EngineUnavailableError as exc:
        raise ImportParseError(str(exc)) from None
    if result.errors:
        shown = result.errors[:5]
        more = len(result.errors) - len(shown)
        raise ImportParseError(" ".join(shown) + (f" (and {more} more problems)" if more > 0 else ""))

    categories_seen: dict[str, str] = {}
    for cat in extra_categories or []:
        cleaned = cat.strip()
        if cleaned and cleaned.lower() not in categories_seen:
            categories_seen[cleaned.lower()] = cleaned
    products: list[ParsedProductRow] = []
    for name, category, cost, sell, stock, threshold, active in engine.tsv_rows(result.output):
        canonical = categories_seen.setdefault(category.lower(), category)
        products.append(ParsedProductRow(
            name=name, category=canonical, cost_price=float(cost), sell_price=float(sell),
            stock_quantity=int(stock), min_threshold=int(threshold), is_active=active == "1",
        ))
    return ParsedImportData(categories=list(categories_seen.values()), products=products)


def _rows_to_csv_bytes(rows: list[list[str]]) -> bytes:
    buffer = io.StringIO()
    csv.writer(buffer, lineterminator="\n").writerows(rows)
    return buffer.getvalue().encode("utf-8")


def parse_import_file(filename: str, content: bytes) -> ParsedImportData:
    """Parse a .csv or .xlsx upload into validated categories and products."""
    lower = filename.lower()
    if lower.endswith(".csv"):
        return _validate_with_engine(content)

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
        return _validate_with_engine(_rows_to_csv_bytes(product_sheet_rows), extra_categories=extra_cats)

    raise ImportParseError("Unsupported file format. Please upload a .csv or .xlsx file.")

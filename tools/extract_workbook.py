#!/usr/bin/env python3
"""Extract the NHIG governance workbook into diffable JSON and CSV.

The workbook is the authoring surface for the control profile, risk register,
conformance tests, standards mapping, and retail cases. As a binary .xlsx it is
opaque to review and to tooling, so this script flattens each sheet into a
machine-readable table under workbook/data/.

Standard library only, so it runs anywhere a repo checkout does:

    python3 tools/extract_workbook.py [--check]

--check re-extracts into memory and fails if the committed files are stale.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

NS = {
    "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "rel": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "pkg": "http://schemas.openxmlformats.org/package/2006/relationships",
}

REPO_ROOT = Path(__file__).resolve().parent.parent
WORKBOOK = REPO_ROOT / "workbook" / "NHIG_Governance_Package_v0.1.xlsx"
OUT_DIR = REPO_ROOT / "workbook" / "data"

# Sheets whose rows are keyed records. Every other sheet is emitted as a plain
# grid, because its shape is prose or a scoring key rather than a table.
KEYED_SHEETS = {
    "Control Profile": "controls",
    "Risk Register": "risks",
    "Conformance Tests": "conformance_tests",
    "Standards Mapping": "standards_mapping",
    "Retail Cases": "retail_cases",
}


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def column_index(cell_ref: str) -> int:
    """Convert an A1-style reference to a zero-based column index."""
    letters = re.match(r"([A-Z]+)", cell_ref).group(1)
    index = 0
    for char in letters:
        index = index * 26 + (ord(char) - ord("A") + 1)
    return index - 1


def read_shared_strings(archive: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
    strings = []
    for item in root.findall("main:si", NS):
        # Runs (<r>) split a single string across formatting spans; join them.
        strings.append("".join(node.text or "" for node in item.iter(f"{{{NS['main']}}}t")))
    return strings


def sheet_order(archive: zipfile.ZipFile) -> list[tuple[str, str]]:
    """Return [(sheet name, archive path)] in workbook tab order."""
    workbook = ElementTree.fromstring(archive.read("xl/workbook.xml"))
    rels = ElementTree.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    target_by_id = {
        node.attrib["Id"]: node.attrib["Target"]
        for node in rels.findall("pkg:Relationship", NS)
    }

    sheets = []
    for node in workbook.find("main:sheets", NS):
        rel_id = node.attrib[f"{{{NS['rel']}}}id"]
        target = target_by_id[rel_id].lstrip("/")
        if not target.startswith("xl/"):
            target = f"xl/{target}"
        sheets.append((node.attrib["name"], target))
    return sheets


def read_sheet(archive: zipfile.ZipFile, path: str, shared: list[str]) -> list[list[str]]:
    root = ElementTree.fromstring(archive.read(path))
    grid: list[list[str]] = []

    for row in root.iter(f"{{{NS['main']}}}row"):
        cells: list[str] = []
        for cell in row.findall("main:c", NS):
            index = column_index(cell.attrib["r"])
            while len(cells) < index:
                cells.append("")
            cells.append(read_cell(cell, shared))
        grid.append(cells)

    # Trim trailing blank rows and columns so the output is stable.
    while grid and not any(value.strip() for value in grid[-1]):
        grid.pop()
    width = max((len(row) for row in grid), default=0)
    while width and all(len(row) < width or not row[width - 1].strip() for row in grid):
        width -= 1
    return [row[:width] + [""] * (width - len(row[:width])) for row in grid]


def read_cell(cell: ElementTree.Element, shared: list[str]) -> str:
    cell_type = cell.attrib.get("t", "n")

    if cell_type == "inlineStr":
        node = cell.find("main:is", NS)
        return "" if node is None else "".join(t.text or "" for t in node.iter(f"{{{NS['main']}}}t"))

    value = cell.find("main:v", NS)
    if value is None or value.text is None:
        # A formula cell with no cached result: surface the formula so the gap
        # is visible in review rather than silently becoming an empty string.
        formula = cell.find("main:f", NS)
        return f"={formula.text}" if formula is not None and formula.text else ""

    if cell_type == "s":
        return shared[int(value.text)]
    if cell_type == "b":
        return "TRUE" if value.text == "1" else "FALSE"
    if cell_type in ("str", "e"):
        return value.text
    return format_number(value.text)


def format_number(raw: str) -> str:
    try:
        number = float(raw)
    except ValueError:
        return raw
    return str(int(number)) if number.is_integer() else str(number)


def find_header_row(grid: list[list[str]]) -> int:
    """Locate the header row.

    Every keyed sheet opens with a title and a scope note before the real
    header. Those banner rows are merged across the full width, and the writer
    repeats the merged text into every underlying cell, so "has content" alone
    does not identify the header. A header row has at least three populated
    cells and no repeats among them.
    """
    for index, row in enumerate(grid):
        populated = [value.strip() for value in row if value.strip()]
        if len(populated) >= 3 and len(set(populated)) == len(populated):
            return index
    return 0


def unique_headers(row: list[str]) -> list[str]:
    headers: list[str] = []
    for index, value in enumerate(row):
        name = slugify(value) or f"column_{index}"
        if name in headers:
            name = f"{name}_{index}"
        headers.append(name)
    return headers


def to_records(grid: list[list[str]]) -> list[dict[str, str]]:
    header_index = find_header_row(grid)
    headers = unique_headers(grid[header_index])

    records = []
    for row in grid[header_index + 1 :]:
        if not any(value.strip() for value in row):
            continue
        records.append({headers[i]: row[i].strip() for i in range(len(headers))})
    return records


def extract(workbook_path: Path) -> dict[str, object]:
    with zipfile.ZipFile(workbook_path) as archive:
        shared = read_shared_strings(archive)
        sheets = {}
        for name, path in sheet_order(archive):
            grid = read_sheet(archive, path, shared)
            sheets[name] = {
                "grid": grid,
                "records": to_records(grid) if name in KEYED_SHEETS else None,
            }
    return sheets


def render(sheets: dict[str, object]) -> dict[str, str]:
    """Build the full set of output files as path -> text, without writing."""
    files: dict[str, str] = {}
    index = {"source_workbook": WORKBOOK.name, "sheets": []}

    for name, sheet in sheets.items():
        slug = KEYED_SHEETS.get(name, slugify(name))
        grid, records = sheet["grid"], sheet["records"]

        entry = {"sheet": name, "slug": slug, "rows": len(grid)}

        if records is not None:
            files[f"{slug}.json"] = json.dumps(records, indent=2, ensure_ascii=False) + "\n"
            buffer = io.StringIO()
            writer = csv.DictWriter(buffer, fieldnames=list(records[0].keys()), lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
            files[f"{slug}.csv"] = buffer.getvalue()
            entry["records"] = len(records)
            entry["files"] = [f"{slug}.json", f"{slug}.csv"]
        else:
            files[f"{slug}.json"] = json.dumps(grid, indent=2, ensure_ascii=False) + "\n"
            entry["files"] = [f"{slug}.json"]

        index["sheets"].append(entry)

    files["index.json"] = json.dumps(index, indent=2, ensure_ascii=False) + "\n"
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify the committed extraction matches the workbook instead of rewriting it",
    )
    args = parser.parse_args()

    if not WORKBOOK.exists():
        print(f"workbook not found: {WORKBOOK}", file=sys.stderr)
        return 1

    files = render(extract(WORKBOOK))

    if args.check:
        stale = []
        for name, content in sorted(files.items()):
            path = OUT_DIR / name
            if not path.exists() or path.read_text(encoding="utf-8") != content:
                stale.append(name)
        if stale:
            print("workbook extraction is stale for: " + ", ".join(stale), file=sys.stderr)
            print("run: python3 tools/extract_workbook.py", file=sys.stderr)
            return 1
        print(f"workbook extraction current ({len(files)} files)")
        return 0

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, content in sorted(files.items()):
        (OUT_DIR / name).write_text(content, encoding="utf-8")
    print(f"wrote {len(files)} files to {OUT_DIR.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

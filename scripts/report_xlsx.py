"""Fill the two blank Excel forms with typed values and native GitHub hyperlinks."""
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from weekly_report import URL

TEMPLATES = Path(__file__).with_name("report_templates")
X = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PACKAGE = "http://schemas.openxmlformats.org/package/2006/relationships"
ET.register_namespace("x", X[1:-1])
ET.register_namespace("r", REL)


@dataclass(frozen=True)
class Cell:
    value: str | int
    url: str = ""
    style_from: str = ""


def fill(sheet, first, rows, captions, footer):
    data = sheet.find(X + "sheetData")
    styles = {c.get("r"): c.get("s") for c in data.iter(X + "c")}
    patterns = {int(row.get("r")): row for row in data if int(row.get("r")) >= first}
    for row in patterns.values():
        data.remove(row)

    links = ET.Element(X + "hyperlinks")
    rels = ET.Element("Relationships", xmlns=PACKAGE)

    def write(cell, item):
        item = item if isinstance(item, Cell) else Cell(item)
        if item.style_from:
            cell.set("s", styles[item.style_from])
        if item.url:
            if not re.fullmatch(re.escape(URL) + r"/(?:(?:pull|issues)/\d+|commit/[a-f0-9]{40})", item.url):
                raise ValueError("Invalid source URL")
            key = f"rId{len(rels) + 1}"
            ET.SubElement(links, X + "hyperlink", {"ref": cell.get("r"), f"{{{REL}}}id": key})
            ET.SubElement(rels, "Relationship", Id=key, Type=REL + "/hyperlink",
                          Target=item.url, TargetMode="External")
        # Never interpret public PR or issue titles as formulas or markup.
        if isinstance(item.value, int):
            cell.set("t", "n")
            ET.SubElement(cell, X + "v").text = str(item.value)
        elif item.value:
            cell.set("t", "inlineStr")
            ET.SubElement(ET.SubElement(cell, X + "is"), X + "t").text = item.value

    for address, text in captions.items():
        write(data.find(f".//{X}c[@r='{address}']"), text)

    def append(pattern, index, values):
        row = deepcopy(patterns[pattern])
        row.set("r", str(index))
        for cell, value in zip(row, values, strict=True):
            cell.set("r", cell.get("r")[0] + str(index))
            write(cell, value)
        data.append(row)

    for offset, values in enumerate(rows):
        append(first + offset % 2, first + offset, values)
    if footer:
        # The task form has two merged footer bands below a variable-length table.
        merges = sheet.find(X + "mergeCells")
        for pattern, index in [(9, first + len(rows) + 1), (10, first + len(rows) + 2)]:
            merge = merges.find(f"{X}mergeCell[@ref='A{pattern}:F{pattern}']")
            merge.set("ref", f"A{index}:F{index}")
            append(pattern, index, [footer if pattern == 10 else ""] + [""] * 5)

    margins = sheet.find(X + "pageMargins")
    if len(links):
        sheet.insert(list(sheet).index(margins), links)
    for side in ("left", "right", "top", "bottom"):
        margins.set(side, "0.25")
    props = ET.Element(X + "sheetPr")
    ET.SubElement(props, X + "pageSetUpPr", fitToPage="1")
    sheet.insert(0, props)
    ET.SubElement(sheet, X + "pageSetup", orientation="landscape", paperSize="8",
                  fitToWidth="1", fitToHeight="1" if first == 6 else "0")
    return rels


def workbook(path, sheets):
    with ZipFile(TEMPLATES / path.name) as src:
        parts = {name: src.read(name) for name in src.namelist()}
    book = ET.fromstring(parts["xl/workbook.xml"])
    tabs = book.find(X + "sheets")
    names = ET.Element(X + "definedNames")
    book.insert(list(book).index(tabs) + 1, names)
    for n, (first, rows, captions, footer) in enumerate(sheets, 1):
        repeat = ET.SubElement(names, X + "definedName", name="_xlnm.Print_Titles", localSheetId=str(n - 1))
        repeat.text = f"'{tabs[n - 1].get('name')}'!$1:${first - 1}"
        name = f"xl/worksheets/sheet{n}.xml"
        sheet = ET.fromstring(parts[name])
        rels = fill(sheet, first, rows, captions, footer)
        parts[name] = ET.tostring(sheet, encoding="utf-8")
        if len(rels):
            parts[f"xl/worksheets/_rels/sheet{n}.xml.rels"] = ET.tostring(rels, encoding="utf-8")
    parts["xl/workbook.xml"] = ET.tostring(book, encoding="utf-8")
    with ZipFile(path, "w") as out:
        for name, content in parts.items():
            # Stable ZIP dates keep repeated runs with the same data byte-identical.
            out.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)

from __future__ import annotations

import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL_NS = {"r": "http://schemas.openxmlformats.org/package/2006/relationships"}
DOC_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def text(node: ET.Element | None) -> str:
    if node is None:
        return ""
    return "".join(part.text or "" for part in node.iterfind(".//m:t", NS))


def main() -> None:
    path = Path(sys.argv[1])
    compact = "--compact" in sys.argv[2:]
    with zipfile.ZipFile(path) as archive:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            shared = [text(item) for item in root.findall("m:si", NS)]

        rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        targets = {
            rel.attrib["Id"]: rel.attrib["Target"].lstrip("/")
            for rel in rels.findall("r:Relationship", REL_NS)
        }
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        sheets = []
        for sheet in workbook.findall("m:sheets/m:sheet", NS):
            target = targets[sheet.attrib[DOC_REL]]
            if not target.startswith("xl/"):
                target = "xl/" + target
            root = ET.fromstring(archive.read(target))
            rows = []
            for row in root.findall("m:sheetData/m:row", NS):
                cells = []
                for cell in row.findall("m:c", NS):
                    kind = cell.attrib.get("t", "n")
                    value_node = cell.find("m:v", NS)
                    value = value_node.text if value_node is not None else ""
                    if kind == "s" and value:
                        value = shared[int(value)]
                    elif kind == "inlineStr":
                        value = text(cell.find("m:is", NS))
                    cells.append(
                        {
                            "ref": cell.attrib.get("r"),
                            "type": kind,
                            "style": int(cell.attrib.get("s", "0")),
                            "value": value,
                            "formula": (cell.findtext("m:f", default="", namespaces=NS)),
                        }
                    )
                if cells:
                    rows.append({"row": int(row.attrib["r"]), "cells": cells})
            sheets.append(
                {
                    "name": sheet.attrib.get("name"),
                    "dimension": (root.find("m:dimension", NS) or {}).get("ref"),
                    "merged": [item.attrib["ref"] for item in root.findall("m:mergeCells/m:mergeCell", NS)],
                    "rows": rows,
                }
            )
    if compact:
        compact_sheets = []
        for sheet in sheets:
            compact_rows = []
            for row in sheet["rows"]:
                values = {
                    re.match(r"[A-Z]+", str(cell["ref"])).group(0): cell["value"]
                    for cell in row["cells"]
                }
                compact_rows.append({"row": row["row"], "values": values})
            compact_sheets.append({"name": sheet["name"], "rows": compact_rows})
        sheets = compact_sheets
    print(json.dumps({"file": str(path), "sheets": sheets}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

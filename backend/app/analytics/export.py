"""Small, dependency-free XLSX writer and PDF renderer using existing PyMuPDF."""

import re
from decimal import Decimal
from io import BytesIO
from xml.etree.ElementTree import Element, SubElement, tostring
from zipfile import ZIP_DEFLATED, ZipFile

import pymupdf

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"


def report_sections(report):
    """Same report contents in both formats; money kept as decimal numbers."""
    summary = [
        ["SmartLib AI - Library analytics"],
        ["Scope", report["scope"]],
        ["Period (UTC)", report["start"], report["end"]],
        ["Generated (UTC)", report["generated_at"]],
        ["Selected period", "Count"],
        *[[k.replace("_", " ").title(), v] for k, v in report["activity"].items()],
        ["Current snapshot", "Count"],
        *[[k.replace("_", " ").title(), v] for k, v in report["snapshot"].items()],
        ["Reservation requests include cancelled/expired requests."],
        ["Student counts use recorded student roles; not physical visits."],
        ["Current snapshot is independent of the selected dates."],
    ]
    return {
        "Summary": summary,
        "Daily circulation": [
            ["Date (UTC)", "Issued", "Returned", "Reservations"],
            *[
                [r["date"], r["issued"], r["returned"], r["reservations"]]
                for r in report["daily"]
            ],
        ],
        "Top borrowed": [
            ["Title", "ISBN", "Issues"],
            *[[r["title"], r["isbn"], r["count"]] for r in report["top_borrowed"]],
        ],
        "Top reserved": [
            ["Title", "ISBN", "Requests"],
            *[[r["title"], r["isbn"], r["count"]] for r in report["top_reserved"]],
        ],
        "Payments received": [
            ["Currency", "Amount", "Payments"],
            *[
                [r["currency"], Decimal(r["amount"]), r["payments"]]
                for r in report["collected"]
            ],
        ],
        "Outstanding now": [
            ["Currency", "Amount"],
            *[[r["currency"], Decimal(r["amount"])] for r in report["outstanding"]],
        ],
        "Inventory now": [
            ["Copy status", "Count"],
            *[[r["status"], r["count"]] for r in report["inventory"]],
        ],
    }


def _xml(node):
    return tostring(node, encoding="utf-8", xml_declaration=True)


def _clean(value):
    return re.sub(
        r"[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "", str(value)
    )


def export_xlsx(report):
    sheets = report_sections(report)
    ct = Element("Types", xmlns=CT)
    for ext, typ in (
        ("rels", "application/vnd.openxmlformats-package.relationships+xml"),
        ("xml", "application/xml"),
    ):
        SubElement(ct, "Default", Extension=ext, ContentType=typ)
    SubElement(
        ct,
        "Override",
        PartName="/xl/workbook.xml",
        ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
    )
    root_rels = Element("Relationships", xmlns=PKG)
    SubElement(
        root_rels,
        "Relationship",
        Id="rId1",
        Type=REL + "/officeDocument",
        Target="xl/workbook.xml",
    )
    workbook = Element("workbook", xmlns=NS, attrib={"xmlns:r": REL})
    sheetlist = SubElement(workbook, "sheets")
    relationships = Element("Relationships", xmlns=PKG)
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as z:
        for idx, (name, rows) in enumerate(sheets.items(), 1):
            rel_id = f"rId{idx}"
            SubElement(
                sheetlist, "sheet", name=name, sheetId=str(idx), attrib={"r:id": rel_id}
            )
            path = f"xl/worksheets/sheet{idx}.xml"
            SubElement(
                relationships,
                "Relationship",
                Id=rel_id,
                Type=REL + "/worksheet",
                Target=f"worksheets/sheet{idx}.xml",
            )
            SubElement(
                ct,
                "Override",
                PartName="/" + path,
                ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml",
            )
            sheet = Element("worksheet", xmlns=NS)
            cols = SubElement(sheet, "cols")
            SubElement(cols, "col", min="1", max="1", width="56", customWidth="1")
            SubElement(cols, "col", min="2", max="4", width="25", customWidth="1")
            data = SubElement(sheet, "sheetData")
            for row_num, values in enumerate(rows, 1):
                row = SubElement(data, "row", r=str(row_num))
                for col_num, value in enumerate(values):
                    if value is None:
                        continue
                    cell = SubElement(row, "c", r=f"{chr(65 + col_num)}{row_num}")
                    if isinstance(value, (int, Decimal)):
                        SubElement(cell, "v").text = str(value)
                    else:
                        # Explicit text, including formula-like book titles.
                        cell.set("t", "inlineStr")
                        SubElement(
                            SubElement(cell, "is"),
                            "t",
                            attrib={"xml:space": "preserve"},
                        ).text = _clean(value)
            z.writestr(path, _xml(sheet))
        z.writestr("[Content_Types].xml", _xml(ct))
        z.writestr("_rels/.rels", _xml(root_rels))
        z.writestr("xl/workbook.xml", _xml(workbook))
        z.writestr("xl/_rels/workbook.xml.rels", _xml(relationships))
    return buffer.getvalue()


def export_pdf(report):
    # Core PDF fonts are portable; XLSX retains exact Unicode book titles.
    with pymupdf.open() as doc:
        page = None
        y = 0

        def new_page():
            nonlocal page, y
            page = doc.new_page(width=595, height=842)
            page.insert_text(
                (42, 43),
                "SmartLib AI | Library analytics",
                fontsize=18,
                color=(0.08, 0.20, 0.38),
            )
            page.insert_text(
                (42, 64), f"{report['start']} to {report['end']} (UTC)", fontsize=10
            )
            page.insert_text(
                (42, 812),
                f"Page {len(doc)} | Full Unicode titles available in Excel.",
                fontsize=9,
            )
            y = 92

        for name, rows in report_sections(report).items():
            if page is None or y > 700:
                new_page()
            page.insert_text(
                (42, y), name, fontsize=14, color=(0.08, 0.20, 0.38), fontname="hebo"
            )
            y += 23
            for row in rows:
                line = "  |  ".join(str(v if v is not None else "-") for v in row)
                line = (
                    line.replace("\r", " ")
                    .replace("\n", " ")
                    .encode("cp1252", "replace")
                    .decode("cp1252")
                )
                # Wrap using actual Helvetica glyph widths, including long titles.
                pieces = []
                piece = ""
                for char in line:
                    if (
                        piece
                        and pymupdf.get_text_length(
                            piece + char, fontname="helv", fontsize=10
                        )
                        > 510
                    ):
                        pieces.append(piece)
                        piece = ""
                    piece += char
                pieces.append(piece)
                for piece in pieces:
                    if y > 775:
                        new_page()
                        page.insert_text(
                            (42, y), name + " (continued)", fontsize=13, fontname="hebo"
                        )
                        y += 21
                    page.insert_text((42, y), piece, fontsize=10)
                    y += 15
            y += 15
        return doc.tobytes(garbage=4, deflate=True)

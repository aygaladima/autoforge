"""Validated v1 exports for offline review and the isolated conversion child."""
from io import BytesIO
from math import isclose
import os
from pathlib import Path
import subprocess
import tempfile
from defusedxml import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from pypdf import PdfReader

from . import INDEX, make_production
from .render import STYLES

ROOT = Path(__file__).parent
REVIEWED_OFFICE = "26.8.3.1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def compact(text):
    return " ".join(text.split())


def office_parts(data):
    """Inspect only locally generated OOXML in memory. Never extract an archive."""
    with ZipFile(BytesIO(data)) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)) <= 64 and
                sum(i.file_size for i in archive.infolist()) <= 2_000_000,
                "Unexpected Office package size or duplicate part")
        parts = {}
        for name in names:
            require(name.endswith((".xml", ".rels")) and not name.startswith("/") and
                    ".." not in name.split("/") and "\\" not in name, "Unexpected Office part")
            root = ET.fromstring(archive.read(name))
            if name.endswith(".rels"):
                require(all(rel.get("TargetMode", "Internal").lower() == "internal" for rel in root),
                        "External link in Office export")
            parts[name] = root
    for tag in ("creator", "lastModifiedBy"):
        require(not parts["docProps/core.xml"].findtext("{*}" + tag), "Personal metadata")
    return parts


def check_sheet(parts, source):
    sheet = parts["xl/worksheets/sheet1.xml"]
    tabs = parts["xl/workbook.xml"].findall(".//{*}sheet")
    require(len(tabs) == 1 and tabs[0].get("state", "visible") == "visible"
            and not any(name.startswith("xl/worksheets/") and name != "xl/worksheets/sheet1.xml"
                        for name in parts), "Unexpected worksheets")
    require(not any(node.get("hidden") in ("1", "true") for node in sheet.iter()),
            "Hidden planner content")
    require({m.get("ref") for m in sheet.findall(".//{*}mergeCell")} ==
            {f"A{i}:F{i}" for i in (*range(1, 5), *range(14, 23))}, "Changed planner layout")
    strings = ["".join(si.itertext()) for si in parts["xl/sharedStrings.xml"]]
    cells = {c.get("r"): c for c in sheet.findall(".//{*}c")}
    require(len(cells) == len(sheet.findall(".//{*}c")), "Duplicate cell")
    require(all(c.get("t", "n") in ("n", "s") and c.find("{*}is") is None
                for c in cells.values()), "Unexpected planner cell type")
    populated = {ref for ref, cell in cells.items() if cell.find("{*}v") is not None}
    rows = source.findall(".//{*}table-row")
    formulas = {"E12": "SUM(E6:E11)"}
    total = 0
    for i in range(6, 12):
        formulas[f"E{i}"] = f"B{i}*(D{i}-C{i})"
        formulas[f"F{i}"] = f'IF(D{i}=0,"",(D{i}-C{i})/D{i})'
        units, cost, price, profit, margin = [
            float(cells[f"{col}{i}"].findtext("{*}v")) for col in "BCDEF"]
        require(isclose(profit, units * (price - cost)) and
                isclose(margin, (price - cost) / price), "Incorrect cached row")
        total += profit
    actual = {ref: cell.findtext("{*}f") for ref, cell in cells.items()
              if cell.find("{*}f") is not None}
    require(actual == formulas and total == float(cells["E12"].findtext("{*}v")) == 366,
            "Changed planner formula or total")
    for i, row in enumerate(rows[:22], 1):
        offset = 0
        for cell in row.findall("{*}table-cell"):
            if offset >= 6:
                break
            col = "ABCDEF"[offset]
            offset += int(cell.get(
                "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}number-columns-repeated", "1"))
            value = cell.find("{*}p")
            if value is None:
                continue
            ref = f"{col}{i}"
            require(ref in populated, "Missing planner value")
            populated.remove(ref)
            target = cells[ref]
            raw = target.findtext("{*}v")
            numeric = cell.get("{urn:oasis:names:tc:opendocument:xmlns:office:1.0}value")
            if numeric is None:
                require(target.get("t") == "s", "Expected a label")
                require(0 <= int(raw) < len(strings), "Invalid label index")
                require(compact(strings[int(raw)]) == compact("".join(value.itertext())),
                        "Changed planner text")
            else:
                require(target.get("t", "n") == "n" and isclose(float(raw), float(numeric)),
                    "Changed numeric cell")
    require(not populated, "Unexpected planner values")


def check_document(parts, source):
    word = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    styles = {style.get(word + "styleId"): style for style in parts["word/styles.xml"]}
    for name, (size, _, _) in STYLES.items():
        style = styles.get(name)
        font = style.find("{*}rPr/{*}sz") if style is not None else None
        require(font is not None and font.get(word + "val") == str(2 * size),
                "Changed document typography")
    expected = [(p.get("{urn:oasis:names:tc:opendocument:xmlns:text:1.0}style-name"),
                 compact(p.text)) for p in source.findall(".//{*}body//{*}p")]
    actual = []
    for p in parts["word/document.xml"].findall(".//{*}p"):
        style = p.find("{*}pPr/{*}pStyle")
        actual.append((style.get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val"),
                       compact("".join(t.text or "" for t in p.findall(".//{*}t")))))
    require(actual == expected, "Changed document text or style")


def convert(path, extension):
    folder = path.parent
    env = dict(os.environ, HOME=str(folder), XDG_CACHE_HOME=str(folder / "cache"),
               TMPDIR=str(folder), LC_ALL="C.UTF-8")
    if extension in ("xlsx", "docx"):
        version = subprocess.check_output(["soffice", "--version"], env=env, text=True, timeout=15)
        require(version.split()[:2] == ["LibreOffice", REVIEWED_OFFICE],
                "Revalidate the Office converter version before export")
    subprocess.run(["soffice", "-env:UserInstallation=" + (folder / "profile").as_uri(),
                    "--headless", "--convert-to", extension, "--outdir", str(folder), str(path)],
                   check=True, timeout=120, capture_output=True, env=env)
    output = path.with_suffix("." + extension)
    require(0 < output.stat().st_size <= 2_000_000, "Invalid conversion size")
    return output


def check_printed_text(text, expected):
    """A layout line break can split a long word or replace a space."""
    remaining = compact(expected)
    for line in text.splitlines():
        line = compact(line)
        if line:
            require(remaining.startswith(line), "PDF content differs from source")
            remaining = remaining[len(line):].removeprefix(" ")
    require(not remaining, "Truncated PDF content")


def check_pdf(path, source):
    data = path.read_bytes()
    require(data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF"), "Broken PDF")
    doc = PdfReader(BytesIO(data), strict=True)
    require(len(doc.pages) == 1 and not doc.is_encrypted, "Expected one printable page")
    page = doc.pages[0]
    require(abs(float(page.cropbox.width) - 595) < 2 and
            abs(float(page.cropbox.height) - 842) < 2 and not page.rotation,
            "Expected portrait A4")
    info = subprocess.check_output(["pdfinfo", str(path)], timeout=15, text=True,
                                   env=dict(os.environ, LC_ALL="C"))
    props = dict(line.split(":", 1) for line in info.splitlines() if ":" in line)
    require(props["Pages"].strip() == "1" and props["JavaScript"].strip() == "no"
            and not props.get("Author", "").strip(), "Check PDF layout or metadata")
    text = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], timeout=15)
    expected = " ".join("".join(p.itertext()) for p in source.findall(".//{*}body//{*}p"))
    check_printed_text(text.decode(), expected)


def package(job, order, bindings):
    """Return one ZIP for a trusted paid order. Call only in an isolated export process."""
    from . import portfolio
    if order["offer_id"] in portfolio.PRODUCTS:
        return portfolio.package(job, order, bindings)
    _, data = make_production(bindings)(job, order)
    key = order["kind"], order["offer_id"]
    require(key in INDEX, "No commercial export for legacy fixtures")
    sheet = key[1] in ("pricing-v1", "planner-v1")
    with tempfile.TemporaryDirectory() as tmp:
        original = Path(tmp).resolve() / ("Planner.fods" if sheet else "Document.fodt")
        original.write_bytes(data)
        source = ET.fromstring(data)
        office = convert(original, "xlsx" if sheet else "docx")
        parts = office_parts(office.read_bytes())
        (check_sheet if sheet else check_document)(parts, source)
        preview = convert(office, "pdf")
        check_pdf(preview, source)
        entries = {p.name: p.read_bytes() for p in (original, office, preview)}
        entries["Start here.txt"] = (ROOT / "GUIDE.md").read_bytes()
        buffer = BytesIO()
        with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
            for name, value in entries.items():
                archive.writestr(name, value)
        with ZipFile(buffer) as archive:
            require(archive.namelist() == list(entries) and
                    all(archive.read(k) == v for k, v in entries.items()), "ZIP mismatch")
        return buffer.getvalue()

"""Offline review exports from validated v1 jobs. Never run inside Store.work."""
from io import BytesIO
from math import isclose
import os
from pathlib import Path
import subprocess
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from . import INDEX, make_production

ROOT = Path(__file__).parent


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
                require(all(rel.get("TargetMode") != "External" for rel in root),
                        "External link in Office export")
            parts[name] = root
    for tag in ("creator", "lastModifiedBy"):
        require(not parts["docProps/core.xml"].findtext("{*}" + tag), "Personal metadata")
    return parts


def check_sheet(parts, source):
    sheet = parts["xl/worksheets/sheet1.xml"]
    strings = ["".join(si.itertext()) for si in parts["xl/sharedStrings.xml"]]
    cells = {c.get("r"): c for c in sheet.findall(".//{*}c")}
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
            target = cells[f"{col}{i}"]
            raw = target.findtext("{*}v")
            if target.get("t") == "s":
                require(compact(strings[int(raw)]) == compact("".join(value.itertext())),
                        "Changed planner text")
            else:
                require(isclose(float(raw), float(cell.get(
                    "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}value"))),
                    "Changed numeric cell")


def check_document(parts, source):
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
    subprocess.run(["soffice", "-env:UserInstallation=" + (folder / "profile").as_uri(),
                    "--headless", "--convert-to", extension, "--outdir", str(folder), str(path)],
                   check=True, timeout=120, capture_output=True, env=env)
    output = path.with_suffix("." + extension)
    require(0 < output.stat().st_size <= 2_000_000, "Invalid conversion size")
    return output


def check_pdf(path, source):
    data = path.read_bytes()
    require(data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF"), "Broken PDF")
    info = subprocess.check_output(["pdfinfo", str(path)], timeout=15, text=True,
                                   env=dict(os.environ, LC_ALL="C"))
    props = dict(line.split(":", 1) for line in info.splitlines() if ":" in line)
    require(props["Pages"].strip() == "1" and props["JavaScript"].strip() == "no"
            and not props.get("Author", "").strip(), "Check PDF layout or metadata")
    text = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], timeout=15)
    expected = " ".join("".join(p.itertext()) for p in source.findall(".//{*}body//{*}p"))
    require(compact(text.decode()) == compact(expected), "PDF content differs from source")


def package(job, order, bindings):
    """Return one ZIP for a trusted paid order. Call only in an isolated export process."""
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

"""Pure UTF-8 Flat OpenDocument rendering. Only trusted, bundled templates."""
import hashlib
from pathlib import Path
import re
from xml.sax.saxutils import escape
from xml.etree import ElementTree as ET

MASTER = Path(__file__).with_name("planner.fods").read_bytes()
MASTER_HASH = "65e690c01e94f582871748e51e91ceb11ff202bebf79bb8857f57cdde8a6333f"
ITEMS = ("Notebook", "Print", "Card", "Sticker", "Journal", "Poster")


def spreadsheet(oid, data):
    if hashlib.sha256(MASTER).hexdigest() != MASTER_HASH:
        raise ValueError("Unverified workbook")
    values = {"Order DEMO ": f"Order {oid} "}
    if data:
        values.update(zip(ITEMS, data["items"], strict=True))
        values.update({"Demo Studio": data["business"], "USD": data["currency"]})
    # One pass so an item named like another placeholder stays literal.
    pattern = r"(?<=>)(" + "|".join(values) + r")(?= ?<)"
    return re.sub(pattern, lambda m: escape(values[m[0]]), MASTER.decode()).encode()


def money(ccy, minor):
    return f"{ccy} {minor // 100:,}.{minor % 100:02d}"


def paragraphs(oid, d):
    yield "Tag", d["business"]
    yield "Title", d.get("type", "Project brief")
    yield "Body", f"For {d['client']}    /    Ref {d['reference']}"
    if "type" in d:
        due = "Due" if d["type"] == "Invoice" else "Valid through"
        yield "Body", f"Issued {d['issued']}    /    {due} {d['until']}"
        yield "Tag", "Description"
        yield "Body", d["description"]
        yield "Tag", "Quantity and unit price"
        yield "Body", f"{d['quantity']:,} × {money(d['currency'], d['unit_minor'])}"
        yield "Tag", "Calculated total"
        yield "Total", money(d["currency"], d["quantity"] * d["unit_minor"])
        yield "Small", "No tax, discounts or fees added."
    else:
        yield "Total", d["title"]
        for key in ("objective", "scope", "acceptance", "deadline"):
            yield "Tag", key.capitalize()
            yield "Body", d[key]
    if "note" in d:
        yield "Tag", "Notes"
        yield "Body", d["note"]
    yield "Small", f"Order {oid} "


STYLES = {"Tag": (11, "#096959", "bold"), "Title": (28, "#000000", "bold"),
          "Total": (18, "#133148", "bold"), "Body": (12, "#133148", "normal"),
          "Small": (9, "#455965", "normal")}


def document(lines):
    styles = "".join(f"""
    <style:style style:name="{name}" style:family="paragraph">
      <style:paragraph-properties fo:margin-top="0.16in" fo:keep-together="always"/>
      <style:text-properties fo:font-family="Liberation Sans" fo:font-size="{size}pt"
        fo:color="{color}" fo:font-weight="{weight}"/>
    </style:style>""" for name, (size, color, weight) in STYLES.items())
    body = "\n".join(f'<text:p text:style-name="{style}">{escape(value)}</text:p>'
                     for style, value in lines)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0"
 xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"
 office:mimetype="application/vnd.oasis.opendocument.text" office:version="1.3">
 <office:styles>{styles}</office:styles>
 <office:body><office:text>{body}</office:text></office:body>
</office:document>""".encode()


def render(oid, offer, data):
    if offer in ("pricing-v1", "planner-v1"):
        return spreadsheet(oid, data)
    return document(paragraphs(oid, data))


def check(content, oid, offer, data):
    if type(content) is not bytes or not 0 < len(content) <= 65536:
        raise ValueError("Invalid artifact size")
    expected = (spreadsheet(oid, data) if offer in ("pricing-v1", "planner-v1")
                else document(paragraphs(oid, data)))
    if content != expected:
        raise ValueError("Artifact differs from approved template")
    root = ET.fromstring(content)
    if offer in ("pricing-v1", "planner-v1"):
        rows = root.findall(".//{*}table-row")
        names = [row.find("{*}table-cell/{*}p").text for row in rows[5:11]]
        if names != list(data.get("items", ITEMS)) or content.count(b"table:formula=") != 13:
            raise ValueError("Incorrect pricing rows")
        if data and (escape(data["business"]) not in content.decode()
                     or data["currency"] not in content.decode()):
            raise ValueError("Missing customization")
    else:
        actual = [(p.get("{urn:oasis:names:tc:opendocument:xmlns:text:1.0}style-name"), p.text)
                  for p in root.findall(".//{*}p")]
        if actual != list(paragraphs(oid, data)):
            raise ValueError("Incorrect document content")

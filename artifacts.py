"""Private, bounded artifact envelope for trusted production adapters only."""
import hashlib
import io
import os
import re
import stat
import zipfile

from defusedxml.ElementTree import fromstring
from pypdf import PdfReader

LIMIT = int(os.getenv("ARTIFACT_BYTES", 8 * 1024**2))
if not 65536 <= LIMIT <= 64 * 1024**2:
    raise ValueError("ARTIFACT_BYTES outside supported range")
MIME = {
    "txt": "text/plain",
    "fods": "application/vnd.oasis.opendocument.spreadsheet",
    "fodt": "application/vnd.oasis.opendocument.text",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "zip": "application/zip",
    "pdf": "application/pdf",
}
OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"


def xml(data):
    root = fromstring(data, forbid_dtd=True)
    for elem in root.iter():
        if elem.tag.split("}")[-1].lower() in {"script", "object", "oleobject", "altchunk"}:
            raise ValueError("Embedded content")
        for key, value in elem.attrib.items():
            if ((key.endswith("}href") and not value.startswith("#")) or
                    (key == "TargetMode" and value.lower() == "external")):
                raise ValueError("External link")
    return root


def validate(ext, data, budget=None):
    if ext not in MIME or type(data) is not bytes or not 0 < len(data) <= LIMIT:
        raise ValueError("Unsupported or oversized artifact")
    if ext == "txt":
        if "\0" in data.decode():
            raise ValueError("Binary text")
    elif ext in ("fods", "fodt"):
        root = xml(data)
        body = "spreadsheet" if ext == "fods" else "text"
        if (root.tag != OFFICE+"document" or root.get(OFFICE+"mimetype") != MIME[ext]
                or root.find(OFFICE+"body/"+OFFICE+body) is None):
            raise ValueError("Wrong OpenDocument type")
    elif ext == "pdf":
        if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
            raise ValueError("Invalid PDF")
        doc = PdfReader(io.BytesIO(data), strict=True)
        if doc.is_encrypted or not len(doc.pages) or any(
                key in doc.root_object for key in ("/OpenAction", "/AA", "/Names", "/AcroForm")):
            raise ValueError("Unsupported PDF")
        if any("/AA" in page or "/Annots" in page for page in doc.pages):
            raise ValueError("Interactive PDF")
    else:
        if not data.startswith(b"PK\x03\x04") or budget is not None and ext == "zip":
            raise ValueError("Invalid or nested collection")
        if budget is None:
            budget = [LIMIT * 4, 512]
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            names = set()
            roots = {}
            for item in archive.infolist():
                name = item.filename
                budget[0] -= item.file_size
                budget[1] -= 1
                if (min(budget) < 0 or item.orig_filename != name or name.casefold() in names
                        or item.flag_bits & 1 or item.compress_type not in (0, 8)
                        or stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG, stat.S_IFDIR)
                        or len(name) > 180 or item.file_size > LIMIT
                        or item.file_size > 200 * max(item.compress_size, 1)
                        or any(not re.fullmatch(r'[a-zA-Z0-9_\[\]. -]+', part)
                               or part.endswith((".", " ")) for part in name.rstrip("/").split("/"))):
                    raise ValueError("Unsafe archive")
                names.add(name.casefold())
                if any(part.split(".")[0].upper() in {"CON", "AUX", "NUL", "PRN"} or
                       re.fullmatch(r"(?:COM|LPT)[1-9]", part.split(".")[0].upper())
                       for part in name.split("/")):
                    raise ValueError("Reserved filename")
                if item.is_dir():
                    continue
                content = archive.read(item)
                suffix = name.rsplit(".", 1)[-1].lower()
                if ext == "zip":
                    validate(suffix, content, budget)
                elif suffix in ("xml", "rels"):
                    roots[name] = xml(content)
                elif suffix not in ("png", "jpg", "jpeg"):
                    raise ValueError("Unsupported Office component")
            if ext != "zip":
                path, tag = ("xl/workbook.xml", "workbook") if ext == "xlsx" else ("word/document.xml", "document")
                expected = MIME[ext] + ".main+xml"
                if (path not in roots or roots[path].tag.split("}")[-1] != tag
                        or not any(n.get("PartName") == "/"+path and n.get("ContentType") == expected
                                   for n in roots.get("[Content_Types].xml", []))):
                    raise ValueError("Office MIME mismatch")
            elif not any(not i.is_dir() for i in archive.infolist()):
                raise ValueError("Empty collection")
    return hashlib.sha256(data).hexdigest()

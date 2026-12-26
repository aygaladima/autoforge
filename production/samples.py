"""Build a private, deduplicated companion to the Growth editorial folder."""
import argparse
from hashlib import sha256
from html import escape
import json
from pathlib import Path

import artifacts
from growth.desk import USD, check
from growth.listings import PREVIEWS, SAMPLES_BY_NAME
from growth.positioning import PITCH
from production.portfolio import INDEX

ROOT = Path(__file__).parent


def build(folder):
    check()
    manifest = json.loads((ROOT / "sample-digests.json").read_text())
    files, cards = {}, []
    for (kind, key), offer in INDEX.items():
        links = []
        for name, caption in PREVIEWS[key]:
            data = SAMPLES_BY_NAME[name].read_bytes()
            digest = sha256(data).hexdigest()
            if manifest.get(name) != digest:
                raise ValueError("Unreviewed preview for "+key)
            if digest not in files:
                artifacts.validate("pdf", data)
                files[digest] = ("sample-"+digest[:16]+".pdf", data)
            filename, _ = files[digest]
            links.append(f'<a href="{filename}">{escape(caption)} · PDF</a>')
        cards.append(f'<article><small>USD {USD[key]/100:.2f} · {kind}</small>'
                     f'<h3>{escape(offer["title"])}</h3><p>{escape(PITCH[key][3])}</p>'
                     + ''.join(links) + '</article>')
    if manifest.keys() != SAMPLES_BY_NAME.keys() or len(files) != 8 or len(cards) != 9:
        raise ValueError("Review sample coverage before changing the catalogue")
    page = (ROOT / "samples.html").read_text().replace("<!--cards-->", "".join(cards))
    folder.mkdir(mode=0o700)
    for filename, data in files.values():
        with (folder / filename).open("xb") as f:
            f.write(data)
    with (folder / "index.html").open("x", encoding="utf-8") as f:
        f.write(page)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    build(parser.parse_args().folder)

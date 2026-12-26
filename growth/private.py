"""Build a private customer UI for the existing TLS edge. No credentials or deployment."""
import json
from pathlib import Path
import sys

from growth.listings import COPY, Listings
from growth.support import ESCALATE

ROOT = Path(__file__).resolve().parent


def catalogue():
    listings = Listings()
    result = {}
    try:
        for key, (kind, row) in listings.rows.items():
            if key not in COPY:  # Legacy flat-file fixture only
                continue
            ext, summary, scope = COPY[key]
            name, choices = listings.choices(key)
            options = [] if not name else [
                [value, listings.requirements(key, {name: value})] for value in choices]
            result[key] = dict(**row, kind=kind, ext=ext, summary=summary, scope=scope,
                               field=name, options=options)
        return result
    finally:
        listings.store.db.close()


def build(folder):
    edge = (ROOT.parent / "deploy/nginx.conf").read_text()
    anchor = "    listen 8443 ssl;"
    if edge.count(anchor) != 1:
        raise ValueError("Review customer TLS listener")
    locations = [anchor]
    folder.mkdir(mode=0o755)
    assets = {"html": "text/html", "css": "text/css", "js": "application/javascript"}
    for ext, mime in assets.items():
        name = "customer." + ext
        path = "/store" if ext == "html" else "/store." + ext
        data = (ROOT / ("style.css" if ext == "css" else name)).read_text()
        if ext == "js":
            data = "const offers = " + json.dumps(catalogue()) + ";\nconst topics = " + json.dumps(ESCALATE) + ";\n" + data
        target = folder / name
        if ext == "css":
            data += "\n[hidden]{display:none!important} .card{margin:1rem 0} .card select{margin-top:1rem}"
        target.write_text(data)
        target.chmod(0o644)
        locations.append(f"""    location = {path} {{
      alias /opt/customer/{name};
      default_type {mime};
      charset utf-8;
      add_header Cache-Control no-store always;
      add_header X-Content-Type-Options nosniff always;
      add_header Referrer-Policy no-referrer always;
      add_header Strict-Transport-Security "max-age=86400" always;
      add_header Content-Security-Policy "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'" always;
    }}""")
    conf = folder / "nginx.conf"
    conf.write_text(edge.replace(anchor, "\n".join(locations)))
    conf.chmod(0o644)
    folder.chmod(0o755)


if __name__ == "__main__":
    build(Path(sys.argv[1]))

"""Run python -m production.demo in a disposable in-memory sandbox."""
import json
from pathlib import Path
import secrets

from core import Store, simulate
from . import catalog, make_production, INDEX

EXAMPLES = json.loads(Path(__file__).with_name("examples.json").read_text())


def demo(kind, offer, fields):
    store = Store(":memory:", growth=catalog)
    try:
        oid = simulate(store, secrets.token_bytes(32), kind, offer)
        store.production = make_production({(oid, "c1", offer): fields})
        store.work()
        return store.download(oid, store.approve(oid))
    finally:
        store.db.close()


if __name__ == "__main__":
    for kind, offer in INDEX:
        print(offer, len(demo(kind, offer, EXAMPLES.get(offer))), "bytes delivered")

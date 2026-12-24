"""Compatibility selector for ZIP review. All production runs through Store.work."""
import os

MARKER = "production-bundle-review-v1"


def initialize(path):
    """Select the delivery mode once, before any process accepts orders."""
    from integration import application
    os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
    store = application(path)
    try:
        with store.db:
            store.db.execute("INSERT INTO migrations VALUES(?)", (MARKER,))
    finally:
        store.db.close()


def enabled(db):
    return bool(db.execute("SELECT 1 FROM migrations WHERE name=?", (MARKER,)).fetchone())


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_database")
    initialize(parser.parse_args().new_database)

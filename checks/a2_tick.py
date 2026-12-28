"""Single isolated pass through the existing local editorial engine."""
from pathlib import Path
from contextlib import closing
import sqlite3
import time
from growth import engine
from checks.fallback import limits


def tick():
    limits(Path("/sys/fs/cgroup"))
    if set(Path("/sys/class/net").iterdir()) != {Path("/sys/class/net/lo")}:
        raise PermissionError("Offline only")
    path = Path("/register/register.sqlite")
    if not path.is_file():
        raise FileNotFoundError("Initialize the register before scheduling")
    engine.serve(path,once=True,offline=True)
    with closing(sqlite3.connect(path)) as db:
        result = engine.health(db,int(time.time()))
        if not result["ok"]:
            raise RuntimeError("Check acquisition alerts")
        print("Paused" if result["paused"] else "Offline only")


if __name__ == "__main__":
    tick()

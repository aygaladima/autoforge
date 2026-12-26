"""Run inside a disposable networkless worker. Never open the deployment DB."""
from pathlib import Path
import secrets
import tempfile
from integration import application
from vault import transfer, verify

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    service = application(root/"state.db")
    key = secrets.token_bytes(32)
    try:
        transfer(root/"state.db",root/"archive.afb",key)
        assert verify(root/"archive.afb",key)["paused"]
        transfer(root/"archive.afb",root/"recovered.db",key,True)
    finally:
        service.db.close()
    print("PASS encrypted backup and isolated recovery while source open")

"""Private Compose lifecycle for Linux or Windows 11 under WSL 2. No activation flags."""
import argparse
import datetime
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def run(*args, capture=False):
    return subprocess.run(args,cwd=ROOT,check=True,text=True,
                          stdout=subprocess.PIPE if capture else None).stdout


def external(name, directory):
    raw = os.environ.get(name, "")
    path = Path(raw).resolve(strict=True)
    if not Path(raw).is_absolute() or path.is_relative_to(ROOT) or ":" in raw or "," in raw:
        raise ValueError("Use an absolute external Linux path for "+name)
    if not (path.is_dir() if directory else path.is_file()):
        raise ValueError("Wrong file type for "+name)
    return str(path)


def main(action, recovered=False, archive=None):
    compose = ["docker","compose","-f","compose.private.yaml"]
    worker = "autoforge-worker:local"
    if os.environ.get("AUTOFORGE_OFFLINE","0") not in ("0","1"):
        raise ValueError("Invalid offline mode")
    if os.environ.get("AUTOFORGE_OFFLINE")=="1":
        compose.extend(["-f","deploy/offline.yaml"])
        worker = "autoforge-worker:1.0.0-rc1"
        if action in ("backup","verify","restore"):
            run(sys.executable,"checks/preflight.py")
    if os.getenv("AUTOFORGE_A1") == "1":
        if os.getenv("AUTOFORGE_OFFLINE") == "1":
            raise ValueError("Use the native A1 images")
        compose.extend(["-f","deploy/a1.yaml"])
    db = "/data/state.db"
    if recovered:
        compose.extend(["-f","deploy/recovered.yaml"])
        db = "/data/recovered.db"
    offline = [*compose,"run","--rm","--no-deps","-T"]
    if action == "stop":
        run(*compose,"stop")
    elif action == "status":
        run(*compose,"ps","--all")
        run(*compose,"exec","-T","api","python","owner.py","status")
    elif action == "pause":
        run(*compose,"exec","-T","api","python","owner.py","pause")
    elif action in ("start","restart","init"):
        if recovered and action == "init":
            raise ValueError("Cannot initialize a recovered database")
        external("FORGE_SECRETS",True)
        run(sys.executable,"checks/preflight.py")
        if action == "init":
            run(*offline,"worker","sh","-ec","test ! -e /data/state.db && test ! -e /data/recovered.db")
        else:
            run(*offline,"worker","test","-s",db)
        if action == "restart":
            run(*compose,"stop")
        run(*compose,"up","-d","--wait","--wait-timeout","180")
    else:
        folder = external("BACKUPS", True)
        key = external("BACKUP_KEY_FILE", False)
        if Path(key).is_relative_to(folder):
            raise ValueError("Keep the backup key separate")
        if action == "backup":
            archive = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ.afb")
        if not archive or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}\.afb",archive):
            raise ValueError("Supply just the archive filename, ending in .afb")
        if action != "verify" and run(*compose,"ps","-q",capture=True).strip():
            raise ValueError("Stop the project before backup or restore")
        if action == "restore" and recovered:
            raise ValueError("Restore only to an unused recovered.db from the base profile")
        path = Path(folder)/archive
        if path.is_symlink():
            raise ValueError("Use a regular archive file")
        secret = ["-v",key+":/run/backup-key:ro","-e","BACKUP_KEY_FILE=/run/backup-key"]
        if action == "backup":
            run(*offline,*secret,"-v",folder+":/backup","worker","python","vault.py",
                "backup",db,"/backup/"+archive)
            print("Archive created",archive,flush=True)
        if not path.is_file():
            raise ValueError("Missing backup")
        run("docker","run","--rm","--pull=never","--network","none","--read-only","--cap-drop","ALL",
            "--tmpfs","/tmp:rw,nosuid,nodev,noexec,size=256m",*secret,"-v",str(path)+":/verify.afb:ro",
            worker,"python","vault.py","verify","/verify.afb")
        if action == "restore":
            run(*offline,*secret,"-v",str(path)+":/verify.afb:ro","worker","python","vault.py",
                "restore","/verify.afb","/data/recovered.db")
            print("Restored paused. Review RECOVERY.md and use --recovered for this database.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["init","start","stop","restart","pause","status","backup","verify","restore"])
    parser.add_argument("--recovered",action="store_true")
    parser.add_argument("--archive")
    args = parser.parse_args()
    try:
        main(**vars(args))
    except (OSError,ValueError,subprocess.CalledProcessError) as error:
        sys.exit("Operation incomplete. Check the private profile and service status. "+str(error))

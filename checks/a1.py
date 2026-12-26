"""Private A1 host supervisor. No OCI API, public listener or credential provisioning."""
import argparse
from datetime import date, datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
ETC = Path("/etc/autoforge")
STATE = Path("/var/lib/autoforge")
REMOTE = Path("/mnt/autoforge-recovery")
COMPOSE = ["docker","compose","-f","compose.private.yaml","-f","deploy/a1.yaml"]
SAFE = ["docker","run","--rm","--pull=never","--network","none","--read-only",
        "--cap-drop","ALL","--security-opt","no-new-privileges","--pids-limit","64"]


def policy(config, today):
    mode = config.get("mode")
    if mode == "disabled":
        return mode
    if mode not in ("private","pre-launch"):
        raise PermissionError("Commercial mode and unknown modes locked")
    age = (today-date.fromisoformat(config["checked"])).days
    if (not 0 <= age < 30 or config.get("always_free_confirmed") is not True
            or config.get("shape") != "VM.Standard.A1.Flex"
            or config.get("ocpus") != 2 or config.get("ram_gb") != 12
            or config.get("boot_gb") != 50 or config.get("extra_volumes") != 0
            or config.get("budget") != 0):
        raise PermissionError("Reconfirm the tenancy, aggregate quotas and zero-cost estimate")
    return mode


def copy_verified(src, folder):
    def digest(path):
        with path.open("rb") as stream:
            return hashlib.file_digest(stream,"sha256").digest()
    target = folder/src.name
    with src.open("rb") as source, target.open("xb") as dest:
        shutil.copyfileobj(source,dest)
        dest.flush()
        os.fsync(dest.fileno())
    if digest(src) != digest(target):
        raise OSError("Recovery copy mismatch")


def run(*args, capture=False):
    return subprocess.run(args, cwd=ROOT, check=True, text=True,
                          stdout=subprocess.PIPE if capture else None).stdout


def register(action, filename):
    run(*SAFE,"--cpus=.2","--memory=512m","--tmpfs","/tmp:rw,noexec,size=128m",
        "-v",f"{STATE}/growth:/register","-v",f"{STATE}/backups:/backup",
        "-v",f"{ETC}/backup.key:/key:ro","-v",f"{ROOT}/checks/register_copy.py:/run/copy.py:ro",
        "-e","PYTHONPATH=/app","autoforge-worker:local","python","/run/copy.py",
        action,filename)


def backup(db):
    folder = STATE/"backups"
    if not REMOTE.is_mount() or REMOTE.stat().st_dev == folder.stat().st_dev:
        raise OSError("Separate recovery mount required")
    for path in (folder, REMOTE):
        if shutil.disk_usage(path).free < 2*1024**3 or len(list(path.glob("*.afb"))) >= 14:
            raise OSError("Rotate verified backups or review capacity")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive = stamp+".afb"
    remote = "/backup/"+archive
    # SQLite online backup API provides a consistent snapshot while the worker runs.
    command = [*COMPOSE,"run","--rm","--no-deps","-T","-v",f"{folder}:/backup",
               "-v",f"{ETC}/backup.key:/key:ro","-e","BACKUP_KEY_FILE=/key",
               "worker","python","vault.py"]
    run(*command,"backup","/data/"+db,remote)
    run(*command,"verify",remote)
    copy_verified(folder/archive,REMOTE)
    if (STATE/"growth/register.sqlite").exists():
        register("backup",stamp+".growth")
        copy_verified(folder/(stamp+".growth"),REMOTE)
    print("Verified snapshot",stamp)


def acquisition(*args):
    # Never share the commerce volume, network, channel secrets or OCI credentials.
    run(*SAFE,"--cpus=.2","--memory=384m","--tmpfs","/tmp:rw,noexec,size=32m",
        "--mount",f"type=bind,src={STATE}/growth,dst=/register",
        "-e","GROWTH_REGISTER=/register/register.sqlite",
        "autoforge-sandbox:local","python","-m",*args)


def main(action, archive):
    os.umask(0o077)
    os.environ.update(AUTOFORGE_A1="1", AUTOFORGE_OFFLINE="0", COMPOSE_PROJECT_NAME="autoforge-a1",
                      FORGE_SECRETS=str(ETC), BACKUP_KEY_FILE=str(ETC/"backup.key"),
                      BACKUPS=str(STATE/"backups"))
    manager = [sys.executable,"checks/manage.py"]
    if action == "stop":
        run(*manager,"stop")
        return
    with (STATE/"host.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        try:
            config = json.loads((ETC/"policy.json").read_text())
            if not isinstance(config,dict):
                raise ValueError("Expected a policy object")
        except (OSError,ValueError):
            run(*manager,"stop")
            raise
        recovered = (STATE/"recovered").exists()
        flags = ["--recovered"] if recovered else []
        if action == "restore":
            if config["mode"] != "disabled" or recovered or not archive:
                raise ValueError("Restore disabled installation to a new path only")
            run(*manager,"restore","--archive",archive)
            (STATE/"recovered").touch(exist_ok=False)
            return
        if action == "restore-growth":
            if config["mode"] != "disabled" or not archive:
                raise ValueError("Disable stack before register recovery")
            register("restore",archive)
            return
        try:
            mode = policy(config,date.today())
        except (PermissionError, ValueError, KeyError, TypeError):
            run(*manager,"stop")
            raise
        if mode == "disabled":
            run(*manager,"stop")
            return
        scheduled = mode == "pre-launch" and config.get("drafts") is True
        if action == "init-growth":
            acquisition("growth.operator","init")
        elif action == "pause":
            run(*manager,"pause",*flags)
            if (STATE/"growth/register.sqlite").is_file():
                acquisition("growth.operator","stop")
        elif action == "drafts":
            if scheduled:
                acquisition("growth.desk","campaigns")
        elif action == "backup":
            backup("recovered.db" if recovered else "state.db")
        elif action == "health":
            rows = run(*COMPOSE,"ps","--format","json",capture=True)
            healthy = {row["Service"] for row in map(json.loads,rows.splitlines())
                       if row["Health"] == "healthy" and row["State"] == "running"}
            if healthy != {"edge","api","worker"}:
                raise SystemExit("Check containers and worker heartbeat")
            if scheduled:
                acquisition("growth.operator","health")
        else:
            run(*manager,action,*flags)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action",choices="init start restart stop status pause backup restore restore-growth init-growth drafts health".split())
    parser.add_argument("--archive")
    args = parser.parse_args()
    main(args.action,args.archive)

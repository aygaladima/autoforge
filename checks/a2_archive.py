"""Package exactly one committed tree and an authenticated pair of encrypted snapshots."""
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

from checks.a1 import copy_verified, ROOT


def digest(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def package(folder, stamp, revision, snapshots=None):
    if datetime.strptime(stamp,"%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).strftime("%Y%m%dT%H%M%SZ") != stamp:
        raise ValueError("Bad timestamp")
    name = folder / (stamp+".zip")
    staging = folder / (stamp+".partial")
    if subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip() != revision:
        raise ValueError("Unexpected release revision")
    with staging.open("xb") as tmp:
        subprocess.run(["git","archive","--format=zip",revision],cwd=ROOT,stdout=tmp,check=True)
    with ZipFile(staging,"a") as archive:
        archive.writestr("REVISION",revision+"\n")
        for ext in (".afb",".growth"):
            path = (snapshots or folder)/(stamp+ext)
            if path.is_symlink() or not path.is_file():
                raise ValueError("Missing snapshot")
            archive.write(path,"encrypted/"+path.name)
        entries = []
        for item in archive.infolist():
            if not item.is_dir():
                with archive.open(item) as stream:
                    entries.append(digest(stream)+"  "+item.filename+"\n")
        archive.writestr("MIGRATION.sha256","".join(entries))
    with ZipFile(staging) as archive:
        if archive.testzip():
            raise ValueError("Archive failed CRC")
    with staging.open("rb") as stream, (folder/(stamp+".sha256")).open("x") as manifest:
        manifest.write(digest(stream)+"  "+name.name+"\n")
        manifest.flush()
        os.fsync(manifest.fileno())
        os.fsync(stream.fileno())
    os.link(staging,name)
    staging.unlink()
    return name


def replicate(folder, remote, stamp):
    if not remote.is_mount() or remote.stat().st_dev == folder.stat().st_dev:
        raise OSError("Independent storage missing. Retrieve the local package now")
    for ext in (".zip", ".sha256"):
        copy_verified(folder/(stamp+ext), remote)


if __name__ == "__main__":
    os.umask(0o077)
    folder, stamp, revision, remote = sys.argv[1:]
    output = Path(folder).parent/"packages"
    package(output, stamp, revision, Path(folder))
    replicate(output, Path(remote), stamp)

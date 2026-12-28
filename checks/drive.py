"""Private drive.file transport. No sharing, listing or deletion operations."""
from datetime import datetime, timezone
import http.client
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from urllib.parse import urlencode, urlsplit

from checks import a2
from checks.a2_guard import protected, require
from checks.a2_archive import digest

API = "www.googleapis.com"
SCOPE = "https://www.googleapis.com/auth/drive.file"
MAX = 512 * 1024**2
CHUNK = 2 * 1024**2


def request(host, method, path, body=None, headers=None):
    conn = http.client.HTTPSConnection(host, timeout=12)
    try:
        conn.request(method, path, body, headers or {})
        res = conn.getresponse()
        data = res.read(CHUNK+1)
        require(len(data)<=CHUNK, "Oversize response")
        return res.status, res.headers, data
    finally:
        conn.close()


class Drive:
    def __init__(self, config):
        fields = {k:config[k] for k in ("client_id","client_secret","refresh_token")}
        status, _, data = request("oauth2.googleapis.com","POST","/token",
            urlencode(dict(fields,grant_type="refresh_token")),
            {"Content-Type":"application/x-www-form-urlencoded"})
        require(status==200, "Renew Drive consent")
        token = json.loads(data)
        require(token["scope"]==SCOPE and token["token_type"]=="Bearer", "Require only drive.file")
        self.headers = {"Authorization":"Bearer "+token["access_token"]}
        self.cap = config["free_bytes"]
        require(type(self.cap) is int and 0 < self.cap <= 10*1024**3, "Confirm independent free capacity")

    def call(self, method, path, body=None, **headers):
        return request(API,method,path,body,self.headers | headers)

    def get(self, path):
        status, _, data = self.call("GET","/drive/v3/"+path)
        require(status==200,"Drive unavailable")
        return json.loads(data)

    def quota(self, size):
        q = self.get("about?fields=storageQuota")["storageQuota"]
        require(0 <= int(q["usage"]) <= min(self.cap,int(q["limit"]))-size-MAX,
                "Reserve space for shutdown or suspend")

    def session(self, fid):
        code, headers, _ = self.call("POST","/upload/drive/v3/files?uploadType=resumable",
            json.dumps(dict(id=fid,name="AF-"+fid+".afb",mimeType="application/octet-stream")),
            **{"Content-Type":"application/json","X-Upload-Content-Type":"application/octet-stream"})
        require(code==200,"Cannot initiate upload")
        return headers["Location"]

    def verified(self, item):
        fid = item["id"]
        require(re.fullmatch("[a-zA-Z0-9_-]{1,200}",fid),"Bad Drive ID")
        status, _, data = self.call("GET","/drive/v3/files/"+fid+"?fields=id,size,sha256Checksum,trashed")
        if status==404:
            return False
        require(status==200,"Drive metadata unavailable")
        result = json.loads(data)
        require(result["id"]==fid and result["trashed"] is False and int(result["size"])==item["size"]
                and result["sha256Checksum"]==item["digest"], "Remote copy mismatch")
        return True

    def send(self, path, state, item):
        size = item["size"]
        if self.verified(item):
            return
        self.quota(size)
        if not item.get("session"):
            item["session"] = self.session(item["id"])
            a2.save(state,item)
        url = urlsplit(item["session"])
        require(url.scheme=="https" and url.netloc==API and url.path=="/upload/drive/v3/files"
                and url.query and not url.fragment,"Unexpected upload location")
        offset = None
        with path.open("rb") as stream:
            for _ in range(4+size//CHUNK):
                if offset is None:
                    body, span = b"", "*"
                else:
                    stream.seek(offset)
                    body = stream.read(CHUNK)
                    span = f"{offset}-{offset+len(body)-1}"
                status, headers, _ = self.call("PUT",url.path+"?"+url.query,body,
                    **{"Content-Range":f"bytes {span}/{size}","Content-Type":"application/octet-stream"})
                if status in (200,201):
                    require(self.verified(item),"Missing uploaded file")
                    return
                if status in (404,410):
                    item.pop("session")
                    a2.save(state,item)
                    raise ConnectionError("Session expired")
                require(status==308,"Drive refused upload")
                match = re.fullmatch(r"bytes=0-(\d+)",headers.get("Range",""))
                next_byte = int(match[1])+1 if match else 0
                require((offset is None or next_byte>offset) and next_byte<size,"Invalid resume offset")
                offset = next_byte
        raise TimeoutError("Upload stalled")

    def download(self, item, path):
        require(0<item["size"]<=MAX and self.verified(item),"Missing backup")
        with path.open("xb") as out:
            while out.tell()<item["size"]:
                start = out.tell()
                end = min(item["size"],start+CHUNK)-1
                code, _, data = self.call("GET","/drive/v3/files/"+item["id"]+"?alt=media",
                                           Range=f"bytes={start}-{end}")
                require(code in (200,206) and len(data)==end-start+1,"Incomplete backup")
                out.write(data)
        with path.open("rb") as stream:
            require(digest(stream)==item["digest"],"Download integrity failure")


def upload(api, folder, stamp, key):
    from vault import crypt
    require(re.fullmatch(r"\d{8}T\d{6}Z",stamp),"Invalid stamp")
    source, sealed, state = (folder/(stamp+ext) for ext in (".zip",".sealed",".drive"))
    with source.open("rb") as stream:
        original = digest(stream)
    if state.exists():
        item = protected(state)
        require(item["original"]==original,"Package changed")
        if "at" in item:
            require(api.verified(item),"Lost verified copy")
            return item
    else:
        require(len(list(folder.glob("*.drive")))<14 and source.stat().st_size+32<=MAX,"Retention or size limit")
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            temp = Path(tmp)/"sealed"
            crypt(source,temp,key,False)
            os.replace(temp,sealed)
        fid, = api.get("files/generateIds?count=1&space=drive")["ids"]
        with sealed.open("rb") as stream:
            item = dict(stamp=stamp,id=fid,size=sealed.stat().st_size,digest=digest(stream),original=original)
        a2.save(state,item)
    with sealed.open("rb") as stream:
        require(digest(stream)==item["digest"],"Damaged staging file")
    for attempt in range(3):
        try:
            api.send(sealed,state,item)
            break
        except (ConnectionError,TimeoutError,http.client.HTTPException):
            if attempt==2:
                raise
            time.sleep(1+attempt)
    item.pop("session",None)
    # Resuming an old transfer must never reset the age of the underlying snapshot.
    item["at"] = int(datetime.strptime(stamp,"%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).timestamp())
    a2.save(state,item)
    sealed.unlink()
    return item


def restore(api, item, output, key):
    from vault import crypt
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        blob, plain = Path(tmp)/"blob", Path(tmp)/"migration"
        api.download(item,blob)
        crypt(blob,plain,key,True)
        with plain.open("rb") as stream:
            require(digest(stream)==item["original"],"Wrong migration")
        os.link(plain,output)


def drill(api):
    """One authorized remote synthetic round trip, no enrollment, no live files."""
    from contextlib import closing
    import sqlite3
    from zipfile import ZipFile
    from checks import a2_archive, register_copy
    from integration import application
    from growth import engine
    import vault

    key = os.urandom(32)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        ledger, register = root/"test.db", root/"test.sqlite"
        with closing(application(ledger).db), closing(sqlite3.connect(register)) as db, db:
            engine.upgrade(db)
            db.execute("INSERT INTO consent VALUES('fixture','withdrawn','review')")
        vault.transfer(ledger,root/(stamp+".afb"),key)
        register_copy.transfer("backup",register,root/(stamp+".growth"),key)
        a2_archive.package(root,stamp,a2.run("git","rev-parse","HEAD"))
        receipt = upload(api,root,stamp,key)
        print("Synthetic file only. Retain its name for owner cleanup", "AF-"+receipt["id"]+".afb")
        restore(api,receipt,root/"restored.zip",key)
        with ZipFile(root/"restored.zip") as archive:
            for ext in (".afb",".growth"):
                archive.extract("encrypted/"+stamp+ext,root)
        vault.verify(root/"encrypted"/(stamp+".afb"),key)
        register_copy.transfer("restore",root/"copy",root/"encrypted"/(stamp+".growth"),key)
        with closing(sqlite3.connect(root/"copy")) as db:
            require(db.execute("SELECT state FROM consent").fetchall()==[("withdrawn",)],"Consent lost")
        print("Synthetic ledger and withdrawal restored")


def main(action,*args):
    os.umask(0o077)
    api = Drive(protected(a2.ETC/"drive.json"))
    if action=="drill" and args==("AUTHORIZED-SYNTHETIC-COPY",):
        return drill(api)
    if action=="check":
        return api.quota(MAX)
    if action=="verify":
        latest = protected(a2.BASE/"drive-latest.json")
        require(api.verified(latest),"Remote backup missing")
        api.quota(MAX)
        return
    key = bytes.fromhex((a2.ETC/"backup.key").read_text().strip())
    if action=="restore":
        receipt, output = map(Path,args)
        return restore(api,protected(receipt),output,key)
    require(action=="upload","Expected check, upload or restore")
    stamp, = args
    item = upload(api,a2.BASE/"packages",stamp,key)
    latest = a2.BASE/"drive-latest.json"
    if not latest.exists() or protected(latest)["stamp"]<stamp:
        a2.save(latest,item)


if __name__=="__main__":
    try:
        main(*sys.argv[1:])
    except Exception as exc:
        sys.exit("Drive operation failed. "+type(exc).__name__)

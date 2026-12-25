"""Read-only client for a separate monitor on a trusted host. No scheduler."""
import argparse
import http.client
import json
import os
import stat
import ssl
import time


def backup_overdue(path, max_age):
    """Check envelope and freshness only. Never give the monitor a decryption key."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as source:
            info = os.fstat(fd)
            return (not stat.S_ISREG(info.st_mode) or info.st_size <= 32
                    or not 0 <= time.time()-info.st_mtime <= max_age
                    or source.read(4) != b"AFB1")
    except OSError:
        return True


def probe(host, port, ca, cert, key, backup=None, max_age=86400):
    ctx = ssl.create_default_context(cafile=ca)
    ctx.load_cert_chain(cert,key)
    conn = http.client.HTTPSConnection(host,port,context=ctx,timeout=8)
    try:
        conn.request("GET","/monitor")
        response = conn.getresponse()
        if response.status not in (200,503):
            raise ValueError("Unexpected status")
        data = json.loads(response.read(4097))
        expected = {"worker_missing","failed","urgent","stale_claims","overdue_retries",
                    "denial_burst","low_disk","paused","payment_review","test_window_closed"}
        alerts = data["alerts"]
        if (set(alerts)!=expected or any(type(v) not in (int,bool) or v<0 for v in alerts.values())
                or type(data["queued"]) is not int or data["ok"] is not (response.status==200)
                or data["ok"] is any(alerts.values())):
            raise ValueError("Unexpected response")
        if backup:
            alerts["backup_overdue"] = backup_overdue(backup,max_age)
        return {"ok":not any(alerts.values()), "alerts":alerts, "queued":data["queued"]}
    finally:
        conn.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("host","ca","cert","key"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--port",type=int,default=9443)
    parser.add_argument("--backup")
    parser.add_argument("--max-age",type=int,default=86400)
    try:
        result=probe(**vars(parser.parse_args()))
    except (OSError,ValueError,KeyError,TypeError,http.client.HTTPException):
        print('{"ok":false,"error":"probe failed"}')
        raise SystemExit(2)
    print(json.dumps(result))
    raise SystemExit(0 if result["ok"] else 1)

"""Linux-only, bounded commercial export. No network or credentials in the child."""
import ctypes
import errno
import io
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile


def restrict():
    for kind, maximum in ((resource.RLIMIT_CPU, 115), (resource.RLIMIT_AS, 8*1024**3),
                          (resource.RLIMIT_FSIZE, 32*1024**2), (resource.RLIMIT_NOFILE, 256),
                          (resource.RLIMIT_CORE, 0)):
        resource.setrlimit(kind, (maximum, maximum))
    # Allow only local Unix sockets, including LibreOffice's own IPC.
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = ctypes.c_void_p
    ctx = ctypes.c_void_p(lib.seccomp_init(0x7fff0000))
    if not ctx:
        raise RuntimeError("seccomp unavailable")

    class Compare(ctypes.Structure):
        _fields_ = [("arg", ctypes.c_uint), ("op", ctypes.c_int),
                    ("a", ctypes.c_uint64), ("b", ctypes.c_uint64)]

    for name in (b"socket", b"socketpair", b"io_uring_setup"):
        number = lib.seccomp_syscall_resolve_name(name)
        count = int(name != b"io_uring_setup")
        family_not_unix = Compare(0, 1, 1, 0)
        if number < 0 or lib.seccomp_rule_add_array(ctx, 0x50000 | errno.EPERM, number,
                                                  count, ctypes.byref(family_not_unix)):
            raise RuntimeError("Cannot configure offline filter")
    if lib.seccomp_load(ctx):
        raise RuntimeError("Cannot enforce offline filter")
    lib.seccomp_release(ctx)


def child():
    restrict()
    from production.exports import package
    job, order, fields = json.load(sys.stdin)
    bindings = {(order["id"], order["customer_id"], order["offer_id"]): fields} if fields else {}
    sys.stdout.buffer.write(package(job, order, bindings))


# Only pinned, identical-for-all-buyers ZIP bytes. Never retain orders or service data.
_workbooks = {}


def run(job, order, fields, fmt, renew, timeout=300):
    import artifacts
    if not 1 <= timeout <= 360:
        raise ValueError("Invalid export timeout")
    from production import portfolio
    sku = order["offer_id"]
    if sku in portfolio.PRODUCTS:
        if fields is not None or fmt != "zip":
            raise ValueError("Unexpected workbook selection")
        portfolio.validate_order(job, order, {})
        if sku in _workbooks:
            data = _workbooks[sku]
            portfolio.verify(sku, data)
            renew()
            return data
    with tempfile.TemporaryDirectory() as folder:
        env = dict(PATH=os.environ["PATH"], HOME=folder, TMPDIR=folder,
                   LC_ALL="C.UTF-8", MALLOC_ARENA_MAX="2", SAL_MAX_CONCURRENCY="2", PYTHONDONTWRITEBYTECODE="1")
        if "NGN_PRICES_FILE" in os.environ:
            env["NGN_PRICES_FILE"] = str(Path(os.environ["NGN_PRICES_FILE"]).resolve())
        # Include installed library directories for site-local dependencies.
        env["PYTHONPATH"] = os.pathsep.join(p for p in sys.path if p and os.path.isabs(p))
        deadline = time.monotonic()+timeout
        with tempfile.TemporaryFile(dir=folder) as out:
            proc = subprocess.Popen([sys.executable, str(Path(__file__).resolve())],
                                    stdin=subprocess.PIPE, stdout=out, stderr=subprocess.DEVNULL,
                                    cwd=folder, env=env, start_new_session=True)
            try:
                payload = json.dumps([job, order, fields]).encode()
                while True:
                    remaining = deadline-time.monotonic()
                    if remaining <= 0:
                        raise TimeoutError("Conversion expired")
                    try:
                        proc.communicate(payload, timeout=min(4, remaining))
                        break
                    except subprocess.TimeoutExpired:
                        payload = None
                        renew()
                if proc.returncode:
                    raise ValueError("Offline conversion failed")
                renew()
                out.seek(0)
                data = out.read(artifacts.LIMIT+1)
            finally:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
    artifacts.validate("zip", data)
    if sku in portfolio.PRODUCTS:
        portfolio.verify(sku, data)
        _workbooks[sku] = data
        return data
    from production import make_production
    bindings = {(order["id"], order["customer_id"], order["offer_id"]): fields} if fields else {}
    _, original = make_production(bindings)(job,order)
    with ZipFile(io.BytesIO(data)) as z:
        sheet = order["offer_id"] in ("pricing-v1","planner-v1")
        names = (["Planner.fods","Planner.xlsx","Planner.pdf"] if sheet else
                 ["Document.fodt","Document.docx","Document.pdf"])
        if z.namelist() != names+["Start here.txt"] or z.read(names[0]) != original:
            raise ValueError("Converted bundle does not match paid order")
        if fmt == "zip":
            return data
        name, = [n for n in z.namelist() if n.endswith("."+fmt)]
        return z.read(name)


if __name__ == "__main__":
    child()

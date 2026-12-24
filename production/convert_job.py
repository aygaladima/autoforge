"""Private Linux subprocess for one validated job. Input and output use pipes."""
import json
import resource
import subprocess
import sys

from .exports import package


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CPU, (70, 75))
    resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    version = subprocess.check_output(["soffice", "--version"], timeout=10, text=True)
    if version.split()[:2] != ["LibreOffice", "26.8.3.1"]:
        raise ValueError("Unreviewed LibreOffice version")
    job, order, fields = json.loads(sys.stdin.buffer.read(16384))
    bindings = {(order["id"], order["customer_id"], order["offer_id"]): fields}
    sys.stdout.buffer.write(package(job, order, bindings))

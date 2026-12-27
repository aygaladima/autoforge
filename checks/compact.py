"""Validate the disposable compact profile. Never provision resources or relax limits."""
import os
import platform
import subprocess
import sys

if __package__:
    from . import preflight
else:
    import preflight


def validate(services):
    preflight.check_profile(services)
    for role, (cpu, mib) in {"api":(.2,768),"worker":(.6,2048),"edge":(.1,192)}.items():
        service = services[role]
        if (float(service["cpus"]) != cpu or int(service["mem_limit"]) != mib*2**20
                or int(service["memswap_limit"]) != mib*2**20
                or service["pull_policy"] != "never" or service["pids_limit"] != 128):
            raise ValueError("Compact resource limits changed for "+role)


def main():
    if preflight.offline() or os.getenv("AUTOFORGE_A1","0") != "0":
        raise ValueError("Do not combine deployment profiles")
    services = preflight.docker("compose","-f","compose.private.yaml","-f","deploy/compact.yaml",
                                "config","--format","json")["services"]
    validate(services)
    machine = {"aarch64":"arm64","x86_64":"amd64"}[platform.machine()]
    for service in services.values():
        image, = preflight.docker("image","inspect",service["image"])
        if image["Os"] != "linux" or image["Architecture"] != machine:
            raise ValueError("Native Linux images required")
    print(preflight.check_images(preflight.inventory(preflight.ROOT)),flush=True)
    # Measure effective kernel limits before processing fixtures. Rootless engines may
    # accept the flags without enforcing them. In that case this command must fail.
    subprocess.run(["docker","run","--rm","--pull=never","--network","none","--read-only",
        "--cap-drop","ALL","--security-opt","no-new-privileges","--pids-limit","128",
        "--cpus=.60","--memory=2g","--memory-swap=2g","--tmpfs","/tmp:rw,noexec,nosuid,nodev,size=256m",
        "-e","HOME=/tmp","--mount",f"type=bind,readonly,src={preflight.ROOT}/checks,dst=/app/checks",
        services["worker"]["image"],"python","-m","checks.portfolio","--compact"],check=True)
    subprocess.run([sys.executable,"checks/private.py"],cwd=preflight.ROOT,check=True,
                   env=dict(os.environ,AUTOFORGE_COMPACT="1"))


if __name__ == "__main__":
    main()

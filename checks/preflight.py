"""Check a reviewed private release before startup. No remote pulls or real keys."""
import hashlib
import json
import os
import platform
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
IMAGES = {"api":"autoforge-sandbox:local", "worker":"autoforge-worker:local"}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def offline():
    mode = os.environ.get("AUTOFORGE_OFFLINE","0")
    require(mode in ("0","1"), "Invalid offline mode")
    return mode=="1"


def check_profile(services):
    require(set(services) == {"api","worker","edge"}, "Unexpected services")
    api, worker, edge = (services[name] for name in ("api","worker","edge"))
    for name, service in services.items():
        require(service.get("read_only") and "ALL" in service.get("cap_drop", [])
                and not service.get("privileged") and service.get("network_mode") != "host"
                and "no-new-privileges:true" in service.get("security_opt", [])
                and service.get("healthcheck",{}).get("test") and not service["healthcheck"].get("disable"),
                "Private safeguards missing on "+name)
    for name, tag in IMAGES.items():
        if offline():
            tag = tag.replace(":local",":1.0.0-rc1")
        service = services[name]
        mounts = service.get("volumes", [])
        require(service["image"] == tag and not service.get("ports") and not service.get("entrypoint")
                and len(mounts) == 1 and mounts[0]["type"] == "volume"
                and mounts[0]["source"] == "state" and mounts[0]["target"] == "/data",
                "Unexpected application mount, port or image")
        require("DB" not in service.get("environment", {}), "Check the base profile before recovery overrides")
        require(not any(k.startswith(("PAYSTACK", "NGN", "STRIPE")) for k in service.get("environment",{})),
                "Remove payment overlays")
    require(api["command"] == ["python","app.py","private"] and api["environment"]["TRUST_EDGE"] == "1"
            and [s["source"] for s in api["secrets"]] == ["mfa"], "Expected private API with MFA only")
    require(worker.get("network_mode") == "none" and not worker.get("secrets") and not worker.get("command"),
            "Expected isolated worker")
    ports = [(p.get("host_ip"),str(p["published"]),str(p["target"])) for p in edge["ports"]]
    require(len(ports)==2 and set(ports)=={("127.0.0.1",p,p) for p in ("8443","9443")},
            "Expected loopback HTTPS only")


def inventory(root):
    files = list(root.glob("*.py"))
    arch = "arm64" if platform.machine() in ("aarch64", "arm64") else "amd64"
    files += [root/name for name in ("storage.sql",f"requirements-linux-{arch}.lock",
                                     "checks/exports.py","deploy/nginx.conf")]
    for folder in ("contracts","growth","production","ui"):
        files.extend(p for p in (root/folder).rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    require(not any(p.is_symlink() for p in files), "Use a clean source directory")
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def docker(*args):
    return json.loads(subprocess.check_output(["docker",*args], cwd=ROOT, timeout=180,
                      env=dict(os.environ, FORGE_SECRETS="/private-placeholder"),stderr=subprocess.PIPE))


def check_images(expected):
    ids = {}
    for role, tag in IMAGES.items():
        if offline():
            tag=tag.replace(":local",":1.0.0-rc1")
        image, = docker("image","inspect",tag)
        config = image["Config"]
        require(config["User"]=="10001" and not config.get("Entrypoint")
                and "DB=/data/state.db" in config["Env"]
                and not any(k.startswith(("PAYSTACK","NGN","STRIPE")) for k in config["Env"]),
                "Unexpected runtime configuration for "+role)
        if role == "worker":
            require(config["Cmd"] == ["python","app.py","worker"], "Wrong worker command")
        ids[role] = image["Id"]
        actual = docker("run","--rm","--pull=never","--network","none","--read-only","--cap-drop","ALL",
                        "--security-opt","no-new-privileges","--entrypoint","python",image["Id"],"-I","-S","-c",
                        """import hashlib,json,pathlib
root = pathlib.Path('/app')
print(json.dumps({str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in root.rglob('*') if p.is_file()}))""")
        require(actual == expected, "Rebuild both images from this release. Mismatch in "+role)
    return ids


def main():
    overrides = ["-f","deploy/offline.yaml"] if offline() else []
    if os.getenv("AUTOFORGE_A1") == "1":
        require(not offline(), "AMD64 offline images cannot run on A1")
        overrides = ["-f","deploy/a1.yaml"]
    profile = docker("compose","-f","compose.private.yaml",*overrides,"config","--format","json")
    if os.getenv("AUTOFORGE_A1") == "1":
        require(platform.machine() == "aarch64", "Expected Linux A1 host")
        for role, service in profile["services"].items():
            image, = docker("image","inspect",service["image"])
            require(image["Architecture"]=="arm64" and image["Os"]=="linux"
                    and service["pull_policy"]=="never", "Expected local ARM64 image")
            cpu, memory = {"api":(.55,1024),"edge":(.15,192),"worker":(1.1,3072)}[role]
            require(float(service["cpus"]) == cpu and int(service["mem_limit"]) == memory*1048576,
                    "Unexpected A1 resource envelope")
    if offline():
        services = profile["services"]
        require(services["edge"]["image"]=="autoforge-edge:1.0.0-rc1"
                and all(s.get("pull_policy")=="never" for s in services.values()),"Offline pulls forbidden")
        manifest = json.loads((ROOT.parent/"offline/images.json").read_text())
        for role, service in services.items():
            image, = docker("image","inspect",service["image"])
            require(image["Id"]==manifest[role] and image["Architecture"]=="amd64"
                    and image["Os"]=="linux", "Wrong offline image "+role)
    check_profile(profile["services"])
    expected = inventory(ROOT)
    print(json.dumps(dict(verified_files=len(expected), images=check_images(expected),
                          profile="private", payments="disabled"), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (KeyError,TypeError,OSError,subprocess.SubprocessError,json.JSONDecodeError):
        sys.exit("Preflight unavailable. Check Docker, Compose, source files and both local images.")
    except ValueError as error:
        sys.exit(str(error))

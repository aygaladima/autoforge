"""Read-only OCI Cloud Shell inventory. No resource creation or billing approval."""
import json
import os
import subprocess
import sys

SHAPE = "VM.Standard.A1.Flex"


def query(*args):
    result = subprocess.run(["oci", *args, "--output", "json"], capture_output=True,
                            text=True, check=True, timeout=60)
    return json.loads(result.stdout)["data"]


def review(tenancy, region, read=query):
    if not tenancy.startswith("ocid1.tenancy.") or not region:
        raise ValueError("Use OCI Cloud Shell in your home region")
    regions = read("iam","region-subscription","list","--tenancy-id",tenancy)
    home, = [r["region-name"] for r in regions if r["is-home-region"] is True]
    report = dict(home_region=home, selected_region=region, shape=SHAPE,
                  target=dict(ocpus=2,ram_gb=12,boot_gb=50),
                  approval=False, checks=[], manual_checks=[
                      "Always Free eligibility and remaining monthly hours",
                      "Boot storage, backup, networking and egress allowances",
                      "Actual host capacity, private route and zero recurring cost"])
    if home != region:
        report["blocker"] = "Switch Cloud Shell to home region"
        return report
    scope = ["--compartment-id",tenancy,"--region",home]
    domains = read("iam","availability-domain","list",*scope)
    for index, domain in enumerate(domains,1):
        ad = ["--availability-domain",domain["name"]]
        shapes = read("compute","shape","list",*scope,*ad,"--all")
        item = dict(domain_index=index,listed=any(row["shape"] == SHAPE for row in shapes))
        report["checks"].append(item)
        if not item["listed"]:
            continue
        for key, name in (("ocpus","standard-a1-core-count"),("ram_gb","standard-a1-memory-count")):
            try:
                data = read("limits","resource-availability","get",*scope,*ad,
                            "--service-name","compute","--limit-name",name)
                item[key] = data.get("available")
            except (subprocess.SubprocessError,ValueError,KeyError):
                item[key] = None
        item["quota_sufficient"] = all(type(item[k]) in (int,float) and item[k]>=n
                                        for k,n in (("ocpus",2),("ram_gb",12)))
    if not any(row.get("quota_sufficient") for row in report["checks"]):
        report["blocker"] = "Insufficient or unknown quota. Check Limits, Quotas and Usage."
    return report


if __name__ == "__main__":
    try:
        report = review(os.environ["OCI_TENANCY"],os.environ["OCI_REGION"])
    except (OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
        sys.exit("Unavailable. Check OCI_TENANCY, OCI_REGION and read permissions in Cloud Shell.")
    print(json.dumps(report,indent=2))
    sys.exit(1 if "blocker" in report else 0)

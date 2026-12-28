#!/bin/bash
# Oracle Cloud Shell. Read-only and unfiltered within supplied compartments.
set -euo pipefail
umask 077
read -r -p 'Existing Frankfurt A2 instance OCID: ' ID
[[ "$ID" =~ ^ocid1\.instance\.oc1\.eu-frankfurt-1\.[a-z0-9]+$ ]]
read -r -a compartments -p 'All authorized compartment OCIDs including root, space separated: '
(( ${#compartments[@]} > 0 ))
dir=$(mktemp -d)
echo "Private evidence in $dir"
oci compute instance get --instance-id "$ID" --region eu-frankfurt-1 --output json > "$dir/instance.json"
i=0
for comp in "${compartments[@]}"; do
    i=$((i+1))
    oci resource-scheduler schedule list --compartment-id "$comp" --region eu-frankfurt-1 --all --output json > "$dir/list-$i.json"
done
python3 - "$dir" "$ID" <<'PY'
import json,sys,pathlib
root=pathlib.Path(sys.argv[1])
instance=json.loads((root/"instance.json").read_text())["data"]
print(instance["display-name"],instance["shape"],instance["availability-domain"],instance["lifecycle-state"])
for page in root.glob("list-*.json"):
    data=json.loads(page.read_text())["data"]
    for row in data["items"] if isinstance(data,dict) else data:
        if row["lifecycle-state"]=="ACTIVE":
            ids=[r["id"] for r in row.get("resources") or []]
            print(row["id"],row["display-name"],row["action"],row["time-next-run"],
                  "targets",len(ids),"exact",ids==[sys.argv[2]],"filters",bool(row["resource-filters"]))
PY

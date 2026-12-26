#!/usr/bin/env bash
# Convert trusted generated files only, with a local reviewed worker image.
set -euo pipefail
mkdir "$2"
tar -C "$1" -cf - --mode=a+rX . |
    docker run --pull=never --rm -i --network none --cap-drop ALL --read-only \
        --security-opt no-new-privileges --cpus 1.1 --pids-limit 128 --memory 3g \
        --tmpfs /tmp:rw,noexec,nosuid,nodev,size=256m -e HOME=/tmp autoforge-worker:local sh -ec '
        soffice --version | grep -F "LibreOffice 26.8.3.1 " >&2
        mkdir /tmp/src /tmp/out
        tar -xf - -C /tmp/src
        soffice -env:UserInstallation=file:///tmp/profile --headless --convert-to xlsx --outdir /tmp/out /tmp/src/*.xlsx >&2
        soffice -env:UserInstallation=file:///tmp/profile --headless --convert-to pdf --outdir /tmp/out /tmp/out/*.xlsx >&2
        tar -C /tmp/out -cf - .
    ' | tar -C "$2" -xf -

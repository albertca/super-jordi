#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# DOSBox maps the Unix write bit to the DOS read-only attribute. The original
# archive files are read-only, and Super Jordi can fail at startup with error 5.
for f in sjordi.exe *.ACG *.VOC; do
    [ -e "$f" ] || continue
    chmod u+w "$f"
done

if command -v dosbox-staging >/dev/null 2>&1; then
    exec dosbox-staging -conf sjordi_dosbox.conf
elif command -v dosbox-x >/dev/null 2>&1; then
    exec dosbox-x -conf sjordi_dosbox.conf
elif command -v dosbox >/dev/null 2>&1; then
    exec dosbox -conf sjordi_dosbox.conf
else
    echo "No he trobat DOSBox instal.lat."
    echo "Instal.la preferiblement dosbox-staging, o be dosbox-x/dosbox."
    exit 1
fi

#!/usr/bin/env bash
# Fetches the current Raspberry Pi OS Lite (64-bit) into image/ and checks it, for flash-card.sh.
#
#   setup/get-image.sh        about 550 MB; run it again any time for a newer one
#
# Name, size and checksum come from the list the official Raspberry Pi Imager uses.
set -euo pipefail
ROOT=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
LIST=${LIST:-https://downloads.raspberrypi.com/os_list_imagingutility_v4.json}
mkdir -p "$ROOT/image"; cd "$ROOT/image"

IFS=$'\t' read -r url bytes sum < <(curl -fsSL "$LIST" | python3 -I -c '
import json, sys
def flat(items):
    for item in items:
        yield from flat(item["subitems"]) if "subitems" in item else [item]
for item in flat(json.load(sys.stdin)["os_list"]):
    if "raspios_lite_arm64" in item.get("url", ""):
        print(item["url"], item["extract_size"], item["extract_sha256"], sep="\t")
        break') || { echo "Stopped: could not find the image in $LIST" >&2; exit 1; }
[[ $url =~ ^(https|file)://.*\.img\.xz$ && $bytes =~ ^[0-9]+$ && $sum =~ ^[0-9a-f]{64}$ ]] || { echo "Stopped: the list looks different from before." >&2; exit 1; }

name=${url##*/}
if [ ! -f "$name" ]; then
    echo "Fetching $name"
    curl -fL --progress-bar -o "$name.part" "$url"
    mv "$name.part" "$name"
fi
echo "Checking it..."
[ "$(xzcat "$name" | sha256sum | cut -d' ' -f1)" = "$sum" ] || { rm -f "$name"; echo "Stopped: it did not arrive whole, so it was thrown away. Run this again." >&2; exit 1; }
printf 'IMAGE="%s"\nIMAGE_BYTES=%s\nIMAGE_SHA256=%s\n' "$name" "$bytes" "$sum" > current
echo "Ready: image/$name"

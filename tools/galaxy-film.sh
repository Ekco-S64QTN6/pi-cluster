#!/usr/bin/env bash
# Two galaxies pass each other: computed by the cluster, put together here with a glow and short trails.
#
#   tools/galaxy-film.sh [stars] [pictures]      4000 and 520 take three boards 17 minutes
#
# Needs ffmpeg on this computer. The film lands in out/galaxies.mp4.
set -euo pipefail
stars=${1:-4000} frames=${2:-520}
[[ $stars =~ ^[0-9]+$ && $frames =~ ^[0-9]+$ ]] || { echo "Stars and frames are whole numbers." >&2; exit 1; }
cd "$(dirname "$(readlink -f "$0")")/.."
folder="film-$stars-$frames"
[ -n "${FRAMES_READY:-}" ] || ./cluster run galaxies.py "$stars" "$frames" "$folder"
[ "$(find "out/$folder" -name '*.png' | wc -l)" = "$frames" ] || { echo "Stopped: not all pictures are there." >&2; exit 1; }
out=$PWD/out/galaxies.mp4
work=$(mktemp -d); trap 'rm -rf -- "$work"' EXIT
nice ffmpeg -v error -y -framerate 24 -i "out/$folder/%04d.png" -filter_complex "
format=gbrp,scale=1920:1080:flags=lanczos,lagfun=decay=0.80,split=3[a][b][c];
[a]gblur=sigma=0.9,colorlevels=rimax=0.60:gimax=0.60:bimax=0.60[s];
[b]gblur=sigma=7,colorlevels=rimax=0.30:gimax=0.30:bimax=0.30[g];
[c]gblur=sigma=28,colorlevels=rimax=0.20:gimax=0.20:bimax=0.20[h];
[s][g]blend=all_mode=screen[x];[x][h]blend=all_mode=screen:all_opacity=0.6,format=yuv420p" \
    -c:v libx264 -threads 4 -preset medium -crf 17 -movflags +faststart "$work/film.mp4"
mv "$work/film.mp4" "$out"
echo "$out"

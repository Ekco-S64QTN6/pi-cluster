#!/usr/bin/env bash
# Full load on a board, with its sums checked, and its heat written down every 10 seconds. It runs ON THE
# BOARD, by itself: your computer may be off meanwhile. `./cluster burn-in` starts it, `./cluster burn-in result` reads it.
set -euo pipefail
command -v vcgencmd > /dev/null || { echo "Stopped: '$(uname -n)' doesn't look like a Raspberry Pi." >&2; exit 1; }
if systemctl is-active -q burn-in; then echo "$(uname -n): already running"; exit 0; fi
cat > ~/.burn-in-run <<'RUN'
#!/bin/bash
log=$HOME/burn-in.txt; top=0
echo "started $(date '+%F %T')" > "$log"
stress-ng --cpu "$(nproc)" --verify --temp-path /tmp --timeout "$1" > /tmp/burn-in.stress 2>&1 & job=$!
while kill -0 $job 2> /dev/null; do
    t=$(vcgencmd measure_temp | tr -dc 0-9.); top=$(printf '%s\n%s\n' "$t" "$top" | sort -g | tail -1)
    echo "$(date +%T) $t C, $(vcgencmd get_throttled), $(vcgencmd measure_clock arm | awk -F= '{ printf "%.0f MHz", $2 / 1e6 }')" >> "$log"
    sleep 10
done
wait $job && sums="every sum right" || sums="SOMETHING WENT WRONG: $(tail -1 /tmp/burn-in.stress)"
echo "finished $(date '+%F %T'): hottest $top C, $(vcgencmd get_throttled) (0x0 is perfect), $sums" >> "$log"
RUN
chmod +x ~/.burn-in-run
sudo systemd-run -q --unit=burn-in --collect -p User="$USER" -p Nice=5 -E HOME="$HOME" "$HOME/.burn-in-run" "${1:-1h}"
echo "$(uname -n): started, for ${1:-1h}"

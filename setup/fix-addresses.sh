#!/usr/bin/env bash
# For a cluster behind this computer (NetworkManager's "shared" connection, see docs/setup.md): gives every
# board that has turned up the address cluster.conf has for it, and lets this computer call it by name.
#
#   sudo setup/fix-addresses.sh        again after each new board; boards already done stay as they are
#
# A board takes its address when it next asks: at its next start, or within half an hour.
set -euo pipefail
# shellcheck source=setup/common.sh
. "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/common.sh"

LEASES=${LEASES:-/var/lib/NetworkManager/dnsmasq-$PORT.leases}
FIXED=${FIXED:-/etc/NetworkManager/dnsmasq-shared.d/pi-cluster.conf}
HOSTS=${HOSTS:-/etc/hosts}
[ -r "$LEASES" ] || stop "can't read $LEASES. Run this with sudo, with a board switched on."

declare -A hardware=()
# The boards done before, then those that hold an address now: a name seen again with other hardware
# is a swapped board, and the newer one counts.
if [ -f "$FIXED" ]; then
    while IFS=, read -r mac _ name; do hardware[$name]=$mac; done < <(sed -n 's/^dhcp-host=//p' "$FIXED")
fi
while read -r _ mac _ name _; do hardware[$name]=$mac; done < "$LEASES"

fixed="" names="" shown=""
for i in "${!boards[@]}"; do
    name=${boards[i]} mac=${hardware[${boards[i]}]:-}
    [[ $mac =~ ^[0-9a-f:]{17}$ ]] || continue
    fixed+="dhcp-host=$mac,${addresses[i]},$name"$'\n'
    names+="${addresses[i]} $name ${nicknames[i]:-}"; names="${names% }"$'\n'
    shown+="  $name  ${addresses[i]}  ($mac)"$'\n'
done
[ -n "$fixed" ] || stop "none of ${boards[*]} has an address yet."

mkdir -p "$(dirname "$FIXED")"
printf '# written by fix-addresses.sh\n%s' "$fixed" > "$FIXED.new"
mv "$FIXED.new" "$FIXED"

# Only the lines between the two marks are ever changed. Written in place, so the file keeps its owner and rights.
[ -f "$HOSTS.bak-pi" ] || cp -p "$HOSTS" "$HOSTS.bak-pi"
rest=$(sed '/^# pi cluster: begin$/,/^# pi cluster: end$/d' "$HOSTS")
printf '%s\n# pi cluster: begin\n%s# pi cluster: end\n' "$rest" "$names" > "$HOSTS.new-pi"
cat "$HOSTS.new-pi" > "$HOSTS"; rm "$HOSTS.new-pi"

printf 'Fixed addresses:\n%s' "$shown"
[ "$FIXED" != /etc/NetworkManager/dnsmasq-shared.d/pi-cluster.conf ] || nmcli connection up pi-cluster > /dev/null
while read -r _ _ now name _; do
    if i=$(place_of "$name") && [ "$now" != "${addresses[i]}" ]; then
        echo "$name is still at $now. To move it right away:  ssh $LOGIN@$now sudo reboot"
    fi
done < "$LEASES"

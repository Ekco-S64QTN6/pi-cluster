# shellcheck shell=bash disable=SC2034,SC2153
# Read by the scripts beside it: finds cluster.conf and turns its lists into arrays.
stop() { echo "Stopped: $*" >&2; exit 1; }

ROOT=${ROOT:-$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)}
CONF_FILE=${CLUSTER_CONF:-$ROOT/cluster.conf}
[ -r "$CONF_FILE" ] || stop "no $CONF_FILE yet. Make one: cp cluster.example.conf cluster.conf, then change what differs."
# shellcheck source=/dev/null
. "$CONF_FILE"
read -ra boards <<< "$BOARDS"; read -ra addresses <<< "$ADDRESSES"; read -ra nicknames <<< "${NICKNAMES:-}"
[ ${#boards[@]} = ${#addresses[@]} ] || stop "cluster.conf names ${#boards[@]} boards and ${#addresses[@]} addresses."
[ ${#nicknames[@]} = 0 ] || [ ${#nicknames[@]} = ${#boards[@]} ] || stop "cluster.conf has ${#nicknames[@]} nicknames for ${#boards[@]} boards."

# A name or a nickname -> the board's place in the lists; fails when there is no such board.
place_of() {
    local i
    for i in "${!boards[@]}"; do
        if [ "$1" = "${boards[i]}" ] || [ "$1" = "${nicknames[i]:-}" ]; then echo "$i"; return 0; fi
    done
    return 1
}

# With sudo, "~" is still the home of whoever typed the command.
own_home() { getent passwd "${SUDO_USER:-$(id -un)}" | cut -d: -f6; }

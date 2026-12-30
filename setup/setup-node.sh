#!/usr/bin/env bash
# Everything a board needs after its first start. It runs ON THE BOARD, and `./cluster setup` sends it there
# with cluster.conf in front of it. Safe to run again.
#
#   every board   updates, a load test (stress-ng), and tmux
#   workers       MPI, NumPy and the shared folder, and each other's names
#   the head      shares that folder, and may sign in to the other workers to start their part of a job
#   the others    nothing more: a board left out of WORKERS is for breaking things
#
# Raspberry Pi OS itself already restarts a board that hangs, and keeps its logs in memory, which spares the card.
set -euo pipefail
# shellcheck disable=SC2153
: "${BOARDS:?run this with ./cluster setup, which sends cluster.conf along}" "${ADDRESSES:?}" "${WORKERS:?}"
read -ra boards <<< "$BOARDS"; read -ra addresses <<< "$ADDRESSES"; read -ra nicknames <<< "${NICKNAMES:-}"; read -ra workers <<< "$WORKERS"
read -ra extra <<< "${EXTRA_PACKAGES:-}"

me=$(uname -n)
[[ " $BOARDS " == *" $me "* ]] || { echo "Stopped: this is '$me', which cluster.conf does not name." >&2; exit 1; }
[ "$(id -u)" = 0 ] || { echo "Stopped: this needs sudo." >&2; exit 1; }
home=$(getent passwd "$LOGIN" | cut -d: -f6)
[ -n "$home" ] || { echo "Stopped: there is no account '$LOGIN' here." >&2; exit 1; }
head=${workers[0]:-}
role=apart; [[ " $WORKERS " != *" $me "* ]] || role=worker; [ "$me" != "$head" ] || role="head"

address_of() { local i; for i in "${!boards[@]}"; do [ "${boards[i]}" != "$1" ] || echo "${addresses[i]}"; done; }
nickname_of() { local i; for i in "${!boards[@]}"; do [ "${boards[i]}" != "$1" ] || echo "${nicknames[i]:-}"; done; }

export DEBIAN_FRONTEND=noninteractive
want=(stress-ng tmux)
[ $role = apart ] || want+=(openmpi-bin libopenmpi-dev python3-mpi4py python3-numpy libopenblas0-serial "${extra[@]}")
[ $role != head ] || want+=(nfs-kernel-server)
[ $role != worker ] || want+=(nfs-common)

if [ "${SKIP_UPDATE:-}" != 1 ]; then
    apt-get update -q
    apt-get -y -q full-upgrade < /dev/null
fi
missing=()
for p in "${want[@]}"; do [[ $(dpkg-query -W -f '${Status}' "$p" 2> /dev/null) == *"ok installed"* ]] || missing+=("$p"); done
[ ${#missing[@]} = 0 ] || apt-get -y -q install "${missing[@]}" < /dev/null

# The workers know each other by name with your computer off, too. /etc/hosts is made anew from this
# template at every start.
if [ $role != apart ]; then
    for f in /etc/hosts /etc/cloud/templates/hosts.debian.tmpl; do
        [ -e "$f" ] || continue
        for w in "${workers[@]}"; do
            line="$(address_of "$w") $w $(nickname_of "$w")"; line=${line% }
            [ "$w" = "$me" ] || grep -qxF "$line" "$f" || { sed -i -E "/^[0-9.]+ $w( |\$)/d" "$f"; echo "$line" >> "$f"; }
        done
    done
fi

if [ $role = head ]; then
    install -d -o "$LOGIN" -g "$LOGIN" "$SHARED"
    install -d /etc/exports.d
    share=$SHARED slots=""
    for w in "${workers[@]}"; do
        [ "$w" = "$me" ] || share+=" $(address_of "$w")(rw,sync,no_subtree_check)"
        slots+="$w slots=$CORES"$'\n'
    done
    echo "$share" > /etc/exports.d/cluster.exports
    systemctl enable -q --now nfs-server
    exportfs -ra
    printf '%s' "$slots" > "$SHARED/boards"                          # for mpirun --hostfile
    chown "$LOGIN:$LOGIN" "$SHARED/boards"
    # MPI starts its programs on the other boards over SSH, from here.
    [ -e "$home/.ssh/id_ed25519" ] || runuser -u "$LOGIN" -- ssh-keygen -q -t ed25519 -N '' -C "$LOGIN@$me" -f "$home/.ssh/id_ed25519"
    if [ ${#workers[@]} -gt 1 ]; then
        known="Host ${workers[*]:1}"
        grep -qxF "$known" "$home/.ssh/config" 2> /dev/null || printf '%s\n    StrictHostKeyChecking accept-new\n' "$known" >> "$home/.ssh/config"
        chown "$LOGIN:$LOGIN" "$home/.ssh/config"; chmod 600 "$home/.ssh/config"
    fi
    install -o "$LOGIN" -g "$LOGIN" -m 644 "$home/.ssh/id_ed25519.pub" "$SHARED/head.pub"
elif [ $role = worker ]; then
    install -d "$SHARED"
    # Opened when something looks inside, so this board starts fine without the head.
    grep -q " $SHARED " /etc/fstab || echo "$(address_of "$head"):$SHARED $SHARED nfs4 noauto,x-systemd.automount,x-systemd.mount-timeout=10,soft,timeo=100 0 0" >> /etc/fstab
    systemctl daemon-reload
    systemctl start "$(systemd-escape -p --suffix=automount "$SHARED")"
    if key=$(cat "$SHARED/head.pub" 2> /dev/null); then
        grep -qF "$key" "$home/.ssh/authorized_keys" || echo "$key" >> "$home/.ssh/authorized_keys"
    else
        echo "The folder of $head isn't there yet. Is $head on, set up, and at $(address_of "$head")? Then run this again."
    fi
fi

echo
echo "$me ($role): $(vcgencmd measure_temp), $(vcgencmd get_throttled), $(df -h --output=avail / | tail -1 | tr -d ' ') free on the card"
[ ! -e /run/reboot-required ] || echo "It wants a restart: sudo reboot"

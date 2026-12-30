#!/usr/bin/env bash
# Writes Raspberry Pi OS Lite (64-bit) to the microSD card in the reader, set up for one board.
#
#   setup/get-image.sh                    once, to fetch the OS
#   sudo setup/flash-card.sh node2        THE CARD IS ERASED. A name from cluster.conf, or "spare"
#
# It only accepts a removable USB card of 4 to 300 GB, and stops unless there is exactly one. (A reader
# built into a laptop often isn't USB: use the official Raspberry Pi Imager for those.)
# The result: your account, SSH on, sign-in with your key only, no Wi-Fi, the address from your network.
set -euo pipefail

# shellcheck source=setup/common.sh
. "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/common.sh"
KEY_PATH=${KEY_FILE/#\~/$(own_home)}

# name, transport, removable, bytes, type (as lsblk prints them) -> the names that could be the card
could_be_the_card() {
    awk '$2 == "usb" && $3 == 1 && $5 == "disk" && $4 >= 4e9 && $4 <= 300e9 { print $1 }'
}

find_card() {
    local found labels mounts
    found=$(lsblk -dbnro NAME,TRAN,RM,SIZE,TYPE | could_be_the_card)
    [ -n "$found" ] || stop "no microSD card found. Is it in the reader?"
    [ "$(wc -l <<< "$found")" = 1 ] || stop "more than one removable USB drive is plugged in ($(tr '\n' ' ' <<< "$found")). Leave only the card in."
    labels=$(lsblk -nro LABEL "/dev/$found")
    if grep -qiE "backup|arch" <<< "$labels"; then stop "/dev/$found is labelled like a system or backup drive"; fi
    mounts=$(lsblk -nro MOUNTPOINTS "/dev/$found" | { grep -vE '^$|^/run/media/' || true; })
    [ -z "$mounts" ] || stop "/dev/$found is in use by the system ($mounts)"
    echo "/dev/$found"
}

# While this is held, this computer doesn't look at the card, so it can't mount it halfway through
# and change it. (udev leaves a whole disk alone while another program has it locked.)
hold_card() {
    exec 9< "$1"
    flock -x -w 30 9 || stop "another program is using $1. Close it and try again."
}

let_go_of_mounts() { # card
    local part
    for part in $(lsblk -nrpo NAME "$1" | tail -n +2); do
        while findmnt -n "$part" > /dev/null; do umount "$part"; done
    done
}

write_image() {     # target; straight to the card, so the progress shown is the card's and not the memory's
    xzcat "$ROOT/image/$IMAGE" | dd of="$1" bs=4M iflag=fullblock oflag=direct conv=fsync,notrunc status=progress
}

same_as_image() {   # target; read past the cache, from the card itself
    local got
    got=$(dd if="$1" bs=4M count="$IMAGE_BYTES" iflag=direct,count_bytes status=progress | sha256sum | cut -d' ' -f1)
    [ "$got" = "$IMAGE_SHA256" ]
}

write_settings() {  # boot folder, node
    local boot=$1 node=$2 id key
    key=$(cat "$KEY_PATH")
    [[ $key =~ ^ssh-ed25519\ [A-Za-z0-9+/=]+(\ .*)?$ ]] || stop "$KEY_PATH isn't an ed25519 public key. Make one: ssh-keygen -t ed25519"
    id="$node-$(date +%Y%m%d%H%M%S)"
    cat > "$boot/user-data" <<EOF
#cloud-config
hostname: $node
manage_etc_hosts: true
timezone: $TIMEZONE
locale: $LOCALE
keyboard:
  model: pc105
  layout: $KEYBOARD
users:
- name: $LOGIN
  groups: users,adm,dialout,audio,netdev,video,plugdev,cdrom,games,input,gpio,spi,i2c,render,sudo
  shell: /bin/bash
  lock_passwd: true
  sudo: ALL=(ALL) NOPASSWD:ALL
  ssh_authorized_keys:
  - ${key}
enable_ssh: true
ssh_pwauth: false
EOF
    printf 'instance-id: %s\n' "$id" > "$boot/meta-data"
    # As the official imager does: the first start looks for these files.
    sed -i -e '1s/ ds=nocloud;i=[^ ]*//' -e "1s/[[:space:]]*\$/ ds=nocloud;i=$id/" "$boot/cmdline.txt"
    sync
    if ! grep -q "^hostname: $node\$" "$boot/user-data" || ! grep -q "ds=nocloud;i=$id\$" "$boot/cmdline.txt"; then
        stop "the settings did not stick"
    fi
}

main() {
    local node=${1:-} place card part answer
    if place=$(place_of "$node"); then node=${boards[place]}
    elif [ "$node" != spare ]; then stop "say which one: ${boards[*]} or spare"; fi
    [ "$(id -u)" = 0 ] || stop "run it with sudo"
    [ -r "$KEY_PATH" ] || stop "no key at $KEY_PATH. Make one: ssh-keygen -t ed25519"
    [ -r "$ROOT/image/current" ] || stop "no OS image yet: run setup/get-image.sh first"
    # shellcheck source=/dev/null
    . "$ROOT/image/current"
    [ -f "$ROOT/image/$IMAGE" ] || stop "the image is missing: $ROOT/image/$IMAGE"
    card=$(find_card)
    echo; echo "This card becomes $node. EVERYTHING ON IT IS ERASED:"; echo
    lsblk -o NAME,SIZE,FSTYPE,LABEL,MODEL "$card"; echo
    read -rp "Type yes to erase $card: " answer
    [ "$answer" = yes ] || stop "nothing was changed"

    hold_card "$card"
    let_go_of_mounts "$card"
    wipefs -aq "$card"
    echo "1/3 Writing $((IMAGE_BYTES / 1000000)) MB, a few minutes..."; write_image "$card"
    if lsblk -nro MOUNTPOINTS "$card" | grep . > /dev/null; then
        stop "this computer opened the card while it was being written. The card is probably fine: run this again."
    fi
    echo "2/3 Reading it back to check every byte..."
    same_as_image "$card" || stop "the card does not hold what was written. Run this again; if it repeats, the card is bad."
    echo "    identical"
    echo "3/3 Setting up $node..."
    partprobe "$card"
    part="${card}1"; [[ $card =~ [0-9]$ ]] && part="${card}p1"
    for _ in $(seq 50); do [ -e "$part" ] && break; sleep 0.2; done
    [ -e "$part" ] || stop "the new boot partition did not appear. Take the card out, put it back and run this again."
    BOOT=$(mktemp -d); trap 'umount -q "$BOOT" 2> /dev/null || true; rmdir "$BOOT" 2> /dev/null || true' EXIT
    mount "$part" "$BOOT"
    write_settings "$BOOT" "$node"
    umount "$BOOT"; sync
    eject "$card" 2> /dev/null || true
    echo; echo "FINISHED: this is the card for $node. You can take it out."
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then main "$@"; fi

# Setting it up

From a box of parts to `./cluster run hello.py`. Your own computer needs Linux with `ssh`, `rsync` and Python 3.10 or newer.
(On a Mac everything but the card script and the address script works; make the cards with the official Raspberry Pi
Imager. On Windows use WSL, and the Imager.)

## 1. Say what your cluster looks like

```bash
git clone https://github.com/Ekco-S64QTN6/pi-cluster && cd pi-cluster
cp cluster.example.conf cluster.conf
```

Every script reads this one file: names, addresses, your account, who takes part. It is git-ignored, so your addresses stay
yours. Three boards or eight work just as well as four.

No key yet? `ssh-keygen -t ed25519`. The boards let in that key and nothing else; there is no password.

## 2. Pick a network

**A. On your home network** (easiest). The switch goes into your router. Give each board a fixed address in the
router's settings ("DHCP reservation"), and put those addresses in `cluster.conf`. `PORT` and `GATEWAY` don't matter then.

**B. Behind your computer** (what ours does). The switch goes into a spare network port of your computer, which shares its
internet connection. The boards can't see the rest of your home, which is what you want for a place to break things. They
lose the internet when your computer is off, but go on working. On Linux with NetworkManager:

```bash
sudo apt install dnsmasq-base        # Arch, Fedora: dnsmasq. Only install it; NetworkManager starts it itself
sudo nmcli connection add type ethernet ifname eth0 con-name pi-cluster \
  ipv4.method shared ipv4.addresses 10.42.0.1/24 ipv6.method disabled
```

with your own port for `eth0` (`ip link` lists them) and the `GATEWAY` from `cluster.conf`.

**That alone doesn't protect anything:** the boards could still sign in to your computer or poke at your printer.
[`setup/firewall.nft`](../setup/firewall.nft) closes that. Put your port in it, then:

| | Without | `sudo nft -f setup/firewall.nft` |
|:--|:--|:--|
| Board → your computer (SSH, anything else) | gets through | blocked |
| Board → your router, printer, other computers | gets through | blocked |
| Board → the internet, name lookups | works | works |
| Your computer → board | works | works |

That table was measured in a pretend network, and the same rules hold on ours. If you have a firewall that refuses
whatever it doesn't know, the boards won't even get an address. Then its own `input` chain needs

```
iifname "eth0" udp dport { 53, 67 } accept
iifname "eth0" tcp dport 53 accept
```

and its `forward` chain, with the port that leads to the internet for `wlan0`:

```
iifname "eth0" oifname "wlan0" accept
iifname "wlan0" oifname "eth0" ct state established,related accept
```

## 3. Write the cards

```bash
setup/get-image.sh                    # fetches Raspberry Pi OS Lite, 64-bit, and checks it
sudo setup/flash-card.sh node1        # ERASES the card in the reader; then node2, node3, node4 and spare
```

The script only accepts a removable USB card of 4 to 300 GB, stops when there is more than one, shows what it found and
waits for you to type `yes`. Then it writes, reads every byte back, and puts your settings on the card.

With the official Imager instead: choose *Raspberry Pi OS Lite (64-bit)*, and set the board's name, the account from `LOGIN`
and your public key in its settings. The scripts use `sudo` on the boards without a password; if a board asks for one, sign in once and run
`echo "$USER ALL=(ALL) NOPASSWD:ALL" | sudo tee /etc/sudoers.d/cluster`.

**Why that system?** It is Debian underneath, it knows the hardware, and Lite has no desktop, which matters with 1 GB. **Why
64-bit?** Much current software no longer cares about 32-bit ARM.

## 4. Switch them on

Card in, network, power, one board at a time. The first start takes a minute or two.

- Network B: `sudo setup/fix-addresses.sh` gives every board that has turned up its own address and adds the names to
  your `/etc/hosts`, so `ssh node1` works. Run it again after each new board.
- Network A: your router's page shows them. Add the names to `/etc/hosts` by hand if you want them.

```bash
./cluster status
```

## 5. Make them one machine

```bash
./cluster setup            # the head first, then the rest; ten minutes or more, mostly updates
./cluster restart          # once, for a new kernel
./cluster burn-in 20m      # and in 20 minutes: ./cluster burn-in result
./cluster run hello.py
```

`setup` brings updates, MPI, NumPy, a load tester, and a folder (`/srv/cluster`) that lives on the head and that the other
workers see at the same place. Run it again whenever you like; what is there already stays.

**Keep one apart.** A board you leave out of `WORKERS` gets none of this: no shared folder, no key that opens the others. That is
the one to hand to a child, an experiment, or a program you don't trust.

## Afterwards

| To | Do |
|:--|:--|
| See how they are | `./cluster status`, or `--watch` |
| Update them all | `./cluster setup` |
| Install something everywhere | `./cluster workers sudo apt-get install -y povray` |
| Shut down | `./cluster off`. The head goes last, since the others use its folder. Never just pull the plug: cards break that way |
| Replace a wrecked board | Write the spare card with its name, switch it on, `./cluster setup node3` |

SD cards wear out from constant writing, and one day one will die. Two scripts turn an empty card into a finished board, so
nothing on the boards should be the only copy of anything.

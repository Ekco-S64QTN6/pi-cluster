# pi-cluster

**Four Raspberry Pis on a switch: how to build it, one command to drive it, programs that show what it can and can't do,
and a long list of things to do with it.** Two boards will do, and so will ten. Made and tested on the
Pi 3B; nothing in it is tied to that board, and we'd like to hear how it does on a newer one.

![Two galaxies swing past each other, computed by three Raspberry Pis](docs/pictures/galaxies.jpg)

*Four thousand stars, each pulling on every other. Three Pi 3Bs worked it out in 17 minutes, with
[a program of 110 lines](programs/galaxies.py).*

Four of these boards cost about $140 and are slower than any laptop. What you get is something a laptop can't show you: a real
cluster, built the way the big ones are, small enough to understand and cheap enough to unplug while it is running.

## What is here

| | |
|:--|:--|
| [Build it](docs/build.md) | Parts, putting it together, quiet fans, and the power cable that will fool you |
| [Set it up](docs/setup.md) | Network, cards and addresses, with a script for each. From a box of parts to a running cluster in an evening |
| [Eight evenings](docs/evenings.md) | A small course in parallel computing. Each evening has a program, what we saw, and something to try |
| [Ideas](docs/ideas.md) | Some seventy of them: break it on purpose, your own little internet, four rooms at once, work for the night |
| [Our numbers](docs/results.md) | Speed, heat, and a score that would have been 25th in the world in 1993. Beat them |
| [When something is wrong](docs/troubleshooting.md) | What went wrong for us, and what it turned out to be |

## One command

```
$ ./cluster status
        heat    speed      busy   free memory   free card   up for        power
node1   51.5 °C  1200 MHz   100%      148 MB      109 GB   2 h 14 min    good
node2   51.5 °C  1200 MHz   100%      150 MB       23 GB   2 h 14 min    good
node3   54.8 °C  1200 MHz   100%      193 MB       23 GB   2 min         good
node4   31.1 °C  1200 MHz     0%      756 MB       24 GB   2 h 14 min    good
```

A board that is short on power doesn't fail, it quietly runs at half speed. The last column is there because one bad cable fooled us.

| | |
|:--|:--|
| `./cluster all uptime` | One command on every board |
| `./cluster run pi.py` | A parallel program on all of them; `--boards 1` to compare with one |
| `./cluster farm --save .txt 'tesseract {in} -' scans/*.png` | A pile of separate jobs, handed to whoever is free. Pull a plug: the job goes to another board |
| `./cluster setup` | Turns a fresh board into a finished one, or updates them all |
| `./cluster burn-in 20m` | Full load on every board, with the heat written down and the sums checked |
| `./cluster linpack` | Your score, on the test that ranks the world's supercomputers |
| `./cluster lights work` | The green lights show how busy each board is |
| `./cluster blink node3` | Which one is node3 again? |
| `./cluster off` | Shuts down in the right order |

It is plain Python and SSH. Nothing runs on the boards that you didn't start.

## Quick start

With the boards on your network, your SSH key on them, and a Linux computer in front of you:

```bash
git clone https://github.com/Ekco-S64QTN6/pi-cluster && cd pi-cluster
cp cluster.example.conf cluster.conf      # names, addresses, your account
./cluster status
./cluster setup                           # MPI, NumPy and a shared folder
./cluster run hello.py
```

Nothing but parts yet? Start with [building](docs/build.md) and [setting up](docs/setup.md); there are scripts that write the cards.

## If you, or your AI agent, are about to build one

What we'd have liked to know on the first day:

1. **Check the power before anything else.** `vcgencmd get_throttled` has to say `0x0` under load. One bad USB cable cost us a fifth of the
   cluster's speed, and nothing reported an error.
2. **Use the one-thread OpenBLAS** (`libopenblas0-serial`), or set `OPENBLAS_NUM_THREADS=1`. Otherwise every MPI process starts four threads and
   they fight over the cores.
3. **The network is the slow part,** not the processor. A message to another board takes as long as 600,000 calculations. Give each core big pieces of work
   and let them talk rarely.
4. **Hand out work, don't divide it.** Equal shares wait for the slowest core. `./cluster farm` also survives a board that dies; MPI doesn't.
5. **Tie each address to a board's MAC address,** and write every card from the same image and one settings file. A dead card is then a quick swap.
6. **Keep the cluster away from your home network** if anything on it runs by itself. [`firewall.nft`](setup/firewall.nft) does that, and is tested.

Agents: [`CLAUDE.md`](CLAUDE.md) has the layout, the rules and the checks. Everything is set in `cluster.conf`, and `./cluster --help` lists every command.

## The programs

| | Shows |
|:--|:--|
| [`hello.py`](programs/hello.py) | That it works |
| [`wire.py`](programs/wire.py) | What a message costs, the number behind all the others |
| [`pi.py`](programs/pi.py) | The perfect case: nobody has to talk |
| [`mandelbrot.py`](programs/mandelbrot.py) | Fair shares are not equal shares |
| [`life.py`](programs/life.py) | Neighbours that have to talk at every step |
| [`galaxies.py`](programs/galaxies.py) | Everybody needs everything |
| [`salesman.py`](programs/salesman.py) | Twelve searchers: does it help to compare notes? |
| [`learn.py`](programs/learn.py) | A neural network taught by all cores together |
| [`search.py`](programs/search.py) | A search engine in pieces |
| [`election.py`](programs/election.py) | Who is in charge when the one in charge dies |

NumPy and MPI are all they need. Each fits on a few screens and says at the top what to look for.

## Good to know

- `cluster.conf` holds your names and addresses and is git-ignored. Nothing in this project sends anything anywhere.
- The checks: `python3 -m unittest discover tests` on any computer, `tests/programs.sh` where MPI is installed.
- Measured something, or got a different board to work? Open an issue; the [results page](docs/results.md) has room.
- [MIT licence](LICENSE).

# Our numbers

Measured on **Raspberry Pi 3 Model B** boards (Rev 1.2, four Cortex-A53 cores at 1.2 GHz, 1 GB) with 64-bit Raspberry Pi OS Lite,
Debian 13, in December 2026. Network 100 Mbit/s through a gigabit switch. Three boards take part, so 12 cores; the fourth is kept apart.
Each figure is one run of the command beside it, so expect a few percent of difference.

**Yours are welcome.** Open an issue with the board, the command and what it printed. Pi 4 and Pi 5 would be good to have: their network is ten
times as fast, so the lines below should move.

## More boards, more speed?

| Program | 1 board | 2 boards | 3 boards | Times as fast |
|:--|--:|--:|--:|--:|
| `pi.py 480e6` | 14.7 s | 7.8 s | 5.6 s | 2.6 |
| `mandelbrot.py`, equal blocks | 17.7 s | 10.4 s | 8.9 s | 2.0 |
| `mandelbrot.py`, handed out | 15.8 s | 8.6 s | 5.8 s | 2.7 |
| `life.py 3840` | 15.4 s | 7.9 s | 5.3 s | 2.9 |
| `life.py 240` | 0.08 s | 0.13 s | 0.12 s | **0.7** |
| `galaxies.py 6000 1` | 11.8 s | 6.1 s | 4.3 s | 2.7 |
| `galaxies.py 300` | 0.16 s | 0.14 s | 0.12 s | 1.3 |
| `search.py`, making the index of ten books | 2.5 s | 1.3 s | 0.9 s | 2.8 |

What each of them shows is in [the evenings](evenings.md).

## The wire

| Message | Same board | Another board |
|:--|--:|--:|
| 8 bytes, one way | 12 µs | 252 µs |
| 8 MB | 926 MB/s | 11.7 MB/s |

One core does 2.4 billion calculations a second (double precision, multiplying matrices).

## Linpack

`./cluster linpack`: solve one huge system of equations. It is the test behind the [TOP500](https://top500.org) list of supercomputers.

| Boards | Size | Score |
|:--|--:|--:|
| Three Pi 3B, 12 cores | 13,416 | **9.50 GFLOPS** |
| The same, a problem too big for the memory | 14,720 | 7.64 GFLOPS |
| The same, with one bad power cable | 13,400 | 7.73 GFLOPS |
| Four Pi 3s, [somebody else's](https://magazine.raspberrypi.com/articles/benchmarking-raspberry-pi-cluster) | | 3.46 GFLOPS |

9.50 GFLOPS is 9.5 billion calculations a second. On the [first TOP500 list, of June 1993](https://top500.org/lists/top500/list/1993/06/), that would have
been **25th in the world**, right behind two machines at Los Alamos and ahead of the ones at MIT. The Cray-2, the fastest
computer there was in 1985, could do [1.9 at its very best](https://en.wikipedia.org/wiki/Cray-2). By 2006 the fastest was
[30,000 times](https://top500.org/lists/top500/2006/11/highlights/) as fast as these three boards.

Three things made the difference: OpenBLAS for one thread per process, a problem that fills about half the memory (a tenth
more equations, and two of the boards began to swap: a fifth slower), and all cores in one
row (`1x12`), which suits a slow network.

## Heat

All cores of all four boards at full load, in a closed stack of four, heatsinks on, in a normal room.

| Fans | Hottest board | Coolest board | Speed |
|:--|--:|--:|--:|
| 5 V, full speed, one hour | 57.5 °C | 49.9 °C | 1200 MHz throughout |
| 3.3 V, quiet, 20 minutes | 60.7 °C | 51.5 °C | 1200 MHz throughout |
| At rest, quiet | 33 °C | 31 °C | |

A Pi 3B slows down at about 80 °C.

## Long jobs

- A film of two galaxies, 4,000 stars, 520 pictures (`tools/galaxy-film.sh`): 17 minutes.
- A fractal flame loop, 360 pictures of 1440 pixels wide with `flam3`: 5.5 hours, 120 pictures from each board.

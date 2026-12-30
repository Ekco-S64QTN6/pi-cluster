"""The Game of Life on several boards: each core owns some rows of the world.

    ./cluster run life.py [size] [steps]

A cell needs its neighbours, so before every step each core sends its edge rows
to the cores above and below. In a small world that chatter costs more than the
work itself; in a big one it hardly shows. That is where the slow wire bites.
"""
import sys
import time
from mpi4py import MPI
import numpy as np

SIZES = [int(sys.argv[1])] if len(sys.argv) > 1 else [240, 960, 3840]
STEPS = int(sys.argv[2]) if len(sys.argv) > 2 else 60

comm = MPI.COMM_WORLD
me, all_of_us = comm.Get_rank(), comm.Get_size()
up, down = (me - 1) % all_of_us, (me + 1) % all_of_us    # the world wraps around


def world(size):
    return (np.random.default_rng(486).random((size, size)) < 0.3).astype(np.uint8)


def step(w):
    """One step for every row but the first and the last, which are the neighbours'."""
    row = w[:-2] + w[1:-1] + w[2:]
    near = row + np.roll(row, 1, 1) + np.roll(row, -1, 1) - w[1:-1]
    return ((near == 3) | ((near == 2) & (w[1:-1] == 1))).astype(np.uint8)


for size in SIZES:
    edge = [size * k // all_of_us for k in range(all_of_us + 1)]
    mine = world(size)[edge[me]:edge[me + 1]]
    w = np.empty((len(mine) + 2, size), np.uint8)
    w[1:-1] = mine
    comm.Barrier()
    talk, began = 0.0, time.perf_counter()
    for _ in range(STEPS):
        t = time.perf_counter()
        comm.Sendrecv(w[1], up, recvbuf=w[-1], source=down)
        comm.Sendrecv(w[-2], down, recvbuf=w[0], source=up)
        talk += time.perf_counter() - t
        w[1:-1] = step(w)
    took = time.perf_counter() - began
    alive = comm.reduce(int(w[1:-1].sum()), root=0)
    talk = comm.reduce(talk, root=0)
    if me == 0:
        check = ""
        if size <= 960:                                  # small enough to do again, alone
            one = np.empty((size + 2, size), np.uint8)
            one[1:-1] = world(size)
            t = time.perf_counter()
            for _ in range(STEPS):
                one[0], one[-1] = one[-2], one[1]
                one[1:-1] = step(one)
            alone = time.perf_counter() - t
            check = f"; one core alone {alone:.1f} s, " + ("same world" if int(one[1:-1].sum()) == alive else "A DIFFERENT WORLD")
        print(f"{size} x {size}: {STEPS} steps in {took:.2f} s, {100 * talk / all_of_us / took:.0f}% of it talking, "
              f"{alive:,} alive at the end{check}", flush=True)
    comm.Barrier()

"""The Mandelbrot set, shared out two ways.

    ./cluster run mandelbrot.py [x y width]       ./cluster run mandelbrot.py -0.7436 0.1318 0.012

Some rows are far harder than others: the black parts take every step there is.
First each core gets an equal block of rows, and the unlucky ones keep everybody
waiting. Then a boss hands out a few rows at a time, and a core comes back for more when it is done.
Same picture, same work. What changes is who waits. Writes mandelbrot.png.
x and y are the middle of the picture; the smaller the width, the deeper you are.
"""
import os
import sys
import time
from mpi4py import MPI
import numpy as np
import picture

W, H, STEPS = 1280, 720, 600
X, Y, WIDTH = map(float, sys.argv[1:4]) if len(sys.argv) == 4 else (-0.7436, 0.1318, 0.012)     # the seahorse valley
CENTRE = complex(X, Y)
HANDFUL = 6                                          # rows at a time, the second way

comm = MPI.COMM_WORLD
me, all_of_us = comm.Get_rank(), comm.Get_size()
xs = CENTRE.real + (np.arange(W) - W / 2) * WIDTH / W


def rows(first, last):
    """How many steps each point of these rows took to escape (0: it never did)."""
    ys = CENTRE.imag + (np.arange(first, last) - H / 2) * WIDTH / W
    c = (xs[None, :] + 1j * ys[:, None]).ravel()
    out = np.zeros(c.size, np.float32)
    z, left = np.zeros_like(c), np.arange(c.size)
    for step in range(1, STEPS + 1):
        z = z * z + c
        size = z.real * z.real + z.imag * z.imag
        gone = size > 16.0
        if gone.any():
            out[left[gone]] = step + 1 - np.log2(np.log2(size[gone]) / 2)
            stay = ~gone
            z, c, left = z[stay], c[stay], left[stay]
            if not left.size:
                break
    return out.reshape(last - first, W)


def equal_blocks():
    edge = [H * k // all_of_us for k in range(all_of_us + 1)]
    began = time.perf_counter()
    mine = rows(edge[me], edge[me + 1])
    busy = time.perf_counter() - began
    parts = comm.gather((edge[me], mine), root=0)
    return parts, busy


def come_back_for_more():
    """Core 1 is the boss: it draws nothing, and hands out rows to whoever asks. (With a boss that
    draws too, everybody waits while it is busy with its own rows.)"""
    if me == 0:
        parts, first, still = [], 0, all_of_us - 1
        said = MPI.Status()
        while still:
            done = comm.recv(source=MPI.ANY_SOURCE, status=said)
            if done is not None:
                parts.append(done)
            if first < H:
                comm.send(first, dest=said.Get_source())
                first += HANDFUL
            else:
                comm.send(None, dest=said.Get_source())
                still -= 1
        return parts, 0.0
    busy, done = 0.0, None
    while True:
        first = comm.sendrecv(done, dest=0, source=0)
        if first is None:
            return None, busy
        began = time.perf_counter()
        done = (first, rows(first, min(H, first + HANDFUL)))
        busy += time.perf_counter() - began


def run(name, way):
    comm.Barrier()
    began = time.perf_counter()
    parts, busy = way()
    took = time.perf_counter() - began
    busies = comm.gather(busy, root=0)
    if me:
        return None
    drew = busies if way is equal_blocks else busies[1:]
    print(f"{name:<20} {took:5.1f} s; the busiest core drew for {max(drew):.1f} s, the idlest for {min(drew):.1f} s, "
          f"so {100 * sum(busies) / all_of_us / took:.0f}% of the cluster was used", flush=True)
    return np.vstack([p for _, p in sorted(parts, key=lambda q: q[0])])


if all_of_us < 2:
    sys.exit("this one needs a boss and somebody to work: -n 2 or more")
a = run("equal blocks:", equal_blocks)
b = run("come back for more:", come_back_for_more)
if me == 0:
    print("the two pictures are the same" if np.array_equal(a, b) else "THE TWO PICTURES DIFFER")
    t = np.where(b > 0, np.sqrt(b / STEPS), 0)[..., None]
    wave = 0.5 + 0.5 * np.cos(2 * np.pi * (2.2 * t + np.array([0.50, 0.62, 0.72])))
    colour = np.where(b[..., None] > 0, wave * np.clip(6 * t, 0.15, 1), 0)
    picture.save(os.path.join(os.environ.get("CLUSTER_OUT", "."), "mandelbrot.png"), (255 * colour).astype(np.uint8))

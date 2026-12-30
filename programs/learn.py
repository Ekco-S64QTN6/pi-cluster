"""A small neural network learns a picture, taught by all cores together.

    ./cluster run learn.py [seconds] [steps between talks]      ./cluster run learn.py 60 1

It gets a place in the picture and has to say the colour there. The points of every step
are shared out over the cores, and now and then they average what they learned, so everybody
goes on with the same network. Big AI models are trained this way, over far faster wires.
Talking after every step wastes most of the time here; try 10 or 50. Too seldom, and the
cores drift apart. Writes learn.png: the lesson, then what it knew after a tenth of the
time, half of it, and all of it.
"""
import os
import sys
import time
from mpi4py import MPI
import numpy as np
import picture

SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 60
EVERY = int(sys.argv[2]) if len(sys.argv) > 2 else 10
WIDE, SIZE = 96, 240

comm = MPI.COMM_WORLD
me, all_of_us = comm.Get_rank(), comm.Get_size()
POINTS = max(1, 1200 // all_of_us)                   # each core's part of a step
rng = np.random.default_rng([5, me])


def lesson(xy):
    """The picture to learn: a coloured spiral. Places run from -1 to 1."""
    r, a = np.hypot(xy[:, 0], xy[:, 1]), np.arctan2(xy[:, 1], xy[:, 0])
    arm = 0.5 + 0.5 * np.tanh(4 * np.sin(3 * a + 9 * r))
    hue = np.stack([np.cos(3 * r + s) for s in (0.3, 2.2, 4.4)], 1)
    return ((0.5 + 0.5 * hue) * (arm * np.clip(1.6 - r, 0, 1))[:, None]).astype(np.float32)


same = np.random.default_rng(11)                     # everybody starts with the same network
waves = (same.standard_normal((2, 48)) * 3.0).astype(np.float32)
shape = [(96, WIDE), (1, WIDE), (WIDE, WIDE), (1, WIDE), (WIDE, 3), (1, 3)]
ends = np.cumsum([0] + [a * b for a, b in shape])
net = np.zeros(ends[-1], np.float32)                 # one long row of numbers, so one message carries it all
W1, b1, W2, b2, W3, b3 = layers = [net[ends[i]:ends[i + 1]].reshape(s) for i, s in enumerate(shape)]
for w in (W1, W2, W3):
    w[:] = same.standard_normal(w.shape) * np.sqrt(2 / w.shape[0])
slope = np.zeros_like(net)
slopes = [slope[ends[i]:ends[i + 1]].reshape(s) for i, s in enumerate(shape)]
mean, spread = np.zeros_like(net), np.zeros_like(net)


def look(xy):
    f = np.concatenate([np.sin(xy @ waves), np.cos(xy @ waves)], 1)
    h1 = np.maximum(f @ W1 + b1, 0)
    h2 = np.maximum(h1 @ W2 + b2, 0)
    return f, h1, h2, h2 @ W3 + b3


def study(step):
    """One step on points of this core's own: how wrong, which way is better, a little that way (Adam)."""
    xy = rng.uniform(-1, 1, (POINTS, 2)).astype(np.float32)
    f, h1, h2, said = look(xy)
    d = (said - lesson(xy)) * (2 / said.size)
    slopes[4][:], slopes[5][:] = h2.T @ d, d.sum(0)
    d = (d @ W3.T) * (h2 > 0)
    slopes[2][:], slopes[3][:] = h1.T @ d, d.sum(0)
    d = (d @ W2.T) * (h1 > 0)
    slopes[0][:], slopes[1][:] = f.T @ d, d.sum(0)
    mean[:] = 0.9 * mean + 0.1 * slope
    spread[:] = 0.999 * spread + 0.001 * slope * slope
    pace = 0.004 * (1 - 0.9 * min(1.0, spent / SECONDS))
    net[:] -= pace * (mean / (1 - 0.9 ** step)) / (np.sqrt(spread / (1 - 0.999 ** step)) + 1e-8)


def everybody_averages():
    total = np.empty_like(net)
    comm.Allreduce(net, total, op=MPI.SUM)
    net[:] = total / all_of_us


side = (np.arange(SIZE) + 0.5) / SIZE * 2 - 1
grid = np.stack(np.meshgrid(side, side), -1).reshape(-1, 2).astype(np.float32)
truth = lesson(grid)
drawn, marks = [truth], [0.1, 0.5, 1.0]
comm.Barrier()
began, talk, spent, step, wrong = time.perf_counter(), 0.0, 0.0, 0, 0.0
while marks:
    for _ in range(EVERY):
        step += 1
        study(step)
    t = time.perf_counter()
    everybody_averages()
    spent = comm.bcast(time.perf_counter() - began, root=0)          # one clock, so all stop together
    talk += time.perf_counter() - t
    if spent >= marks[0] * SECONDS:
        t = time.perf_counter()
        if me == 0:
            said = np.concatenate([look(part)[3] for part in np.array_split(grid, 20)])
            wrong = float(np.sqrt(((said - truth) ** 2).mean()))
            drawn.append(said)
            print(f"{spent:5.0f} s, step {step:6,}: wrong by {100 * wrong:.2f}%", flush=True)
        marks.pop(0)
        comm.Barrier()
        began += time.perf_counter() - t                             # drawing doesn't count
if me == 0:
    print(f"{all_of_us} cores looked at {step * POINTS * all_of_us / 1e6:.1f} million points in {spent:.0f} s, talking every "
          f"{EVERY} steps; {100 * talk / spent:.0f}% of the time went into talking and waiting")
    row = [(255 * np.clip(d, 0, 1)).astype(np.uint8).reshape(SIZE, SIZE, 3) for d in drawn]
    gap = np.full((SIZE, 8, 3), 255, np.uint8)
    picture.save(os.path.join(os.environ.get("CLUSTER_OUT", "."), "learn.png"),
                 np.concatenate([p for r in row for p in (r, gap)][:-1], 1))

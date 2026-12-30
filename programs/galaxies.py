"""Two small galaxies swing past each other and tear out long tails: every star pulls on every other star.

    ./cluster run galaxies.py [stars] [frames] [folder]

Everybody needs everybody's positions at every step, so the more boards, the
more talking. With few stars three boards hardly beat one; with many they
nearly triple it. With a folder it writes a picture every few steps, for a film
(tools/galaxy-film.sh makes one).
"""
import os
import sys
import time
from mpi4py import MPI
import numpy as np
import picture

STARS = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
FRAMES = int(sys.argv[2]) if len(sys.argv) > 2 else 5
FOLDER = os.path.join(os.environ.get("CLUSTER_OUT", "."), sys.argv[3]) if len(sys.argv) > 3 else None
STEPS_A_FRAME, DT, SOFT = 4, 0.01, 0.1
DISC = 0.04                 # all the light stars of one galaxy together; its middle weighs 1
APART, CLOSEST, ORBIT = 3.0, 0.9, 2.1   # how far apart they begin, how near they pass, half the length of their orbit

comm = MPI.COMM_WORLD
me, all_of_us = comm.Get_rank(), comm.Get_size()


def galaxy(n, centre, drift, tilt, turn, rng):
    """A heavy middle and a disc of light stars going round it."""
    r = 0.2 + 0.75 * np.sqrt(rng.random(n))
    a = 2 * np.pi * rng.random(n)
    p = np.stack([r * np.cos(a), r * np.sin(a), 0.03 * rng.standard_normal(n)], 1)
    speed = r * (r * r + SOFT * SOFT) ** -0.75 * turn             # just enough to stay on a circle
    v = np.stack([-speed * np.sin(a), speed * np.cos(a), np.zeros(n)], 1)
    p[0], v[0] = 0, 0
    m = np.full(n, DISC / n)
    m[0] = 1.0
    c, s = np.cos(tilt), np.sin(tilt)
    lean = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    return p @ lean.T + centre, v @ lean.T + drift, m


rng = np.random.default_rng(1986)
half = STARS // 2
# Their two middles go round each other on an ellipse, so they come back for a second pass.
both = 2 * (1 + DISC)
aside = np.sqrt(both * CLOSEST * (2 - CLOSEST / ORBIT)) / APART
towards = np.sqrt(both * (2 / APART - 1 / ORBIT) - aside ** 2)
drift = 0.5 * np.array([towards, aside, 0])
p1, v1, m1 = galaxy(half, (-APART / 2, 0, 0), drift, 0.35, 1, rng)
p2, v2, m2 = galaxy(STARS - half, (APART / 2, 0, 0), -drift, -0.6, 1, rng)
pos = np.concatenate([p1, p2]).astype(np.float32)
vel = np.concatenate([v1, v2]).astype(np.float32)
mass = np.concatenate([m1, m2]).astype(np.float32)
whose = np.arange(STARS) >= half

edge = [STARS * k // all_of_us for k in range(all_of_us + 1)]
first, last = edge[me], edge[me + 1]
counts = [3 * (edge[k + 1] - edge[k]) for k in range(all_of_us)]
starts = [3 * e for e in edge[:-1]]
mine_v = vel[first:last].copy()


def pull(some):
    """The pull of every star on `some` of them, a few at a time to fit the memory."""
    out = np.empty_like(some)
    for i in range(0, len(some), 128):
        few = some[i:i + 128]
        d = pos[None, :, :] - few[:, None, :]
        r2 = np.einsum("ijk,ijk->ij", d, d) + SOFT * SOFT
        out[i:i + 128] = np.einsum("ijk,ij->ik", d, mass / (r2 * np.sqrt(r2)))
    return out


def draw(path, w=1280, h=720):
    x = (w / 2 + pos[:, 0] * 140).astype(int)
    y = (h / 2 - pos[:, 1] * 140).astype(int)
    light = np.zeros((h, w, 3), np.float32)
    for flag, colour in ((False, (1.0, 0.45, 0.75)), (True, (0.35, 0.8, 1.0))):
        for dx, dy, much in ((0, 0, 1.0), (1, 0, .4), (-1, 0, .4), (0, 1, .4), (0, -1, .4)):
            ok = (whose == flag) & (x + dx >= 0) & (x + dx < w) & (y + dy >= 0) & (y + dy < h)
            np.add.at(light, (y[ok] + dy, x[ok] + dx), np.array(colour, np.float32) * much * 0.9)
    picture.save(path, (255 * (1 - np.exp(-light))).astype(np.uint8))


talk, drawing = 0.0, 0.0
if me == 0 and FOLDER:
    os.makedirs(FOLDER, exist_ok=True)
comm.Barrier()
began = time.perf_counter()
mine_v += 0.5 * DT * pull(pos[first:last])
for frame in range(FRAMES):
    if me == 0 and FOLDER:
        t = time.perf_counter()
        draw(f"{FOLDER}/{frame:04d}.png")
        drawing += time.perf_counter() - t
    for _ in range(STEPS_A_FRAME):
        mine = pos[first:last] + DT * mine_v
        t = time.perf_counter()
        comm.Allgatherv(mine, [pos, counts, starts, MPI.FLOAT])
        talk += time.perf_counter() - t
        mine_v += DT * pull(pos[first:last])
took = time.perf_counter() - began
talk = comm.reduce(talk, root=0)
if me == 0:
    steps = FRAMES * STEPS_A_FRAME
    print(f"{STARS} stars on {all_of_us} cores: {steps} steps in {took:.1f} s, {1000 * took / steps:.0f} ms each, "
          f"{100 * talk / all_of_us / took:.0f}% of it talking and waiting; "
          f"{STARS * STARS * steps / took / 1e6:.0f} million pulls a second")

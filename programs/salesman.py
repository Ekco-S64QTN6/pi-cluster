"""The travelling salesman, by a tribe on every core: the shortest round trip through many towns.

    ./cluster run salesman.py [towns] [seconds]

Every core has a route of its own. It shakes it up a little, repairs it, and keeps the
result if it got shorter, over and over. First everyone works alone. Then they start
again from the same routes, but every few seconds each core tells the next one its best.
Same time, same work: does it help to talk? Writes salesman.png.
"""
import os
import sys
import time
from mpi4py import MPI
import numpy as np
import picture

TOWNS = int(sys.argv[1]) if len(sys.argv) > 1 else 200
SECONDS = float(sys.argv[2]) if len(sys.argv) > 2 else 40
TELL = 2.0                                           # seconds between two words with the neighbour

comm = MPI.COMM_WORLD
me, all_of_us = comm.Get_rank(), comm.Get_size()
towns = np.random.default_rng(42).random((TOWNS, 2))
apart = np.hypot(*(towns[:, None] - towns[None]).transpose(2, 0, 1)).astype(np.float32)


def length(route):
    return float(apart[route, np.roll(route, -1)].sum())


def repair(route):
    """While two roads cross somewhere, uncross them (known as 2-opt)."""
    while True:
        after = np.roll(route, -1)
        road = apart[route, after]
        gain = road[:, None] + road[None] - apart[route[:, None], route[None]] - apart[after[:, None], after[None]]
        np.fill_diagonal(gain, 0)                            # a road can't cross itself
        i, j = divmod(int(np.argmax(gain)), TOWNS)
        if gain[i, j] < 1e-5:
            return route
        i, j = min(i, j), max(i, j)
        route = route.copy()
        route[i + 1:j + 1] = route[i + 1:j + 1][::-1]


def shake(route, rng):
    """Cuts a stretch of the route in three and swaps the pieces: something `repair` can't undo by itself."""
    reach = min(50, TOWNS // 2)
    route = np.roll(route, -int(rng.integers(TOWNS)))
    a, b, c = np.sort(rng.choice(np.arange(1, reach), 3, replace=False))
    return np.concatenate([route[:a], route[b:c], route[a:b], route[c:]])


def search(route, talk):
    rng = np.random.default_rng([7, me, talk])
    best, much, tries = route, length(route), 0
    right, left = (me + 1) % all_of_us, (me - 1) % all_of_us
    for turn in range(int(SECONDS / TELL)):
        until = began + (turn + 1) * TELL
        while time.perf_counter() < until:
            new = repair(shake(best, rng))
            tries += 1
            if (l := length(new)) < much - 1e-6:
                best, much = new, l
        if talk:
            theirs = comm.sendrecv((much, best), dest=right, source=left)
            if theirs[0] < much:
                much, best = theirs
    return best, much, tries


first = repair(np.random.default_rng([1, me]).permutation(TOWNS))
starts = comm.gather(length(first), root=0)
if me == 0:
    print(f"{TOWNS} towns, {all_of_us} cores, {SECONDS:.0f} s each way. The first routes: {min(starts):.3f} to {max(starts):.3f}", flush=True)
shortest = None
for talk, name in ((0, "each for itself"), (1, "telling the neighbour")):
    comm.Barrier()
    began = time.perf_counter()
    route, much, tries = search(first, talk)
    every = comm.gather((much, tries, route), root=0)
    if me == 0:
        lengths = sorted(e[0] for e in every)
        print(f"{name:<22} best {lengths[0]:.3f}, middle {lengths[len(lengths) // 2]:.3f}, worst {lengths[-1]:.3f}; "
              f"{sum(e[1] for e in every):,} routes tried", flush=True)
        shortest = min([e for e in every] + ([shortest] if shortest else []), key=lambda e: e[0])

if me == 0:
    size = 900
    page = np.full((size, size, 3), (16, 18, 28), np.uint8)
    at = 40 + towns * (size - 80)
    for a, b in zip(shortest[2], np.roll(shortest[2], -1)):
        steps = np.linspace(0, 1, 2 + 2 * int(np.hypot(*(at[a] - at[b]))))[:, None]
        x, y = (at[a] * (1 - steps) + at[b] * steps).round().astype(int).T
        for d in (0, 1):
            page[y, x + d] = page[y + d, x] = (90, 200, 230)
    for x, y in at.round().astype(int):
        page[y - 3:y + 4, x - 3:x + 4] = (255, 170, 90)
    picture.save(os.path.join(os.environ.get("CLUSTER_OUT", "."), "salesman.png"), page)

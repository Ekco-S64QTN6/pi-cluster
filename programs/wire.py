"""What talking costs: a message to a core on the same board, and one to another board.

    ./cluster run wire.py

Two cores play ping-pong with bigger and bigger messages. This is the number
behind every other result here: a job is worth splitting when the work each core
does between two messages takes much longer than the message.
"""
import time
from mpi4py import MPI
import numpy as np

comm = MPI.COMM_WORLD
me = comm.Get_rank()
where = comm.allgather(MPI.Get_processor_name())
SIZES = [8, 1_000, 64_000, 1_000_000, 8_000_000]


def ping_pong(other, size):
    """Seconds for one message one way, the quickest of several rounds."""
    ball, best = np.zeros(size, np.uint8), 1e9
    rounds = 200 if size <= 1000 else 20 if size <= 64_000 else 5 if size <= 1_000_000 else 1
    for _ in range(5):
        began = time.perf_counter()
        for _ in range(rounds):
            if me == 0:
                comm.Send(ball, other)
                comm.Recv(ball, other)
            else:
                comm.Recv(ball, 0)
                comm.Send(ball, 0)
        best = min(best, (time.perf_counter() - began) / rounds / 2)
    return best


def words(seconds):
    return f"{1e6 * seconds:9.0f} us" if seconds < 0.01 else f"{1e3 * seconds:9.0f} ms"


near = next((r for r, w in enumerate(where) if r and w == where[0]), None)
far = next((r for r, w in enumerate(where) if w != where[0]), None)
times = {}
for name, other in (("same board", near), ("another board", far)):
    if other is not None and me in (0, other):
        times[name] = [ping_pong(other, s) for s in SIZES]
    comm.Barrier()

if me == 0:
    a = np.random.default_rng(1).random((300, 300))
    a @ a
    began = time.perf_counter()
    for _ in range(10):
        a @ a
    speed = 10 * 2 * 300 ** 3 / (time.perf_counter() - began)
    print(f"{'message':>10} " + "".join(f"{n:>28}" for n in times))
    for i, size in enumerate(SIZES):
        big = f"{size:,} B" if size < 1000 else f"{size // 1000:,} kB"
        print(f"{big:>10} " + "".join(f"{words(t[i])} {size / t[i] / 1e6:9.1f} MB/s" for t in times.values()))
    print(f"\none core does {speed / 1e9:.2f} billion calculations a second")
    if "another board" in times:
        hello = times["another board"][0]
        print(f"while the smallest message is on its way to another board, it could have done {speed * hello:,.0f}")
        if "same board" in times:
            print(f"a small message is {hello / times['same board'][0]:.0f} times as slow to another board as to a neighbour on the same one")

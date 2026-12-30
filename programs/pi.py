"""Pi on Pis: throw darts at a square and count those inside the circle.

    ./cluster run --boards 1 pi.py [darts]      one board alone
    ./cluster run pi.py [darts]                 all of them

The perfect case for a cluster: nobody has to talk until the very end, so three
boards should be nearly three times as fast as one. The darts are the total, shared out.
"""
import sys
import time
from mpi4py import MPI
import numpy as np

DARTS = int(float(sys.argv[1])) if len(sys.argv) > 1 else 240_000_000
THROW = 1_000_000                                    # at a time, so it fits the board's memory

comm = MPI.COMM_WORLD
me, all_of_us = comm.Get_rank(), comm.Get_size()
rng = np.random.default_rng([2026, me])              # everybody throws different darts
mine = DARTS // all_of_us

comm.Barrier()
began = time.perf_counter()
inside = 0
left = mine
while left > 0:
    n = min(left, THROW)
    x, y = rng.random(n, dtype=np.float32), rng.random(n, dtype=np.float32)
    inside += int(np.count_nonzero(x * x + y * y <= 1.0))
    left -= n
working = time.perf_counter() - began
total = comm.reduce(inside, op=MPI.SUM, root=0)      # the only time they talk
slowest = comm.reduce(working, op=MPI.MAX, root=0)
where = comm.gather(MPI.Get_processor_name(), root=0)

if me == 0:
    took = time.perf_counter() - began
    thrown = mine * all_of_us
    print(f"pi is about {4 * total / thrown:.6f}  (really 3.141593)")
    print(f"{thrown:,} darts from {all_of_us} cores on {', '.join(sorted(set(where)))}: "
          f"{took:.1f} s, {thrown / took / 1e6:.0f} million a second (talking took {took - slowest:.2f} s)")

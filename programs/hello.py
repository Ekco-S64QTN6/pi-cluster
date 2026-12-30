"""Every core says where it is.  ./cluster run hello.py"""
from mpi4py import MPI
me = MPI.COMM_WORLD
print(f"hello from core {me.rank + 1} of {me.size}, on {MPI.Get_processor_name()}", flush=True)

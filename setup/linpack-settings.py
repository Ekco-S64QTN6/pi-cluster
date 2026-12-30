"""Linpack's settings file: python3 linpack-settings.py SIZE BLOCK ROWSxCOLUMNS (each may be a list: 12000,13400)."""
import sys
n, nb, grids = sys.argv[1].split(","), sys.argv[2].split(","), [g.split("x") for g in sys.argv[3].split(",")]
print("Linpack\na cluster of Raspberry Pis\nHPL.out\n6")
print(len(n), "\n", " ".join(n), "\n", len(nb), "\n", " ".join(nb), "\n0\n", len(grids), "\n", " ".join(g[0] for g in grids), "\n", " ".join(g[1] for g in grids), "\n16.0", sep="")
print("1\n2\n1\n4\n1\n2\n1\n1\n1\n1\n1\n1\n2\n64\n0\n0\n1\n8")

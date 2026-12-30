#!/usr/bin/env bash
# Every parallel program, small, on four processes of one machine: do they run, and are the answers right?
#
#   tests/programs.sh        needs mpirun, mpi4py and numpy, such as on the head of a cluster
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/../programs"
CLUSTER_OUT=$(mktemp -d); CLUSTER_TEXTS=$(mktemp -d); export CLUSTER_OUT CLUSTER_TEXTS OPENBLAS_NUM_THREADS=1
trap 'rm -rf -- "$CLUSTER_OUT" "$CLUSTER_TEXTS"' EXIT
bad=0
# shellcheck disable=SC2001
try() {      # what must be in the output, then the program
    local want=$1 got; shift
    if got=$(timeout 100 mpirun --oversubscribe -n "${CORES:-4}" python3 "$@" 2>&1) && grep -qE -- "$want" <<< "$got"; then echo "ok      $*"
    else bad=1; echo "FAILED  $* (wanted: $want)"; sed 's/^/        /' <<< "$got" | tail -15; fi
}
try 'core 4 of 4'                       hello.py
try 'about 3\.14[0-3]'                  pi.py 4000000
try 'the two pictures are the same'     mandelbrot.py -0.5 0 3
try 'same world'                        life.py 240 20
try '400 stars on 4 cores'              galaxies.py 400 2 film
try 'calculations a second'             wire.py
try 'telling the neighbour +best'       salesman.py 40 4
try '4 cores looked at'                 learn.py 5 10
for f in 0000 0001; do [ -s "$CLUSTER_OUT/film/$f.png" ] || { bad=1; echo "FAILED  galaxies.py made no picture $f"; }; done
python3 - "$CLUSTER_OUT" <<'PY' || bad=1
import struct, sys, zlib
from pathlib import Path
want = {"mandelbrot.png": (1280, 720), "salesman.png": (900, 900), "learn.png": (984, 240), "film/0001.png": (1280, 720)}
for name, size in want.items():
    b = Path(sys.argv[1], name).read_bytes()
    at, data = 8, b""
    while at < len(b):
        n, kind = struct.unpack(">I4s", b[at:at + 8])
        assert zlib.crc32(b[at + 4:at + 8 + n]) == struct.unpack(">I", b[at + 8 + n:at + 12 + n])[0], name
        data += b[at + 8:at + 8 + n] if kind == b"IDAT" else b""
        at += 12 + n
    assert struct.unpack(">II", b[16:24]) == size and len(zlib.decompress(data)) == size[1] * (1 + 3 * size[0]), name
    assert len(set(zlib.decompress(data))) > 5, f"{name} is empty"
print("ok      the pictures are whole")
PY
# Search: every word counted once, whoever holds it, and the right page found
python3 - "$CLUSTER_TEXTS" <<'PY'
import random, sys
from pathlib import Path
r = random.Random(3)
for n in range(5):
    words = [r.choice("lamp river stone cloud ember fern gate moth".split()) + ("\n" if r.random() < .1 else "") for _ in range(4000 + 777 * n)]
    if n == 3:
        words[2500:2500] = "the zebra crossed the Überbrücke at noon".split()
    Path(sys.argv[1], f"text{n}.txt").write_text(" ".join(words), encoding="utf-8")
PY
try '[0-9.]+  text3: .*zebra crossed the Überbrücke at noon'  search.py "zebra überbrücke"
for n in 1 3 4; do
    mpirun --oversubscribe -n $n python3 -c '
import sys; sys.argv = ["search.py", "zebra"]
import contextlib, io
with contextlib.redirect_stdout(io.StringIO()): exec(open("search.py").read())
n = comm.reduce(sum(sizes)); z = comm.reduce(sum(t for _, t in index.get("zebra", ())))
if me == 0: print(n, z)'
done | sort | uniq -c | { read -r times words zebras; if [ "$times" = 3 ] && [ "$zebras" = 1 ] && [ "$words" = $((5 * 4000 + 777 * 10 + 7)) ]; then echo "ok      the same $words words on 1, 3 and 4 cores"; else bad=1; echo "FAILED  search counts words wrongly: $times $words $zebras"; exit 1; fi; } || bad=1
exit $bad

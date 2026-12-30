"""Your own search engine: every core keeps an index of its share of the texts.

    rsync -r my-texts/ node1:/srv/cluster/texts/          a folder of .txt files
    ./cluster run search.py "white whale"                 or without words, to ask one question after another

A question goes to all cores at once. Each looks through its own share, and the best answers
are put together: how the big ones do it, only with more boards. The trap is in the
middle: a rare word counts for more, and how rare it is only all shares together know.
"""
import os
import re
import sys
import time
from collections import Counter, defaultdict
from math import log
from pathlib import Path
from mpi4py import MPI

FOLDER = Path(os.environ.get("CLUSTER_TEXTS", "../texts"))
PIECE = 120                                          # words to a passage

comm = MPI.COMM_WORLD
me, all_of_us = comm.Get_rank(), comm.Get_size()
word = re.compile(r"[^\W_]+(?:'[^\W_]+)?")


def passages():
    """This core's share: a stretch of all the texts laid end to end. It reads only that, so nothing
    is sent over the wire twice."""
    paths = sorted(FOLDER.rglob("*.txt"))
    sizes = [p.stat().st_size for p in paths]
    first, last, start = sum(sizes) * me // all_of_us, sum(sizes) * (me + 1) // all_of_us, 0
    for path, size in zip(paths, sizes):
        a, b = max(first - start, 0), min(last - start, size)
        start += size
        if a >= b:
            continue
        with open(path, "rb") as f:
            a, b = (0 if x == 0 else size if x == size else next_word(f, x) for x in (a, b))
            f.seek(a)
            text = f.read(b - a).decode("utf-8", "replace").split()
        for i in range(0, len(text), PIECE):
            yield path.stem, " ".join(text[i:i + PIECE])


def next_word(f, at):
    """The first place from here on where a word begins, so no word is cut in two or counted twice."""
    f.seek(at)
    while (c := f.read(1)) and not c.isspace():
        at += 1
    return at


comm.Barrier()
began = time.perf_counter()
mine, index, sizes = [], defaultdict(list), []
for title, text in passages():
    count = Counter(w.lower() for w in word.findall(text))
    for w, times in count.items():
        index[w].append((len(mine), times))
    mine.append((title, text))
    sizes.append(sum(count.values()))
all_of_them = comm.allreduce(len(mine))
usual = comm.allreduce(sum(sizes)) / max(1, all_of_them)
if me == 0:
    if not all_of_them:
        print(f"no .txt files in {FOLDER.resolve()}", flush=True)
    else:
        print(f"{all_of_them:,} passages indexed by {all_of_us} cores in {time.perf_counter() - began:.1f} s", flush=True)
if not all_of_them:
    sys.exit(0)


def answer(question):
    asked = sorted({w.lower() for w in word.findall(question)})
    have = comm.allreduce(Counter({w: len(index.get(w, ())) for w in asked}))       # how rare is each word, everywhere?
    points = defaultdict(float)
    for w in asked:
        weight = log(1 + (all_of_them - have[w] + 0.5) / (have[w] + 0.5))
        for n, times in index.get(w, ()):
            points[n] += weight * times * 2.2 / (times + 1.2 * (0.25 + 0.75 * sizes[n] / usual))   # known as BM25
    best = sorted(points.items(), key=lambda p: (-p[1], p[0]))[:3]
    found = comm.gather([(p, me, n, *mine[n]) for n, p in best], root=0)
    return sorted((f for part in found for f in part), key=lambda f: (-f[0], f[1], f[2]))[:3] if me == 0 else None


def show(found, question, took):
    asked = {w.lower() for w in word.findall(question)}
    print(f"\n{question!r}: {1000 * took:.0f} ms")
    for points, _, _, title, text in found:
        words = text.split()
        hits = [i for i, w in enumerate(words) if {x.lower() for x in word.findall(w)} & asked]
        start = max(0, min(hits, default=0) - 6)
        print(f"  {points:5.1f}  {title}: ... {' '.join(words[start:start + 24])} ...")
    if not found:
        print("  nothing")


questions = sys.argv[1:]
while True:
    if questions:
        q = questions.pop(0)
    elif len(sys.argv) > 1:
        break
    else:
        try:
            q = comm.bcast(input("\nlook for: ") if me == 0 else None, root=0)
        except EOFError:
            q = comm.bcast("", root=0)
        if not q:
            break
    t = time.perf_counter()
    found = answer(q)
    if me == 0:
        show(found, q, time.perf_counter() - t)

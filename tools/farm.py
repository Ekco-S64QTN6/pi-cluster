"""Hands a pile of separate jobs to the boards, one at a time to whoever is free.

    ./cluster farm --save .opus 'opusenc --quiet {in} {out}' ~/Music/*.wav
    ./cluster farm --numbers 1-240 --save .png 'povray +I/srv/cluster/scene.pov +K{n} +O{out} -D'
    ./cluster farm 'tesseract {in} -' scans/*.png

    {in}    the job's file, on the board        {name}  its name without the ending
    {out}   where the result has to go          {n}     the job's number
Without {out}, what the command prints is the result. Results land in out/farm (or --out).

Pull a plug while it runs: the job goes back on the pile and another board does it. Stop it and start it
again: what is there already is not done twice.
"""
import argparse
import os
import re
import shlex
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from boards import ROOT, Board, Conf

TRIES = 3                   # of one job, on whichever board, before it is given up
A_LOST_BOARD_S = 10         # between two looks at a board that does not answer


@dataclass
class Job:
    n: int
    name: str
    source: "Path | None"
    result: Path
    tries: int = 0


def script(command: str, job: Job, save: str, limit: int) -> str:
    """What the board runs: the file comes in on stdin, the result goes out on stdout, nothing stays behind."""
    into = "in" + (job.source.suffix if job.source else "")
    out = "out" + save
    writes = "{out}" in command
    fill = {"in": f'"$PWD"/{shlex.quote(into)}', "out": f'"$PWD"/{shlex.quote(out)}', "n": str(job.n), "name": shlex.quote(job.name)}
    filled = re.sub(r"\{(in|out|n|name)\}", lambda m: fill[m[1]], command)
    return "\n".join([
        'd=$(mktemp -d) || exit 1; trap \'rm -rf -- "$d"\' EXIT; cd "$d" || exit 1',
        f"cat > {shlex.quote(into)}" if job.source else ":",
        f"timeout -k 10 {limit} nice -n 10 bash -c {shlex.quote(filled)} < /dev/null " + ("1>&2 || exit" if writes else "|| exit"),
        f"[ -s {shlex.quote(out)} ] || {{ echo 'it wrote no {{out}}' >&2; exit 1; }}; cat {shlex.quote(out)}" if writes else ":",
    ])


class Farm:
    def __init__(self, conf: Conf, boards: list[Board], jobs: list[Job], command: str, save: str, limit: int, patience: float):
        self.conf, self.boards, self.pile = conf, boards, jobs
        self.command, self.save, self.limit, self.patience = command, save, limit, patience
        self.total, self.out_now, self.began = len(jobs), 0, time.monotonic()
        self.done: dict[str, int] = {}
        self.given_up: list[tuple[Job, str]] = []
        self.lost: set[str] = set()
        self.lock = threading.Condition()

    def say(self, text: str) -> None:
        print(f"{time.strftime('%H:%M:%S')}  {text}", flush=True)

    def take(self) -> "Job | None":
        """The next job; waits while others still hold one that may come back; None when all is over."""
        with self.lock:
            while not self.pile and self.out_now:
                self.lock.wait()
            if not self.pile:
                return None
            self.out_now += 1
            return self.pile.pop(0)

    def give(self, job: Job, back: bool) -> None:
        with self.lock:
            self.out_now -= 1
            if back:
                self.pile.insert(0, job)
            self.lock.notify_all()

    def work(self, board: Board, socket: str) -> None:
        silent = 0.0
        while job := self.take():
            part = job.result.with_name(job.result.name + f".part-{board.name}-{threading.get_ident()}")
            try:
                with open(job.source or os.devnull, "rb") as src, open(part, "wb") as dst:
                    got = subprocess.run([*board.ssh("-o", f"ControlPath={socket}"), script(self.command, job, self.save, self.limit)],
                                         stdin=src, stdout=dst, stderr=subprocess.PIPE, check=False)
            except OSError as e:
                part.unlink(missing_ok=True)
                self.given_up.append((job, str(e)))
                self.give(job, back=False)
                continue
            if got.returncode == 0:
                part.replace(job.result)
                self.give(job, back=False)
                self.count(board, job)
                silent = 0.0
                continue
            part.unlink(missing_ok=True)
            why = (got.stderr.decode(errors="replace").strip().splitlines() or [f"it ended with {got.returncode}"])[-1]
            if got.returncode == 255 and board.run("true").returncode == 255:       # the board, not the job
                self.give(job, back=True)
                silent = self.wait_for(board, silent)
                if silent > self.patience:
                    return
                continue
            job.tries += 1
            again = job.tries < TRIES
            self.say(f"{job.name} went wrong on {board.label}: {why}" + ("" if again else ", given up"))
            if not again:
                self.given_up.append((job, why))
            self.give(job, back=again)

    def wait_for(self, board: Board, silent: float) -> float:
        with self.lock:
            first = board.name not in self.lost
            self.lost.add(board.name)
        if first:
            self.say(f"{board.label} does not answer; its work goes to the others")
        began = time.monotonic()
        while silent + time.monotonic() - began <= self.patience:
            with self.lock:
                if not self.pile and not self.out_now:
                    return self.patience + 1
            time.sleep(A_LOST_BOARD_S)
            if board.run("true").returncode == 0:
                with self.lock:
                    back = board.name in self.lost
                    self.lost.discard(board.name)
                if back:
                    self.say(f"{board.label} is back")
                return 0.0
        return self.patience + 1

    def count(self, board: Board, job: Job) -> None:
        with self.lock:
            self.done[board.label] = self.done.get(board.label, 0) + 1
            done = sum(self.done.values())
            each = (time.monotonic() - self.began) / done
            left = self.total - done - len(self.given_up)
        self.say(f"{done}/{self.total}  {job.name}  ({board.label})" + (f", about {each * left / 60:.0f} min to go" if each * left > 90 else ""))

    def run(self, slots: int) -> int:
        with tempfile.TemporaryDirectory(prefix="farm-") as room:
            threads = []
            for b in self.boards:
                socket = f"{room}/{b.name}"             # one connection per board, shared by its jobs
                subprocess.run([*b.ssh("-f", "-N", "-M", "-o", f"ControlPath={socket}")], stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                threads += [threading.Thread(target=self.work, args=(b, socket), daemon=True) for _ in range(slots)]
            try:
                for t in threads:
                    t.start()
                for t in threads:
                    t.join()
            except KeyboardInterrupt:
                print("\nStopped. Start it again to go on where it was.")
                return 130
            finally:
                for b in self.boards:
                    subprocess.run([*b.ssh("-O", "exit", "-o", f"ControlPath={room}/{b.name}")], stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        took = time.monotonic() - self.began
        shares = ", ".join(f"{who} {n}" for who, n in sorted(self.done.items()))
        print(f"\n{sum(self.done.values())} done in {took:.0f} s" + (f" ({shares})" if shares else ""))
        for job, why in self.given_up:
            print(f"  not done: {job.name}: {why}")
        if self.pile:
            print(f"  {len(self.pile)} not done: no board was left. Start it again to go on.")
        return 1 if self.given_up or self.pile else 0


def jobs_from(files: list[str], numbers: str, out: Path, save: str) -> list[Job]:
    if numbers:
        m = re.fullmatch(r"(\d+)-(\d+)", numbers)
        if not m or int(m[2]) < int(m[1]):
            raise SystemExit("--numbers wants a range such as 1-240")
        wide = len(m[2])
        return [Job(n, f"{n:0{wide}d}", None, out / f"{n:0{wide}d}{save}") for n in range(int(m[1]), int(m[2]) + 1)]
    jobs, taken = [], set()
    for n, f in enumerate(files, 1):
        p = Path(f)
        if not p.is_file():
            raise SystemExit(f"no file {f}")
        if p.stem in taken:
            raise SystemExit(f"two of the files are called {p.stem}: their results would overwrite each other")
        taken.add(p.stem)
        jobs.append(Job(n, p.stem, p, out / f"{p.stem}{save}"))
    return jobs


def main(conf: Conf, argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="cluster farm", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", help="what a board runs for each job")
    ap.add_argument("files", nargs="*", help="one job for each file")
    ap.add_argument("--numbers", default="", metavar="1-240", help="one job for each number, instead of files")
    ap.add_argument("--save", default=".txt", metavar=".EXT", help="the ending of the results (.txt)")
    ap.add_argument("--out", type=Path, default=ROOT / "out" / "farm", help="the folder for the results (out/farm)")
    ap.add_argument("--slots", type=int, default=conf.cores, help="jobs at a time on each board (one per core); fewer when they need much memory")
    ap.add_argument("--on", default="", metavar="BOARDS", help="only these, separated by commas (the workers)")
    ap.add_argument("--limit", type=int, default=3600, metavar="SECONDS", help="stop a job that takes longer (3600)")
    ap.add_argument("--patience", type=float, default=600, metavar="SECONDS", help="how long to wait for a board that went away (600)")
    a = ap.parse_args(argv)
    if bool(a.files) == bool(a.numbers):
        ap.error("give it files, or --numbers")
    if not re.fullmatch(r"\.[A-Za-z0-9.]+", a.save):
        ap.error("--save wants an ending such as .png")
    a.out.mkdir(parents=True, exist_ok=True)
    jobs = jobs_from(a.files, a.numbers, a.out, a.save)
    left = [j for j in jobs if not j.result.exists()]
    boards = [conf.find(b) for b in a.on.split(",")] if a.on else conf.workers
    if len(left) < len(jobs):
        print(f"{len(jobs) - len(left)} of {len(jobs)} are in {a.out} already")
    if not left:
        return 0
    print(f"{len(left)} jobs for {', '.join(b.label for b in boards)}, {a.slots} at a time each; results in {a.out}")
    return Farm(conf, boards, left, a.command, a.save, a.limit, a.patience).run(max(1, a.slots))

"""cluster.conf as Python sees it, and how to reach a board."""
import os
import shlex
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
#: A board that stops answering is noticed in 15 seconds, so nothing here waits for a pulled plug forever.
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", "-o", "LogLevel=ERROR",
       "-o", "ServerAliveInterval=5", "-o", "ServerAliveCountMax=3", "-o", "StrictHostKeyChecking=accept-new"]


class ConfError(Exception):
    """cluster.conf is missing or doesn't add up."""


@dataclass(frozen=True)
class Board:
    name: str
    address: str
    nickname: str
    login: str

    @property
    def label(self) -> str:
        return self.nickname or self.name

    def ssh(self, *options: str) -> list[str]:
        return [*SSH, "-o", f"HostKeyAlias={self.name}", *options, f"{self.login}@{self.address}"]

    def run(self, command: str, **how) -> subprocess.CompletedProcess:
        how = {"capture_output": True, "text": True, "stdin": subprocess.DEVNULL} | how
        if "input" in how:
            how.pop("stdin")
        return subprocess.run([*self.ssh(), command], check=False, **how)


@dataclass
class Conf:
    boards: list[Board]
    workers: list[Board]
    cores: int
    shared: str
    text: str
    rest: dict = field(default_factory=dict)

    @property
    def head(self) -> Board:
        if not self.workers:
            raise ConfError("WORKERS is empty in cluster.conf, so there is no head to start a job on")
        return self.workers[0]

    def find(self, name: str) -> Board:
        for b in self.boards:
            if name in (b.name, b.nickname) and name:
                return b
        raise ConfError(f"no board called {name!r}; there are {', '.join(b.name for b in self.boards)}")


def load(path: "Path | str | None" = None) -> Conf:
    path = Path(path or os.environ.get("CLUSTER_CONF") or ROOT / "cluster.conf")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        raise ConfError(f"no {path} yet. Make one: cp cluster.example.conf cluster.conf, then change what differs") from None
    v = {}
    for number, line in enumerate(text.splitlines(), 1):
        try:
            words = shlex.split(line, comments=True)
        except ValueError as e:
            raise ConfError(f"{path.name}, line {number}: {e}") from None
        if not words:
            continue
        name, equals, value = words[0].partition("=")
        if len(words) > 1 or not equals or not name.isidentifier():
            raise ConfError(f'{path.name}, line {number}: not of the form NAME="value"')
        v[name] = value
    missing = [k for k in ("BOARDS", "ADDRESSES", "WORKERS", "LOGIN", "SHARED") if k not in v]
    if missing:
        raise ConfError(f"{path.name} lacks {', '.join(missing)}")
    names, where, called = v["BOARDS"].split(), v["ADDRESSES"].split(), v.get("NICKNAMES", "").split()
    if len(names) != len(where) or called and len(called) != len(names):
        raise ConfError(f"{path.name}: {len(names)} boards, {len(where)} addresses, {len(called)} nicknames")
    boards = [Board(n, a, c, v["LOGIN"]) for n, a, c in zip(names, where, called or [""] * len(names), strict=True)]
    conf = Conf(boards, [], int(v.get("CORES", "4")), v["SHARED"].rstrip("/"), text, v)
    conf.workers = [conf.find(w) for w in v["WORKERS"].split()]
    return conf

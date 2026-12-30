#!/usr/bin/env python3
"""Who is in charge? The boards elect a leader, and elect another when it goes silent.

    ./cluster workers python3 /srv/cluster/programs/election.py node1 node2 node3

Not an MPI program: MPI gives up when a board dies, and here that is the point. Let it run and pull
a network cable. A leader is only a leader with more than half of all votes, so two
halves of a broken network can't each have one. This is the first part of Raft
(https://raft.github.io), the method under much of what is called the cloud.

    --seconds 90     how long it runs
    --nap 20         no cable at hand: whoever has led for 20 seconds goes deaf and dumb for 8
"""
import argparse
import json
import random
import socket
import time

PORT, BEAT, LEAST, MOST = 4860, 0.25, 1.0, 2.0       # seconds: a leader's sign of life, and how long to miss it

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("boards", nargs="+", help="all of them, this one too; name or name:port")
ap.add_argument("--me", default=socket.gethostname(), help="which one this is (its own name)")
ap.add_argument("--seconds", type=float, default=90)
ap.add_argument("--nap", type=float, default=0)
a = ap.parse_args()
if a.me not in a.boards:
    ap.error(f"this is {a.me}, which is not one of {', '.join(a.boards)}")
others = [b for b in a.boards if b != a.me]
half = len(a.boards) // 2                            # more votes than this and you lead


def where(board):
    host, _, port = board.partition(":")
    return host, int(port or PORT)


wire = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
wire.bind(("", where(a.me)[1]))
began = time.monotonic()
term, role, leader, voted, votes = 0, "follower", None, None, set()
heard, patience, last_beat, nap_until, led_since = began, random.uniform(LEAST, MOST), 0.0, 0.0, 0.0


def say(text):
    print(f"{time.monotonic() - began:6.1f} s  {text}", flush=True)


def send(board, kind, **more):
    try:
        wire.sendto(json.dumps({"kind": kind, "from": a.me, "term": term, **more}).encode(), where(board))
    except OSError:                                  # its cable is out, or ours
        pass


def newer(seen):
    """Somebody is in a later term than this board knew: whatever it was, it isn't any more."""
    global term, role, leader, voted
    if role == "leader":
        say(f"term {seen} has begun without me, so I am not the leader any more")
    term, role, leader, voted = seen, "follower", None, None


say(f"{a.me} is here; {half + 1} of {len(a.boards)} votes make a leader")
while (now := time.monotonic()) - began < a.seconds:
    napping = now < nap_until
    if a.nap and role == "leader" and not napping and now - led_since > a.nap:
        say("I go deaf and dumb for 8 seconds")
        nap_until, led_since, napping = now + 8, now + 8, True
    if role == "leader" and not napping and now - last_beat > BEAT:
        last_beat = now
        for b in others:
            send(b, "alive")
    if role != "leader" and now - heard > patience:
        if leader:
            say(f"nothing from {leader} for {now - heard:.1f} s")
        term, role, leader, voted, votes = term + 1, "candidate", None, a.me, {a.me}
        heard, patience = now, random.uniform(LEAST, MOST)           # random, so two rarely stand at the same moment
        say(f"term {term}: I ask for votes")
        for b in others:
            send(b, "vote for me")
    wire.settimeout(0.05)
    try:
        said = json.loads(wire.recvfrom(1000)[0])
        kind, who, theirs = said["kind"], said["from"], int(said["term"])
    except (OSError, ValueError, KeyError, TypeError):
        said = None
    if said and not napping and who in others:
        if theirs > term:
            newer(theirs)
        if kind == "vote for me":
            yes = theirs == term and voted in (None, who)
            if yes:
                voted, heard = who, time.monotonic()
            send(who, "my vote", yes=yes)
        elif kind == "my vote" and role == "candidate" and theirs == term and said.get("yes"):
            votes.add(who)
        elif kind == "alive" and theirs == term:
            if leader != who:
                say(f"term {term}: {who} leads")
            role, leader, heard = "follower", who, time.monotonic()
    if role == "candidate" and len(votes) > half:
        role, leader, last_beat, led_since = "leader", a.me, 0.0, time.monotonic()
        say(f"term {term}: I LEAD, with the votes of {', '.join(sorted(votes))}")
say("done" + ("" if time.monotonic() < nap_until else f"; {leader} leads" if leader else "; nobody leads"))

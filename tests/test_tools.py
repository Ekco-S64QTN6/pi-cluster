"""No boards needed:  python3 -m unittest discover tests"""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import boards  # noqa: E402
import farm  # noqa: E402

loader = importlib.machinery.SourceFileLoader("cluster_command", str(ROOT / "cluster"))
sys.dont_write_bytecode = True
cluster = importlib.util.module_from_spec(importlib.util.spec_from_loader("cluster_command", loader))
loader.exec_module(cluster)

CONF = 'BOARDS="a b c"\nADDRESSES="10.42.0.11 10.42.0.12 10.42.0.13"\nNICKNAMES="ada bo cy"\nWORKERS="a b"\nLOGIN="pi"\nSHARED="/srv/cluster"\n'

#: Runs what a board would run, here. A board with a file called down-ADDRESS beside it doesn't answer, and
#: one with a file called dies-ADDRESS goes away while it works on its next job.
FAKE_SSH = r'''#!/bin/bash
here=$(dirname "$0"); for a; do case "$a" in pi@*) board=${a#pi@};; esac; done
[[ " $* " != *" -M "* && " $* " != *" -O "* ]] || exit 0
[ ! -e "$here/down-$board" ] || exit 255
case "${!#}" in *systemctl*)                          # noted down, never done
    echo "$board ${!#}" >> "$here/told"; [ -e "$here/stubborn-$board" ] || touch "$here/down-$board"; exit 0;; esac
if [ -e "$here/dies-$board" ] && [ "${!#}" != true ]; then
    mv "$here/dies-$board" "$here/down-$board"; echo half a resu; exit 255
fi
exec bash -c "${!#}"
'''


def conf_from(text):
    with tempfile.NamedTemporaryFile("w", suffix=".conf") as f:
        f.write(text)
        f.flush()
        return boards.load(f.name)


class TheConfig(unittest.TestCase):
    def test_the_example_is_complete(self):
        c = boards.load(ROOT / "cluster.example.conf")
        self.assertEqual([b.address for b in c.boards][:2], ["10.42.0.11", "10.42.0.12"])
        self.assertEqual((c.head.name, len(c.workers), c.cores), ("node1", 4, 4))

    def test_shell_and_python_read_the_same(self):
        said = subprocess.run(["bash", "-c", f'. {ROOT}/setup/common.sh; echo "${{boards[*]}}|${{addresses[*]}}|$(place_of bo)|$SHARED"'],
                              env=os.environ | {"CLUSTER_CONF": self.write(CONF)}, capture_output=True, text=True, check=True).stdout
        c = conf_from(CONF)
        self.assertEqual(said.strip(), f"{' '.join(b.name for b in c.boards)}|{' '.join(b.address for b in c.boards)}|1|{c.shared}")

    def write(self, text):
        f = tempfile.NamedTemporaryFile("w", suffix=".conf", delete=False)
        self.addCleanup(os.unlink, f.name)
        with f:
            f.write(text)
        return f.name

    def test_names_and_nicknames(self):
        c = conf_from(CONF)
        self.assertIs(c.find("bo"), c.find("b"))
        with self.assertRaisesRegex(boards.ConfError, "no board called 'zed'"):
            c.find("zed")

    def test_what_does_not_add_up_is_said(self):
        for change, says in (((" 10.42.0.13", ""), "3 boards, 2 addresses"), (("ada bo cy", "ada"), "1 nicknames"),
                             (('LOGIN="pi"\n', ""), "lacks LOGIN"), (('WORKERS="a b"', 'WORKERS="a x"'), "'x'"),
                             (('LOGIN="pi"', 'LOGIN = "pi"'), "line 5"), (('LOGIN="pi"', 'LOGIN="pi'), "line 5")):
            with self.subTest(says), self.assertRaisesRegex(boards.ConfError, says):
                conf_from(CONF.replace(*change))
        with self.assertRaisesRegex(boards.ConfError, "cp cluster.example.conf"):
            boards.load("/nowhere/cluster.conf")


class TheStatus(unittest.TestCase):
    def test_power_in_words(self):
        for bits, says in ((0, "good"), (0x50000, "power dipped, was slowed down earlier"), (0x50005, "TOO LITTLE POWER, SLOWED DOWN"), (0x80000, "got hot earlier")):
            self.assertEqual(cluster.power(bits), says)

    def test_a_reading(self):
        r = cluster.reading("cpu  100 0 100 700 100 0 0 0 0 0\ncpu  150 0 150 750 100 0 0 0 0 0\n7384.61 28000.13\n53692\n"
                            "MemTotal: 926000 kB\nMemAvailable: 770048 kB\nthrottled=0x50000\nfrequency(48)=1200126000\n 24000M\n")
        self.assertEqual((r["cpu"], r["mhz"], r["power"], r["mem"], round(r["temp"], 1), round(r["card"])), (100 * 100 / 150, 1200, 0x50000, 752, 53.7, 23))
        self.assertEqual([cluster.ago(s) for s in (59, 3700, 200000)], ["0 min", "1 h 1 min", "2 d 7 h"])


class FakeBoards(unittest.TestCase):
    def setUp(self):
        room = tempfile.TemporaryDirectory()
        self.addCleanup(room.cleanup)
        self.room = Path(room.name)
        (self.room / "bin").mkdir()
        (self.room / "bin/ssh").write_text(FAKE_SSH)
        (self.room / "bin/ssh").chmod(0o755)
        old = os.environ["PATH"], farm.A_LOST_BOARD_S
        os.environ["PATH"], farm.A_LOST_BOARD_S = f"{self.room}/bin:{old[0]}", 0.1

        def back():
            os.environ["PATH"], farm.A_LOST_BOARD_S = old
        self.addCleanup(back)


class TheFarm(FakeBoards):
    def farm(self, *argv):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = farm.main(conf_from(CONF), ["--out", str(self.room / "out"), *argv])
        return code, said.getvalue()

    def results(self):
        return {p.name: p.read_text() for p in (self.room / "out").iterdir()}

    def test_files_in_and_results_out(self):
        names = ["plain", "two words", "quote's $(touch oops)"]
        for n in names:
            (self.room / f"{n}.src").write_text(f"text of {n}")
        code, said = self.farm("--save", ".up", "tr a-z A-Z < {in} > {out}; echo chatter", *(str(self.room / f"{n}.src") for n in names))
        self.assertEqual((code, self.results()), (0, {f"{n}.up": f"text of {n}".upper() for n in names}), said)

    def test_numbers_and_printed_results(self):
        code, _ = self.farm("--numbers", "8-11", "echo $(( {n} * 2 )) {name}")
        self.assertEqual((code, self.results()), (0, {f"{n:02d}.txt": f"{2 * n} {n:02d}\n" for n in range(8, 12)}))

    def test_a_board_that_dies_costs_nothing(self):
        (self.room / "bin/dies-10.42.0.12").touch()
        code, said = self.farm("--patience", "0.3", "--numbers", "1-9", "--slots", "1", "sleep 0.05; echo {n}")
        self.assertEqual((code, self.results()), (0, {f"{n}.txt": f"{n}\n" for n in range(1, 10)}), said)
        self.assertIn("bo does not answer", said)

    def test_no_board_left_then_going_on(self):
        for board in ("11", "12"):
            (self.room / f"bin/down-10.42.0.{board}").touch()
        code, said = self.farm("--patience", "0.2", "--numbers", "1-3", "echo {n}")
        self.assertEqual((code, self.results()), (1, {}))
        self.assertIn("3 not done", said)
        (self.room / "bin/down-10.42.0.11").unlink()
        (self.room / "out/2.txt").write_text("done before")
        code, said = self.farm("--patience", "0.2", "--numbers", "1-3", "echo {n}")
        self.assertEqual((code, self.results()), (0, {"1.txt": "1\n", "2.txt": "done before", "3.txt": "3\n"}), said)

    def test_a_job_that_cannot_work_is_given_up_and_named(self):
        for command in ("[ {n} != 2 ] && echo {n} || { echo the reason >&2; exit 3; }", "[ {n} != 2 ] && echo {n} > {out} || true"):
            with self.subTest(command):
                code, said = self.farm("--numbers", "1-3", command)
                self.assertEqual((code, sorted(self.results())), (1, ["1.txt", "3.txt"]), said)
                self.assertRegex(said, r"not done: 2: (the reason|it wrote no \{out\})")


class SwitchingOff(FakeBoards):
    def off(self, *argv):
        said = io.StringIO()
        with contextlib.redirect_stdout(said), unittest.mock.patch.object(cluster.time, "sleep"):
            code = cluster.down(conf_from(CONF), [*argv], "poweroff")
        told = self.room / "bin/told"
        return code, said.getvalue(), told.read_text().splitlines() if told.exists() else []

    def test_the_head_goes_last(self):
        code, said, told = self.off("--yes")
        self.assertEqual((code, sorted(told[:2]), told[2]), (0, [f"10.42.0.{n} sudo systemctl poweroff" for n in (12, 13)], "10.42.0.11 sudo systemctl poweroff"), said)

    def test_only_with_a_yes(self):
        with unittest.mock.patch("builtins.input", return_value="no"):
            self.assertEqual(self.off()[::2], (1, []))

    def test_the_head_stays_while_another_is_still_on(self):
        (self.room / "bin/stubborn-10.42.0.12").touch()
        with unittest.mock.patch.object(cluster.time, "monotonic", side_effect=range(0, 9000, 25)):
            code, said, told = self.off("--yes")
        self.assertEqual((code, len(told)), (1, 2))
        self.assertIn("STILL ON: bo", said)


class TheElection(unittest.TestCase):
    def test_one_leader_a_term_and_a_new_one_when_it_dies(self):
        ports = []
        for _ in range(3):
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.bind(("127.0.0.1", 0))
                ports.append(s.getsockname()[1])
        names = [f"127.0.0.1:{p}" for p in ports]
        logs = [tempfile.TemporaryFile("w+") for _ in names]
        for log in logs:
            self.addCleanup(log.close)
        runs = [subprocess.Popen([sys.executable, str(ROOT / "programs/election.py"), *names, "--me", n, "--seconds", "14"], stdout=log)
                for n, log in zip(names, logs)]

        def leaders():
            found = []
            for n, log in zip(names, logs):
                log.seek(0)
                found += [(int(t), n) for t in re.findall(r"term (\d+): I LEAD", log.read())]
            return sorted(found)
        try:
            until = time.monotonic() + 8
            while not leaders() and time.monotonic() < until:
                time.sleep(0.1)
            first = leaders()[-1]
            runs[names.index(first[1])].kill()
            while leaders()[-1] == first and time.monotonic() < until + 5:
                time.sleep(0.1)
        finally:
            for r in runs:
                r.kill()
                r.wait()
        won = leaders()
        self.assertGreater(won[-1][0], first[0])
        self.assertNotEqual(won[-1][1], first[1])
        self.assertEqual(len({t for t, _ in won}), len(won), f"two leaders in one term: {won}")


class TheScripts(unittest.TestCase):
    def test_a_strange_machine_is_left_alone(self):
        got = subprocess.run(["bash", "-s"], input=CONF + (ROOT / "setup/setup-node.sh").read_text(), capture_output=True, text=True, check=False)
        self.assertEqual(got.returncode, 1)
        self.assertIn("which cluster.conf does not name", got.stderr)

    def test_only_a_removable_usb_card_counts(self):
        disks = "sda ata 0 4000787030016 disk\nsdb usb 1 31914983424 disk\nsdc usb 0 2000398934016 disk\nnvme0n1 nvme 0 1000204886016 disk\nsdd usb 1 2000398934016 disk\n"
        got = subprocess.run(["bash", "-c", f". {ROOT}/setup/flash-card.sh; could_be_the_card"], input=disks, capture_output=True, text=True,
                             env=os.environ | {"CLUSTER_CONF": str(ROOT / "cluster.example.conf")}, check=True)
        self.assertEqual(got.stdout, "sdb\n")


if __name__ == "__main__":
    unittest.main()

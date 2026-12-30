# Working on this project

A public resource for anybody with a few Raspberry Pis. It has to make sense to somebody who has never met us.

- **Nothing personal in it.** No real addresses, hardware numbers, names of our boards or what we use them for. Those are in
  `cluster.conf` (git-ignored, here a link to somewhere else). Examples use `node1` to `node4` and `10.42.0.x`. Before a commit:
  `git diff --cached | grep -iE '10\.0\.0\.|([0-9a-f]{2}:){5}'` should print nothing.
- **`cluster.conf` is the only place for settings,** read by shell (`setup/common.sh`) and Python (`tools/boards.py`) alike. A new
  setting goes into `cluster.example.conf` with a line that explains it, and gets a default so older files go on working.
- **Numbers in the guides are measured,** on the boards, with the command that made them. An idea nobody tried is not called tested.
- **Measure alone.** Two jobs on the boards at once spoil each other's times. Look at `./cluster status` first.
- **A script that changes a board can run twice** and changes nothing the second time. Boards outside `WORKERS` are left alone.
- **Plain words.** Say what a program shows in its first line, what to look for after that. NumPy, MPI and Python's own library are
  enough for `programs/`; the command and `tools/` use only Python's own library.
- Checks: `python3 -m unittest discover tests`, `tests/programs.sh` on the head, `shellcheck -x setup/*.sh tools/*.sh tests/*.sh`.

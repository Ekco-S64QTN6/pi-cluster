# When something is wrong

`./cluster status` first. Most of these happened to us.

| What you see | What it usually is |
|:--|:--|
| **Everything is slow, or the Linpack score dropped** | One board is short on power and runs at half speed; the others wait for it. `status` names it. Swap the cable, then the charger port ([more](build.md#power-is-the-part-that-goes-wrong)) |
| **The red light blinks off** | The same |
| `answers, but your key is not let in` | Your key isn't loaded: `ssh-add`. After each restart of your computer, once |
| `sudo: a password is required` | The card was made with the Imager. One line on that board ends it ([setup, step 3](setup.md#3-write-the-cards)) |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | You wrote a new card for that board. `ssh-keygen -R node2`, and the same for its address |
| **The boards lost the internet after an update of your computer** (network B) | Your computer replaced its running kernel and can't load the part that shares the connection. Restart it |
| **A board gets no address** (network B) | Your computer's firewall ([setup, step 2](setup.md#2-pick-a-network)), or `dnsmasq` isn't installed |
| **A parallel job is slower than one core** | Too many threads: the usual OpenBLAS starts four per process. `./cluster run` sets `OPENBLAS_NUM_THREADS=1`, and `setup` installs the one-thread kind. Do the same if you start `mpirun` yourself |
| **A job hangs at the start** | MPI chose the wrong network, often because Docker or Wi-Fi added one. Add `--mca btl_tcp_if_include 10.42.0.0/24` (your own range) to `mpirun` |
| **A job hangs, or is killed, halfway** | Out of memory. 1 GB for four processes and the system is not much: try fewer (`./cluster run --cores 2 …`) |
| **MPI stops the whole job when one board dies** | That is how it works. For work that has to survive, use `./cluster farm`, or see [`election.py`](../programs/election.py) |
| **The clock is wrong** | Pis have no clock battery. They ask the internet at each start, and guess when there is none |
| **The shared folder is empty or hangs on the workers** | The head is off. It comes back by itself when the head does |
| **The logs are gone after a restart** | On purpose: they live in memory to spare the card. Copy what you want to keep |
| **A board is dead** | Another card first, then another cable. It is hardly ever the board |

Reading the power number yourself, on a board: `vcgencmd get_throttled`. `0x0` is perfect. The low digits are now (`1` too little
power, `4` slowed down, `8` hot); the same digits four places further up, as in `0x50000`, mean it happened since the last start.

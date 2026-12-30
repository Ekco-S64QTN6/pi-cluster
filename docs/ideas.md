# What to do with four Pis

Four small computers on a switch are slower than the laptop you are reading this on. So the good projects are the ones where
**four separate machines** is the point: things you can unplug, put in four different rooms, give four different jobs, or load up
with work for a week without minding.

**How to read this.** *Tested* means we ran it on our four Pi 3Bs. Everything else is an idea: what we checked is that the
software exists for these boards. *apt* means it is in Raspberry Pi OS (Debian 13) and installs with one command. Times are
guesses: an evening, a weekend, a month of tinkering.

**Will it work well?** Ask how much the boards have to tell each other. Between two Pi 3Bs a message takes a quarter of a
millisecond and data moves at 11.7 MB/s; [the evenings](evenings.md) show what that does. And there is 1 GB of memory, of which
about 750 MB is free.

- [Our ten favourites](#our-ten-favourites)
- [Break it on purpose](#break-it-on-purpose)
- [Your own little internet](#your-own-little-internet)
- [Four places at once](#four-places-at-once)
- [Work through the night](#work-through-the-night)
- [Real science software](#real-science-software)
- [Things for the house](#things-for-the-house)
- [Games, music and lights](#games-music-and-lights)
- [Very small AI](#very-small-ai)
- [Other ways to run a cluster](#other-ways-to-run-a-cluster)
- [For a class, a club or a family](#for-a-class-a-club-or-a-family)
- [Write it yourself](#write-it-yourself)
- [What not to do](#what-not-to-do)

## Our ten favourites

| | Project | Why this one |
|:--|:--|:--|
| 1 | [Pull the plug and watch](#break-it-on-purpose) | The best thing four boards can teach, and it takes ten minutes to start |
| 2 | [Your own little internet](#your-own-little-internet) | Root server, names, routes and mail, all of it yours, one part on each board |
| 3 | [Where did that sound come from?](#four-places-at-once) | A clap in a room, found by four microphones and good clocks |
| 4 | [Render a film overnight](#work-through-the-night) | Close to four times as fast with four boards, and there is something to show for it |
| 5 | [A week for science](#work-through-the-night) | Real projects that take ARM boards |
| 6 | [Listen to the sky](#four-places-at-once) | Aircraft, weather balloons, ships and door sensors, a radio for each |
| 7 | [One world on four boards](#games-music-and-lights) | A text adventure where walking north moves you to another computer |
| 8 | [The four-voice machine](#games-music-and-lights) | Four speakers, four clocks that never quite agree |
| 9 | [A new kind of nothing breaks](#write-it-yourself) | A file cut in four, of which any three pieces will do |
| 10 | [The queue](#for-a-class-a-club-or-a-family) | How a real computing centre shares one machine between many people |

## Break it on purpose

Most of what is called the cloud is an answer to one question: what happens when a computer dies? On rented machines you
can only simulate that. You have cables.

- **Pull the plug on the leader.** *Tested:* [`election.py`](../programs/election.py). Three boards elect one of them. Pull its
  network cable, and within two seconds the others have a new one. Put it back, and it finds out that the world moved on.
- **A web page that won't go away.** Two or three boards serve the same page behind one address that moves by itself when a
  board dies (`keepalived`, *apt*). Hold down refresh, pull a cable, count the seconds. *Evening.*
- **Docker Swarm.** Tell it "three copies of this, always", then unplug a board and watch the copies move. Built into Docker
  (*apt*: `docker.io`), much lighter than Kubernetes. Make three boards managers, not two or four:
  [Docker's guide](https://docs.docker.com/engine/swarm/admin_guide/) asks for an odd number. *Evening.*
- **A file that survives a board.** GlusterFS (*apt*) keeps copies of every file on several boards. Write to it while you pull a
  plug, then see how it catches up. *Weekend.*
- **A database that agrees with itself.** `etcd` (*apt*) keeps the same small table on three boards and refuses to answer when it
  can't be sure. Find out exactly when it refuses. *Evening.*
- **Cut the network in half,** without a cable: a firewall rule per pair of boards. Two against two is the interesting one. With four
  boards neither half has a majority, so everything stops, which is why these systems like odd numbers. *Evening.*
- **A bad line.** `sudo tc qdisc add dev eth0 root netem delay 200ms loss 5%` turns your switch into a satellite link. Which of your
  programs still work? (`sudo tc qdisc del dev eth0 root` ends it.) *Evening.*
- **A lying clock.** Set one board an hour ahead and see what falls over. More than you'd think. *Evening.*
- **The gremlin.** A script that does one bad thing every night at a random time: kills a program, fills a disk, restarts a board. In
  the morning: did anything you care about stop, and how would you have known? *Weekend, then a month.*
- **The drill.** Pick a board, wipe its card, and time yourself until it is back in the cluster. Ours needs two scripts. *Evening.*

## Your own little internet

Four boards are just enough for a whole internet in miniature, and nothing explains the real one better.

- **Names.** Board 1 is the root. Board 2 looks after `.pi`. Board 3 holds `yourname.pi` and a web page. Board 4 does what your
  provider's server does: it knows nothing except where the root is, and asks its way down. `nsd` for the first three and `unbound`
  for the last (both *apt*). Then watch one lookup with `dig +trace`. *Weekend.*
- **Routes.** Every board is a provider with its own addresses, and they tell each other what they can reach, in the language the real
  ones use (BGP, with `frr` or `bird2`, *apt*). Join them in a ring with tunnels, cut one, and watch the traffic go round the other way.
  Then let one of them claim addresses that aren't its own, which has taken down parts of the real thing. *Weekend.*
- **Mail and certificates.** Two domains that can write to each other, and your own authority that vouches for them. *Weekend.*
- **A private network over a public one.** `wireguard` (*apt*) between all four, so they'd stay one cluster with one of them at a friend's
  house. *Evening.*

## Four places at once

Here one fast computer can't help you at all.

- **Where did that sound come from?** A cheap USB microphone on each board, one in each corner. Clap. The sound reaches each at a
  slightly different time, and from the differences you can work out where it was. Sound travels 34 cm in a millisecond, so the clocks
  have to agree to well under one; `chrony` (*apt*) on a quiet local network does that. *Month.*
- **The best clock in the house.** A GPS receiver with a pulse output makes one board a time server for the rest; one
  [Pi 3 project](https://github.com/rascol/Raspberry-Pi-PPS-Client) reports about two microseconds. Goes well with the last one. *Weekend.*
- **Frozen in the air.** Four cameras around a table, all firing at the same instant while somebody drops an egg. Four pictures make a
  short walk around a frozen moment. *Weekend.*
- **Listen to the sky.** A cheap radio stick on each: aircraft with `readsb` (*apt*; [FlightAware](https://www.flightaware.com/adsb/piaware/build)
  has a ready-made kit), pagers and digital modes with `multimon-ng` (*apt*), weather balloons, ships. Move the boards to the best windows;
  the network brings it back together. *Weekend each. Check what you may listen to where you live.*
- **Four rooms.** Temperature, damp, light and noise, a sensor for a few dollars on each, sent with `mosquitto` (*apt*) to one that draws
  the week. When does the house wake up? *Weekend.*
- **Who shook the shelf?** A small motion sensor on each board. A slammed door is felt on all four at slightly different times. With luck you
  catch a real earthquake. *Month.*

## Work through the night

`./cluster farm` (*tested*) takes a pile of separate jobs and hands them out one by one. Pull a plug and the job goes to another
board. Anything that is many small pieces works, close to four times as fast on four boards.

- **Render a film.** POV-Ray (*apt*) makes pictures from a text file. Describe a scene, move something a little with each frame:
  `./cluster farm --numbers 1-240 --save .png 'povray +I/srv/cluster/scene.pov +K{n} +O{out} -D'`. 240 pictures are ten seconds. *Weekend.*
- **Fractal flames.** `flam3` (*apt*) is the engine behind the Electric Sheep screensaver. *Tested:* a 15-second loop, 360 frames, on three
  boards in 5.5 hours.
- **Read a shoebox of paper.** Scan old letters, then `./cluster farm 'tesseract {in} -' scans/*.png` (*apt*: `tesseract-ocr`), and use
  [`search.py`](../programs/search.py) on the result. *Evening.*
- **A week for science.** [BOINC](https://boinc.berkeley.edu/projects.php) hands your boards pieces of real research. On its list,
  Einstein@Home (pulsars), MilkyWay@home, Asteroids@home, PrimeGrid, Rosetta@home (proteins) and World Community Grid take Linux on ARM.
  Some of their jobs want more than 1 GB, so try a few. *Evening.*
- **A chess tournament.** Stockfish (*apt*) against itself, thousands of short games. Is your favourite opening any good? What is a knight
  worth? *Weekend.*
- **Hunt for bugs.** AFL++ (*apt*) feeds a program broken input, millions of times, until something cracks. Each core hunts by itself and they
  swap finds through the shared folder. Point it at something you wrote. *Weekend, then leave it on.*
- **Odd creatures in the Game of Life.** Start from random soup, let it settle, keep whatever lived longest. A small change to
  [`life.py`](../programs/life.py). *Weekend.*
- **Build things.** `distcc` (*apt*) spreads the compiling of a big C program over all boards. *Evening.*

## Real science software

These are the programs real research clusters run. They use the MPI that `./cluster setup` installed, and all are *apt*.

- **LAMMPS** and **GROMACS**: atoms and molecules. Melt a crystal, fold a small protein.
- **OpenFOAM**: air and water. Wind around a house. (Heavy; keep it small.)
- **Octave** and **R**: mathematics and statistics, one piece per core.
- **Magnets.** A grid of little magnets, each wanting to agree with its neighbours, at a different temperature on every core. Somewhere in
  between they all line up at once. Forty lines of Python, and you find the same number the books have (the *Ising model*).
- **A tsunami in a bathtub.** Waves over a sea floor of your own design. It shares its edges exactly like [`life.py`](../programs/life.py) does.
- **Galaxies.** *Tested:* [`galaxies.py`](../programs/galaxies.py), and `tools/galaxy-film.sh` makes a film of it.
- **Linpack.** *Tested:* `./cluster linpack` gives you your score. [Ours](results.md), and what it would have been worth in 1993.

## Things for the house

One job per board, so nothing drags the rest down, and a second board ready to take over.

- **An ad filter for the whole house,** on two boards, so nobody notices when one restarts.
- **A box for backups,** in another room than what it backs up. `syncthing` (*apt*) keeps folders the same everywhere.
- **Wikipedia without the internet.** `kiwix-tools` (*apt*) serves whole encyclopedias from a card.
- **An eye on everything.** `prometheus-node-exporter` (*apt*) on each, and graphs on your own computer.
- **The outside witness.** Your main computer checks in with a board every minute and sends it a copy of its log. When it goes quiet you hear
  about it, and nobody who breaks into it can rewrite what the board already has.
- **Tripwires.** Pretend services that nobody has any reason to touch. When somebody does, you want to know.

## Games, music and lights

- **One world, four boards.** A text adventure in which each board owns some of the rooms. Walk through the north door and you are handed to
  another computer, with everything you carry. What if it is off? Snow in the pass. *Month.*
- **The four-voice machine.** A speaker on each board, the same short tune, and four clocks that drift apart. That is how Steve Reich's
  *Piano Phase* works. Make it with `csound` or SuperCollider (*apt*). *Weekend.*
- **The same song in four rooms.** `snapcast` (*apt*: `snapserver`, `snapclient`) keeps the speakers together so well you don't hear the gap.
  *Evening.*
- **A wall of four screens.** Every Pi has HDMI. Four old monitors, one picture. *Weekend.*
- **A game server** for a few friends: `luanti-server` (*apt*), the open block-building world. *Evening.*
- **See it think.** *Tested:* `./cluster lights work` turns each board's green light into a load meter, no parts needed. Then start
  `mandelbrot.py` and look: first you see who waits, then nobody does. Next step: a strip of lights per board, or an old needle gauge for
  each. *Evening to weekend.*
- **A little railway.** Each board owns a piece of track and passes the trains on. Switch one off and the trains queue up in front of it.
  *Weekend.*

## Very small AI

Be ready for slow. The fun is in how it works, not in what it says.

- **Teach a network together.** *Tested:* [`learn.py`](../programs/learn.py). Every core studies its own examples and they average what they
  learned. The big models are trained like that.
- **One model cut in four.** [distributed-llama](https://github.com/b4rtaz/distributed-llama) splits a language model over 1, 2, 4 or 8 machines and
  adds up their memory. Its smallest, Qwen 3 0.6B, needs 0.9 GB in all. We found nobody's numbers for a Pi 3. *Weekend.*
- **A council.** A tiny model on each board, each told to be somebody else, and a question that goes round the table. *Weekend.*
- **Learn a game by playing.** Three boards play Connect Four against themselves all night. In the morning a bigger computer learns from the
  games and sends back a better player. *Month.*
- **Who is at the feeder?** A camera per board, and a small network that knows birds. *Weekend.*

## Other ways to run a cluster

- **Slurm** (*apt*): the queue in front of most supercomputers. See [the queue](#for-a-class-a-club-or-a-family).
- **Ansible**: one file says what every board should look like. When `./cluster workers …` gets old, this is the next step.
- **Erlang or Elixir** (*apt*): languages made for telephone exchanges, where programs on several machines are one system and a crash is an
  ordinary day. Start the same tiny chat on all four and kill things.
- **Plan 9.** An operating system whose whole idea is that your computer is several computers. [9front](https://9front.org) has images for the Pi 3.
  Put it on the spare cards, not your only ones.
- **Kubernetes (k3s).** Worth it if you need it for work. The controlling part [wants 2 GB](https://docs.k3s.io/installation/requirements), more
  than a Pi 3 has; the rest needs 512 MB. So: the controller on your computer, the boards as workers.
- **No cards at all.** The boards can start over the network from one shared system. The Pi 3B's first version of this
  [has bugs it can't lose](https://github.com/raspberrypi/documentation/blob/master/documentation/asciidoc/computers/raspberry-pi/boot-net.adoc),
  so it is a rainy-day project and not a foundation.

## For a class, a club or a family

- **The queue.** Four people, one cluster, more work than fits. Set up Slurm, give everybody an account, and argue about whose job goes first.
  That argument is the lesson.
- **A board each.** Every team gets a board and must keep a web page up for an hour. Every ten minutes something bad happens.
- **Race the cluster.** Add up a thousand numbers with twelve people and paper. Then discover what the cluster knows: handing out the work
  takes longer than the adding.
- **Beat our numbers.** [They are all here](results.md), with the commands. Better cooling? A bigger Linpack? A fourth board? Send yours.
- **Guess first.** Before every run, everybody writes down how much faster three boards will be. Closest wins.

## Write it yourself

Roughly from easy to hard. Each is a small program and a big idea.

1. **Count every word** in a hundred books, together, without any board seeing them all (*map and reduce*).
2. **Sort more numbers than one board can hold.** Which board gets which? (*sample sort*)
3. **A chat with no server** in which everybody sees the messages in the same order. Harder than it sounds.
4. **One file, four boards, any three will do.** Cut it in three, make a fourth piece by XOR, unplug a board and get your file back (*RAID 5*).
5. **Notes that survive.** Give [`election.py`](../programs/election.py) something to look after: the leader writes down each change and only says
   "done" when a majority has it. That is the rest of [Raft](https://raft.github.io), and it is a real database.
6. **A lock** that only one program in the whole cluster can hold, even when the one that has it dies.
7. **Your own `./cluster farm`** in fifty lines. Then pull a plug.

## What not to do

- **Mining coins.** You'd earn less than the power costs.
- **A big language model.** It doesn't fit, and splitting it doesn't make it quick.
- **Anything open to the internet** that you don't update. A cluster is four front doors.
- **A busy database on an SD card.** The card dies first. Use a USB disk, or keep it in memory.
- **Heavy storage systems** such as Ceph. They want more memory than you have in total.
- **Expecting it to beat your computer.** It won't. That isn't what it is for.

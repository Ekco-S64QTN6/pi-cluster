# Eight evenings

A small course in how big computers work, on a small one. Each evening has a program from [`programs/`](../programs), what
came out on our three Pi 3Bs (12 cores), a question, and something to change. They build on each other, but nobody checks.

**Guess before you run.** Write down how much faster three boards will be than one. The surprises are the lesson.

Everything runs from your own computer: `./cluster run pi.py`, and `./cluster run --boards 1 pi.py` to compare with a single board.
For each you may want a second window with `./cluster status --watch`, or `./cluster lights work` and the room a little darker.

---

## 1. Hello, and what a word costs

```bash
./cluster run hello.py
./cluster run wire.py
```

Twelve cores answer from three boards. They share nothing: twelve copies of the same program, each knowing its own number and how
many there are. If one wants to know something from another, it has to send a message. That is all MPI is.

`wire.py` measures the message:

| Message | To a core on the same board | To another board |
|:--|--:|--:|
| 8 bytes | 12 µs | 252 µs |
| 1 kB | 15 µs | 469 µs |
| 1 MB | 1.1 ms | 86 ms |
| Data per second | 900 MB | 11.7 MB |

While the smallest possible message is on its way to another board, a core could have done 600,000 calculations. **Keep that number.** It
explains every other evening.

*Something to try:* `./cluster run --cores 1 wire.py` leaves one core per board. Does the wire get faster with nobody else around?

## 2. The perfect job

```bash
./cluster run --boards 1 pi.py 480e6
./cluster run pi.py 480e6
```

Throw darts at a square with a circle in it. The share that lands inside tells you π. Every core throws its own darts, and only at the
very end do they add up: one message each, in the whole program.

| Boards | Seconds | Times as fast |
|--:|--:|--:|
| 1 | 14.7 | 1 |
| 2 | 7.8 | 1.9 |
| 3 | 5.6 | 2.6 |

As good as it gets. Jobs like this are called *embarrassingly parallel*, and there are more of them than you'd think: the frames of a film, a
thousand scans to read, a million guesses to check. For those you don't even need MPI: `./cluster farm` hands them out.

*A question:* four times as many darts, how much closer to π? (Only twice. That is why nobody computes π this way.)

## 3. Fair shares are not equal shares

```bash
./cluster run mandelbrot.py
```

The Mandelbrot set, 1280 by 720. The program draws it twice. First every core gets the same number of rows. Then one core becomes
the boss: it draws nothing and hands out six rows at a time to whoever asks.

| Boards | Equal blocks | Come back for more |
|--:|--:|--:|
| 1 | 17.7 s | 15.8 s |
| 2 | 10.4 s | 8.6 s |
| 3 | 8.9 s | **5.8 s** |

![The seahorse valley of the Mandelbrot set](pictures/mandelbrot.jpg)

The dark parts are hard work and the bright ones are easy. With equal blocks the cores with bright rows finish early and stand around.
So a core that does nothing but hand out work makes the whole faster. On one board that is a quarter of everybody, and it hardly pays; on three
it is one in twelve.

*Something to try:* pick your own spot. `./cluster run mandelbrot.py -1.25066 0.02012 0.0004`. Then change `HANDFUL` in the program: what is
wrong with one row at a time, and what with sixty?

## 4. Neighbours

```bash
./cluster run life.py
```

Conway's Game of Life. Each core looks after a strip of the world. But a cell at the edge has a neighbour in somebody else's strip, so before
every step all of them swap their edge rows.

| World | 1 board | 2 boards | 3 boards |
|:--|--:|--:|--:|
| 3840 × 3840 | 15.4 s | 7.9 s | 5.3 s |
| 240 × 240 | **0.08** s | 0.13 s | 0.12 s |

**The small world is slower on three boards than on one.** The strips get thinner, so there is less to work out, but the edges stay just as
long, and two thirds of the time goes into waiting for them.
Weather forecasts, crash tests and wind tunnels are all built like this program, and this is why they need such expensive networks.

*Something to try:* find the size at which three boards and one are equally fast: `./cluster run life.py 600`.

## 5. Everybody needs everything

```bash
./cluster run galaxies.py 6000 1
./cluster run galaxies.py 300
```

Every star pulls on every other star, so each core needs all the positions, all the time.

| Stars | 1 board | 2 boards | 3 boards |
|--:|--:|--:|--:|
| 6,000 | 11.8 s | 6.1 s | 4.3 s |
| 300 | 0.16 s | 0.14 s | 0.12 s |

With 300 stars, three boards hardly help: half of the time is spent talking. But twice as many stars means twice as much to tell and *four times* as much to
work out. A big enough problem always wins. The people who measure supercomputers know that too: they choose the size that looks best.

*Something to try:* `tools/galaxy-film.sh 1000 200` makes a short film in a few minutes; the picture on the front page is from one.

## 6. Does it help to compare notes?

```bash
./cluster run salesman.py
```

The shortest round trip through 200 towns. Nobody knows a quick way to find it, so every core tries on its own: shake the route up, repair it, keep
it if it got shorter. Then the same again, but every two seconds each core tells its neighbour the best it has.

| 40 seconds each way | Best core | Middle | Worst |
|:--|--:|--:|--:|
| Everyone started from | 10.704 | | 11.564 |
| Each for itself | **10.361** | 10.492 | 10.654 |
| Telling the neighbour | 10.393 | 10.394 | 10.394 |

We expected talking to win, and it's more interesting than that. It lifted everybody to nearly the same good route. But the *best* route
came from a core that was left alone: once a good route has gone round, all twelve are improving the same one, and nobody is
looking anywhere else.

![A round trip through 200 towns](pictures/salesman.jpg)

*Something to try:* talk less. Set `TELL` in the program to 10 seconds, so each has time to find something of its own first. Then more
towns, where a lone core gets lost: `./cluster run salesman.py 400 60`.

## 7. Teaching together

```bash
./cluster run learn.py 20 1
./cluster run learn.py 20 10
./cluster run --boards 1 learn.py 20 10
```

A small neural network has to learn a picture: you give it a place, it says the colour. The examples of each step are shared out, and every so
many steps the cores average what they learned.

| 20 seconds of lessons | Steps | Time spent talking | Wrong by |
|:--|--:|--:|--:|
| 3 boards, talking after every step | 424 | 70% | 5.93% |
| 1 board, after every 10 | 750 | 1% | 4.32% |
| 3 boards, after every 10 | 1,140 | 19% | **3.90%** |

Talking after every step, three boards lose to one: most of the time goes into the wire. Talking less wins it back. The network each core
goes on with is a little out of date then, and that turns out to matter much less.

![What it was shown, then what it knew after a tenth, half and all of the time](pictures/learn.jpg)

*Left: the lesson. Then what it knew after a tenth of the time, half, and all of it.*

This is how the big AI models are trained, with thousands of far bigger chips, and with this same problem: the chips are fast, and telling each
other about it is slow.

*Something to try:* give it a picture of your own in `lesson()`.

## 8. Who is in charge?

```bash
./cluster workers python3 /srv/cluster/programs/election.py node1 node2 node3 --seconds 120
```

Until now one dead board was the end of the job. Tonight that is the point. Three boards elect a leader, who says "still here" four times a second. When
that stops, somebody stands for election. **Pull the leader's network cable:**

```
node2 |    1.2 s  term 1: I LEAD, with the votes of node1, node2
node3 |    1.2 s  term 1: node2 leads
                          (node2 goes silent at 9.2 s)
node3 |   10.2 s  nothing from node2 for 1.3 s
node3 |   10.2 s  term 2: I ask for votes
node3 |   10.2 s  term 2: I LEAD, with the votes of node1, node3
node1 |   10.3 s  term 2: node3 leads
                          (and comes back at 17.2 s)
node2 |   17.3 s  term 2 has begun without me, so I am not the leader any more
```

One second without a leader. (No cable within reach? `--nap 20` makes whoever leads go silent by itself.) While it was cut off, node2 went on
thinking it was in charge. It did no harm, because a leader needs **more than half of all votes**, and there can't be two such halves.

*A question:* is four boards better than three? With three you may lose one. With four a majority is three, so you may still lose only one. That is why
these systems come in threes and fives.

*Something to try:* pull two cables.

---

## And then

Pick something from [the ideas](ideas.md), or take the list at its end: [write it yourself](ideas.md#write-it-yourself). And run `./cluster linpack`, for
[the score](results.md).

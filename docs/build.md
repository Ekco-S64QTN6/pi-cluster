# Building it

What we bought, how it goes together, and what went wrong with ours. Everything here is from four
**Raspberry Pi 3 Model B** (four cores at 1.2 GHz, 1 GB of memory). A newer Pi goes together the same way, but wants more power and has
other cables.

## Parts

| Part | Ours | About |
|:--|:--|--:|
| Four boards | Raspberry Pi 3 Model B | $140 |
| Cards | 32 GB microSD, five of them: one spare. The head can use a bigger one, it holds the shared folder | $40 |
| Case | Stackable acrylic, four fans, heatsinks | $20 |
| Power | A USB charger with a port per board, 60 W, 2.4 A per port | $30 |
| Power cables | Micro-USB, **short and thick** (1 ft). Buy two more than you need | $12 |
| Switch | Five ports, unmanaged: four boards and your computer | $11 |
| Network cables | Four short ones, and **one long one** from the switch to your computer or router | $9 |

About $260 in December 2026, before tax. You also need a microSD reader. No monitor or keyboard.

## Putting it together

1. Stick the heatsinks on first: the main chip, the network chip, and the memory chip on the underside.
2. Boards into the case, fans blowing onto the chips. Check that no screw touches a heatsink or the board.
3. Network cables, then power last.
4. Switch the boards on **one at a time** the first time, so you know which one is which. Later,
   `./cluster blink node2` makes a board's green light blink.

**Fans.** Two pins decide how loud they are: red on pin 1 (3.3 V) is quiet, on pin 4 (5 V) it is full speed; black
goes on a ground pin, such as pin 6. Quiet costs us 2 to 3 °C at full load, and the hottest board stays at 61 °C.
A Pi slows itself down at about 80, so quiet wins. Some fans won't start on 3.3 V; try it before you close the case.

## Power is the part that goes wrong

A board that is short on power **doesn't fail. It gets slow.** It drops from 1200 to 600 MHz, and because the others wait
for it, one bad cable slows the whole cluster. Ours lost almost a fifth of its Linpack score to a single cable.

- The red light blinking off is the sign. `./cluster status` says it in words, and `power dipped earlier` is a warning too.
- It is nearly always the cable: too long, too thin, or a loose plug. Then the charger port. Then the charger.
- Raspberry Pi recommends 2.5 A for a 3B, which allows for 1.2 A of USB gadgets. A bare board typically draws
  about 0.4 A ([their table](https://github.com/raspberrypi/documentation/blob/master/documentation/asciidoc/computers/raspberry-pi/power-supplies.adoc)),
  so 2.4 A per port is plenty as long as nothing hungry hangs on it.

Test it before you trust it. `./cluster burn-in 20m` puts every core of every board under full load at the same time, checks the
sums and writes down the heat. Good looks like this:

```
node1 | finished 2026-12-29 18:27:38: hottest 56.4 C, throttled=0x0 (0x0 is perfect), every sum right
```

## The network decides what it is good at

The Pi 3B's network port does 100 Mbit/s, whatever the switch can do. Between two boards that is **11.7 MB/s**, against
900 MB/s and more between two cores of one board. It sounds like a flaw, and it is the best teacher in the box: you see
at once which jobs are worth splitting. [The evenings](evenings.md) are built around it. A Pi 4 or 5 has gigabit.

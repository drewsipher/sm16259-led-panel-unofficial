# SM16259 non-official datasheet

How to drive LED matrix panels built on the Sunmoon **SM16259SJ** driver chip, worked out by
experiment because the manufacturer's datasheet does not say.

**[Download the datasheet (PDF)](docs/SM16259-non-official-datasheet.pdf)**

This is not an official document. It was not written, reviewed or endorsed by Shenzhen Sunmoon
Microelectronics, and it rests on measurements of one panel model. Check it against your own
hardware.

## Is this your panel?

You have a HUB75 LED panel that stays dark, or shows random lines after a power glitch, with every
ordinary HUB75 library. On the back are chips marked **SM16259SJ**. The panel this was measured on
is marked "32S 64x64 2121-V2.3": 64 × 64 pixels, 1/32 scan, with 24 × SM16259SJ, 8 × SM5166PC,
3 × MW245B and a 74HC04.

Nothing is wrong with such a panel. The SM16259 is not a shift register. It stores a whole frame and
generates the PWM itself, and it needs four things a plain HUB75 driver never sends:

| What | Detail |
|---|---|
| Commands | The number of clock edges while LAT is high: 1 = latch data, 2 = show frame (VSYNC), 14 = unlock, 4 = write config, 5 = read config |
| A configuration register | (rows − 1) << 8 \| current gain, e.g. `0x1F10`, written after the unlock command |
| A grayscale clock on the OE pin | **Exactly 1027 pulses per scan row**, with the row address changing between rows |
| A VSYNC command | A loaded frame is not shown until it arrives |

The [datasheet](docs/SM16259-non-official-datasheet.pdf) has the full command table, register bits,
data order, timing diagrams, bit-by-bit register and connector drawings, a bring-up checklist and a list of what is still unknown. Each statement
in it is marked as measured, inferred or from the official datasheet.

## Example code

[`examples/micropython-pico`](examples/micropython-pico) runs on a Raspberry Pi Pico (or Pico 2) with
MicroPython. It is written to be read: every command and data bit is sent by setting pins one at a
time, so the protocol can be followed line by line. That makes it slow (about 7 seconds to load a
picture), so treat it as a reference, not as a driver for a real project. Only the row scan, which has
to be fast and exact, uses a small PIO program.

| File | What it does |
|---|---|
| [`sm16259.py`](examples/micropython-pico/sm16259.py) | The protocol in about 200 lines |
| [`example_1_read_registers.py`](examples/micropython-pico/example_1_read_registers.py) | Reads and writes the chips' registers. Lights nothing; proves the wiring |
| [`example_2_test_pattern.py`](examples/micropython-pico/example_2_test_pattern.py) | Shows three test pictures |

Both examples were run on the test panel.

### Wiring

| Pico | HUB75 input pin | Signal |
|---|---|---|
| GP0, GP1, GP2 | 1, 2, 3 | R1, G1, B1 |
| GP3, GP4, GP5 | 5, 6, 7 | R2, G2, B2 |
| GP6 | 13 | CLK |
| GP7 | 14 | LAT |
| GP8 | 15 | OE (the grayscale clock) |
| GP9 to GP13 | 9, 10, 11, 12, 8 | A, B, C, D, E |
| GND | 4, 16 | Ground |
| GP16 | Output connector pin 1 (R1), through a divider | Read-back, optional |

- **Logic levels.** The panel expects 5 V signals and the Pico gives 3.3 V. Either put 74AHCT245 or
  74HCT245 level shifters in between, or run the panel from 4.5 V, where 3.3 V is just enough. The
  measurements here were made the second way.
- **Read-back divider.** The output connector is at panel voltage. Use 1 kΩ in series and 2.2 kΩ to
  ground before it reaches the Pico.
- **Power.** The panel has its own 5 V input. Start with a current-limited supply; the test panel
  draws about 110 mA dark.

### Running it

1. Install [MicroPython](https://micropython.org/download/RPI_PICO/) on the Pico.
2. Copy `sm16259.py` to the Pico, for example with `mpremote cp sm16259.py :`.
3. Run an example: `mpremote run example_1_read_registers.py`.

Example 1 should print `0x1f10` four times, then `0x7000` four times. If it prints zeros, the chips
are not answering: check CLK, LAT, the R1 data line and the read-back wire.

## What is in here

```
docs/SM16259-non-official-datasheet.pdf   the datasheet
docs/datasheet.html                       its source
docs/figures/                             timing and block diagrams (SVG)
docs/captures/                            logic-analyzer captures behind the measured figures (CSV)
examples/micropython-pico/                readable example code
tools/make_figures.py                     draws the figures (Python, no dependencies)
tools/build_pdf.sh                        rebuilds the PDF (needs Chrome or Chromium)
```

## How it was found

1. A single bit shifted into R1 came out of the panel's output connector 64 clocks later, so data
   moves through the chips like a shift chain.
2. Sending "LAT high for N clocks" for each N from 1 to 20 and watching the output connector showed
   that N = 5 and N = 13 make the chips send back a 16-bit register each. That identified the command
   style, which matches the Macroblock MBI5153, whose datasheet is public.
3. Writing values and reading them back gave the write commands and the need for the unlock command.
4. With the MBI5153's 513 grayscale clocks per row the panel lit, but showed every row twice. One lit
   row was then tracked with a camera while the count was varied; the picture stands still only at
   1027. A logic analyzer confirmed the count on the wires.

## Limits

One panel model, one unit, a short time on the bench. Several register bits and command lengths are
not understood yet; section 9 of the datasheet lists them. If you measure something on another panel,
or find an error, please open an issue.

## Credit and license

Measured and written up by [drewsipher](https://github.com/drewsipher).

Everything in this repository is released under
[CC0 1.0](LICENSE): public domain, no conditions. Use it however you like.

## Names

SM16259 is a product of Shenzhen Sunmoon Microelectronics Co., Ltd. MBI5153 is a product of Macroblock,
Inc. This project is not affiliated with either company. Their datasheets are not reproduced here.

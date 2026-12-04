# SM16259 LED panel driver for MicroPython on a Raspberry Pi Pico.
#
# Written to be read, not to be fast. Every command and every data bit is sent
# by setting pins one at a time, so you can follow the protocol line by line.
# Loading one picture takes several seconds this way; that is the price of
# code this plain. The one part that cannot be done slowly is the row scan,
# which runs in a small PIO program (see scan_rows below).
#
# Panel: 64 x 64 pixels, 1/32 scan, SM16259SJ drivers ("32S 64x64 2121").
# Protocol details: docs/SM16259-non-official-datasheet.pdf in this repository.

from machine import Pin
import rp2

# ---- Wiring: Pico GPIO number -> panel HUB75 input pin ---------------------
PIN_R1 = 0      # HUB75 pin 1   red,   rows 0-31
PIN_G1 = 1      # HUB75 pin 2   green, rows 0-31
PIN_B1 = 2      # HUB75 pin 3   blue,  rows 0-31
PIN_R2 = 3      # HUB75 pin 5   red,   rows 32-63
PIN_G2 = 4      # HUB75 pin 6   green, rows 32-63
PIN_B2 = 5      # HUB75 pin 7   blue,  rows 32-63
PIN_CLK = 6     # HUB75 pin 13  data clock (DCLK)
PIN_LAT = 7     # HUB75 pin 14  latch (LE): how commands are sent
PIN_OE = 8      # HUB75 pin 15  NOT an on/off input here: it is the grayscale clock (GCLK)
PIN_A = 9       # HUB75 pins 9, 10, 11, 12, 8: row address A, B, C, D, E.
                # The PIO program needs these five on consecutive GPIOs, A first.
PIN_SDO = 16    # optional: the panel's OUTPUT connector pin 1 (R1 out), through a
                # resistor divider (5 V -> 3.3 V). Only needed to read registers back.

# ---- Panel geometry ---------------------------------------------------------
WIDTH = 64
HEIGHT = 64
SCAN_ROWS = 32          # rows lit one at a time; each data chain covers 32 rows
CHIPS = 4               # SM16259 chips per data line: 4 x 16 outputs = 64 pixels

# ---- The protocol, in numbers ----------------------------------------------
# A command is "hold LE high while DCLK rises N times". N selects the command.
CMD_DATA_LATCH = 1      # store the bits just shifted in as pixel data
CMD_VSYNC = 2           # show the frame that was just loaded
CMD_WRITE_CONFIG1 = 4
CMD_READ_CONFIG1 = 5
CMD_WRITE_CONFIG2 = 8
CMD_READ_CONFIG2 = 13
CMD_PRE_ACTIVE = 14     # must come right before a config write, or the write is ignored

GCLK_PER_ROW = 1027     # grayscale clock pulses per scan row. It has to be exactly this.

GAIN_25_PERCENT = 0x10  # LED current: 0x00 = 12.5 %, 0x10 = 25 %, 0x20 = 50 %, 0x30 = 100 %


# ---- Row scan (PIO) ---------------------------------------------------------
# The chips count grayscale clock pulses. After every 1027 they move on to the
# next row of pixel data by themselves, so at that moment the row address pins
# must change to the next row too. This loop does that forever:
#   for each row 0..31: set the address, send 1027 pulses, pause briefly.
@rp2.asm_pio(set_init=rp2.PIO.OUT_LOW, out_init=(rp2.PIO.OUT_LOW,) * 5)
def scan_rows():
    wrap_target()
    set(x, 31)                    # x counts rows down, 31..0
    label("next_row")
    mov(pins, invert(x))    [3]   # address pins = NOT x, which counts up 0..31
    mov(y, isr)                   # y = pulses for this row, minus one (set from Python)
    label("pulse")
    set(pins, 1)                  # GCLK high
    set(pins, 0)                  # GCLK low
    jmp(y_dec, "pulse")           # repeat until y runs out
    nop()                   [3]   # short gap with GCLK low before changing row
    jmp(x_dec, "next_row")
    wrap()


class Panel:
    def __init__(self, gclk_hz=4_000_000, gain=GAIN_25_PERCENT):
        self.data = [Pin(n, Pin.OUT, value=0) for n in
                     (PIN_R1, PIN_G1, PIN_B1, PIN_R2, PIN_G2, PIN_B2)]
        self.clk = Pin(PIN_CLK, Pin.OUT, value=0)
        self.lat = Pin(PIN_LAT, Pin.OUT, value=0)
        self.sdo = Pin(PIN_SDO, Pin.IN)

        # The scan loop spends 3 PIO cycles per GCLK pulse.
        self.scan = rp2.StateMachine(0, scan_rows, freq=3 * gclk_hz,
                                     set_base=Pin(PIN_OE), out_base=Pin(PIN_A))

        # Config register 1 = (number of scan rows - 1) << 8 | LED current gain.
        self.write_config1(((SCAN_ROWS - 1) << 8) | gain)
        self.start_scan()

    # ---- the three things the wires can do ----------------------------------

    def clock(self):
        """One DCLK pulse. The chips take in the data pins on the rising edge."""
        self.clk.value(1)
        self.clk.value(0)

    def command(self, count):
        """Send a command: LE high for `count` DCLK rising edges."""
        self.lat.value(1)
        for _ in range(count):
            self.clock()
        self.lat.value(0)

    def shift_words(self, words, latch_clocks=0):
        """Shift one 16-bit word into each of the six data lines at once, most
        significant bit first. `words` holds six values in the order R1, G1,
        B1, R2, G2, B2. If latch_clocks is given, LE goes high for that many
        clocks at the end: that turns the tail of the data into a command."""
        for bit in range(15, -1, -1):
            for pin, word in zip(self.data, words):
                pin.value((word >> bit) & 1)
            if bit == latch_clocks - 1:
                self.lat.value(1)
            self.clock()
        self.lat.value(0)

    # ---- configuration registers --------------------------------------------

    def write_register(self, value, write_command):
        """Write the same value to every chip. The chips are chained, so the
        value is sent once per chip; LE covers the last clocks of the last one."""
        self.command(CMD_PRE_ACTIVE)
        for chip in range(CHIPS):
            last = (chip == CHIPS - 1)
            self.shift_words([value] * 6, write_command if last else 0)

    def write_config1(self, value):
        self.write_register(value, CMD_WRITE_CONFIG1)

    def write_config2(self, value):
        self.write_register(value, CMD_WRITE_CONFIG2)

    def read_register(self, read_command):
        """Read a register from the four chips on the R1 line. After the read
        command each chip puts its register in its shift register; the bits
        then come out of the panel's output connector, last chip first.
        The first bit appears one clock after LE falls."""
        self.command(read_command)
        values = []
        for chip in range(CHIPS):
            value = 0
            for bit in range(16):
                self.clock()
                value = (value << 1) | self.sdo.value()
            values.append(value)
        return values

    def read_config1(self):
        return self.read_register(CMD_READ_CONFIG1)

    def read_config2(self):
        return self.read_register(CMD_READ_CONFIG2)

    # ---- row scan --------------------------------------------------------------

    def start_scan(self):
        """(Re)start the row scan from row 0."""
        self.scan.active(0)
        self.scan.restart()
        self.scan.put(GCLK_PER_ROW - 1)       # hand the pulse count to the PIO program:
        self.scan.exec("pull()")              #   FIFO -> OSR
        self.scan.exec("mov(isr, osr)")       #   OSR  -> ISR, where the loop reads it
        self.scan.active(1)

    def stop_scan(self):
        self.scan.active(0)
        self.scan.exec("set(pins, 0)")        # leave GCLK low

    # ---- pictures --------------------------------------------------------------

    def show(self, get_pixel):
        """Load and display a picture. get_pixel(x, y) returns (red, green,
        blue), each 0..255, for x and y in 0..63.

        Order of the data, as the chips expect it:
          scan row 0 first, then row 1 ... row 31
            within a row: driver output 15 first, down to output 0
              within an output: the chip farthest from the input first
        After each group of 4 words (one per chip) comes a data latch."""
        for row in range(SCAN_ROWS):
            for output in range(15, -1, -1):
                for chip in range(CHIPS - 1, -1, -1):
                    x = chip * 16 + output
                    top = get_pixel(x, row)                    # goes out on R1, G1, B1
                    bottom = get_pixel(x, row + SCAN_ROWS)     # goes out on R2, G2, B2
                    words = [brightness_word(c) for c in top + bottom]
                    last = (chip == 0)
                    self.shift_words(words, CMD_DATA_LATCH if last else 0)

        # The new frame is in the chips' memory but not shown yet. VSYNC swaps
        # it in. The grayscale clock must be stopped and low while VSYNC is
        # sent, and the scan must start again from row 0 afterwards.
        self.stop_scan()
        self.command(CMD_VSYNC)
        self.start_scan()

    def fill(self, red, green, blue):
        self.show(lambda x, y: (red, green, blue))


def brightness_word(value):
    """0..255 -> the 16-bit word the chip wants. The chip's light output is
    proportional to the number, but eyes are not linear, so apply a gamma
    curve first. The two lowest bits are unused and stay 0."""
    linear = (value / 255) ** 2.2
    return int(linear * 0xFFFF) & 0xFFFC

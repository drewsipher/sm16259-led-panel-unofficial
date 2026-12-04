# Example 2: put a picture on the panel.
#
# A picture is just a function from (x, y) to a colour. Loading it takes several
# seconds because sm16259.py sends every bit by hand; watch it appear when the
# VSYNC command is sent at the end.
#
# x runs along a scan row (0 = first output of the chip nearest the input
# connector), y is the scan row (0..31 on the R1/G1/B1 lines, 32..63 on
# R2/G2/B2). Which way that is "up" depends on how your panel is mounted.

import time
from sm16259 import Panel, WIDTH, HEIGHT


def corner_marks(x, y):
    """Shows the orientation: a white square at (0, 0), a red line along
    y = 0, a green line along x = 0 and a blue diagonal."""
    if x < 4 and y < 4:
        return (255, 255, 255)
    if y == 0:
        return (255, 0, 0)
    if x == 0:
        return (0, 255, 0)
    if x == y:
        return (0, 0, 255)
    return (0, 0, 0)


def colour_bars(x, y):
    bars = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255),
            (0, 255, 255), (255, 0, 255), (255, 255, 0), (0, 0, 0)]
    return bars[y * len(bars) // HEIGHT]


def gradient(x, y):
    """Red fades in along x, blue along y: checks that brightness steps work."""
    return (x * 255 // (WIDTH - 1), 0, y * 255 // (HEIGHT - 1))


panel = Panel()

for name, picture in (("corner marks", corner_marks),
                      ("colour bars", colour_bars),
                      ("gradient", gradient)):
    print("loading", name, "...")
    start = time.ticks_ms()
    panel.show(picture)
    print("  shown after %.1f s" % (time.ticks_diff(time.ticks_ms(), start) / 1000))
    time.sleep(4)

print("done; the last picture stays up while the Pico keeps scanning")

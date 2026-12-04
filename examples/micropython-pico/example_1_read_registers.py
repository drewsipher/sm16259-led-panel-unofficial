# Example 1: talk to the driver chips without lighting a single LED.
#
# This is the best first test of your wiring. It reads the two configuration
# registers back from the chips, changes one, and reads it again. If the
# numbers come back as written, clock, latch, data and the read-back wire all
# work, and you know the chips understand you.
#
# Needs the read-back wire: panel OUTPUT connector pin 1 -> divider -> GP16.

from sm16259 import Panel, SCAN_ROWS


def show(label, values):
    print(label, " ".join("0x%04x" % v for v in values), "(one per chip, last chip first)")


panel = Panel()
panel.stop_scan()

show("config 1:", panel.read_config1())      # the Panel() setup wrote 0x1f10
show("config 2:", panel.read_config2())      # 0x7000 after power-up

print("writing config 1 = 32 rows, gain 0x05 ...")
panel.write_config1(((SCAN_ROWS - 1) << 8) | 0x05)
show("config 1:", panel.read_config1())      # expect 0x1f05 four times

print("writing it without the pre-active command first ...")
panel.shift_words([0x1F3F] * 6)              # three chips' worth, no command
panel.shift_words([0x1F3F] * 6)
panel.shift_words([0x1F3F] * 6)
panel.shift_words([0x1F3F] * 6, latch_clocks=4)
show("config 1:", panel.read_config1())      # still 0x1f05: the write was ignored

panel.write_config1(((SCAN_ROWS - 1) << 8) | 0x10)
show("config 1:", panel.read_config1())      # back to 0x1f10

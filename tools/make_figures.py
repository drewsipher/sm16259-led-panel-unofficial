#!/usr/bin/env python3
"""Draw the datasheet's figures as SVG files in docs/figures.

Timing diagrams are drawn from lists of 0/1 levels, one entry per half clock
period. Two figures are drawn from real logic-analyzer captures in
docs/captures (DSView CSV exports: one row per change, time in seconds).

No dependencies beyond the Python standard library:  python3 tools/make_figures.py
"""

import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(HERE, "..", "docs")
OUT = os.path.join(DOCS, "figures")

INK = "#1b1f24"
GREY = "#6b7280"
LIGHT = "#d5d9df"
BLUE = "#1d4ed8"
RED = "#b91c1c"
GREEN = "#15803d"
FONT = "font-family='DejaVu Sans, Liberation Sans, Arial, sans-serif'"


def text(x, y, s, size=11, fill=INK, anchor="start", weight="normal"):
    return ("<text x='%.1f' y='%.1f' font-size='%g' fill='%s' text-anchor='%s' font-weight='%s' %s>%s</text>"
            % (x, y, size, fill, anchor, weight, FONT, s))


def svg(width, height, body):
    return ("<svg xmlns='http://www.w3.org/2000/svg' width='%d' height='%d' viewBox='0 0 %d %d'>"
            "<rect width='100%%' height='100%%' fill='white'/>%s</svg>" % (width, height, width, height, "".join(body)))


def save(name, content):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w") as f:
        f.write(content)
    print("wrote docs/figures/" + name)


# ---- timing diagrams -----------------------------------------------------------

def timing(name, tracks, step=7, spans=(), marks=(), gaps=(), notes=(), colours=None):
    """tracks: [(label, levels)], levels is a list of 0/1 per half clock.
    spans:  [(start, end, text)]      a bracket above the diagram over steps [start, end)
    marks:  [(step, text)]            a dashed vertical line with a caption below
    gaps:   [step]                    draw a 'time skipped' break before this step
    notes:  [(track index, step, text)] a small label above a track at a step
    """
    colours = colours or {}
    left, top, row_h, amp = 78, 34 if spans else 14, 34, 16
    n = max(len(lv) for _, lv in tracks)
    width = left + n * step + 16
    height = top + len(tracks) * row_h + (26 if marks else 8)
    body = []
    for i, (label, levels) in enumerate(tracks):
        base = top + i * row_h + amp + 6
        colour = colours.get(label, INK)
        body.append(text(left - 10, base - 3, label, 11, colour, "end", "bold"))
        pts = []
        prev = None
        for k, lv in enumerate(levels):
            y = base - (amp if lv else 0)
            x0, x1 = left + k * step, left + (k + 1) * step
            if prev is not None and prev != y:
                pts.append((x0, y))
            elif prev is None:
                pts.append((x0, y))
            pts.append((x1, y))
            prev = y
        body.append("<polyline fill='none' stroke='%s' stroke-width='1.6' stroke-linejoin='miter' points='%s'/>"
                    % (colour, " ".join("%.1f,%.1f" % p for p in pts)))
    bottom = top + len(tracks) * row_h
    for g in gaps:
        x = left + g * step
        body.append("<rect x='%.1f' y='%d' width='9' height='%d' fill='white'/>" % (x - 4.5, top - 4, bottom - top + 8))
        for dx in (-3, 3):
            body.append("<path d='M%.1f %d l5 -8' stroke='%s' stroke-width='1' fill='none'/>"
                        % (x + dx - 2.5, bottom + 2, GREY))
            body.append("<path d='M%.1f %d l5 -8' stroke='%s' stroke-width='1' fill='none'/>"
                        % (x + dx - 2.5, top + 6, GREY))
    for a, b, s in spans:
        x0, x1 = left + a * step, left + b * step
        y = top - 12
        body.append("<path d='M%.1f %d v-6 H%.1f v6' fill='none' stroke='%s' stroke-width='1'/>" % (x0 + 1, y + 8, x1 - 1, BLUE))
        body.append(text((x0 + x1) / 2, y - 3, s, 10.5, BLUE, "middle"))
    for k, s in marks:
        x = left + k * step
        body.append("<line x1='%.1f' y1='%d' x2='%.1f' y2='%d' stroke='%s' stroke-width='1' stroke-dasharray='3 3'/>"
                    % (x, top, x, bottom + 4, RED))
        if k > 0.6 * n:                       # near the right edge: keep the caption inside
            body.append(text(x + 4, bottom + 17, s, 10.5, RED, "end"))
        else:
            body.append(text(x, bottom + 17, s, 10.5, RED, "middle"))
    for i, k, s in notes:
        base = top + i * row_h + 6
        body.append(text(left + k * step, base - 1, s, 9.5, GREY, "middle"))
    save(name, svg(width, height, body))


def clock(cycles, start_low=True):
    return [0, 1] * cycles if start_low else [1, 0] * cycles


def per_cycle(values):
    """One value per clock cycle -> one per half cycle."""
    out = []
    for v in values:
        out += [v, v]
    return out


def bits(value, n=16):
    return [(value >> (n - 1 - i)) & 1 for i in range(n)]


def fig_command():
    # VSYNC (2 clocks) and a pre-active (14 clocks) next to each other.
    idle = 3
    le = [0] * idle + [1] * 2 + [0] * 4 + [1] * 14 + [0] * idle
    cyc = len(le)
    timing("command.svg",
           [("DCLK", clock(cyc)), ("LE", per_cycle(le))],
           step=9,
           spans=[(idle * 2, (idle + 2) * 2, "2 rising edges = VSYNC"),
                  ((idle + 6) * 2, (idle + 20) * 2, "14 rising edges = pre-active")],
           colours={"LE": BLUE})


def fig_register_write():
    value = 0x1F10
    pre = [1] * 14
    gap = [0] * 3
    word = bits(value)
    # Show the last chip's word only; the three before it look the same with LE low.
    le = [0] * 2 + pre + gap + [0] * 12 + [1] * 4 + [0] * 3
    sdi = [0] * 2 + [0] * 14 + gap + word + [0] * 3
    cyc = len(le)
    start = 2 + 14 + 3
    timing("register-write.svg",
           [("DCLK", clock(cyc)), ("LE", per_cycle(le)), ("SDI", per_cycle(sdi))],
           step=7,
           spans=[(4, 32, "pre-active: LE high for 14 clocks"),
                  (start * 2, (start + 16) * 2, "16 bits per chip, MSB first (0x1F10 shown)"),
                  ],
           marks=[((start + 12) * 2, "LE rises for the last 4 clocks = write config 1")],
           gaps=[start * 2 - 3],
           colours={"LE": BLUE, "SDI": GREEN})


def fig_data_latch():
    a, b = 0x3FFC, 0x0000
    le = [0] * 16 + [0] * 15 + [1] + [0] * 3
    sdi = bits(a) + bits(b) + [0] * 3
    cyc = len(le)
    timing("data-latch.svg",
           [("DCLK", clock(cyc)), ("LE", per_cycle(le)), ("SDI", per_cycle(sdi))],
           step=7,
           spans=[(0, 32, "... word for chip 2 (0x3FFC)"),
                  (32, 64, "word for chip 1, nearest the input (0x0000)")],
           marks=[(62, "LE high for the last clock = data latch")],
           colours={"LE": BLUE, "SDI": GREEN})


def fig_scan_row():
    # End of one row and start of the next, at one GCLK pulse per two steps.
    pulses_before, gap_steps, pulses_after = 5, 8, 5
    gclk = [1, 0] * pulses_before + [0] * gap_steps + [1, 0] * pulses_after
    addr = [0] * (pulses_before * 2 + gap_steps // 2) + [1] * (gap_steps // 2 + pulses_after * 2)
    notes = []
    for i in range(pulses_before):
        notes.append((0, i * 2 + 0.5, str(1027 - pulses_before + 1 + i)))
    for i in range(pulses_after):
        notes.append((0, pulses_before * 2 + gap_steps + i * 2 + 0.5, str(1 + i)))
    timing("scan-row.svg",
           [("GCLK", gclk), ("A", addr)],
           step=22,
           spans=[(0, pulses_before * 2, "row n: pulses 1023 ... 1027"),
                  (pulses_before * 2 + gap_steps, len(gclk), "row n+1: pulses 1, 2, 3 ...")],
           marks=[(pulses_before * 2 + gap_steps // 2, "row address changes while GCLK is low")],
           notes=notes,
           colours={"A": BLUE})


# ---- figures from real captures ---------------------------------------------------

def load_capture(name):
    """-> (column names, [(time, {name: level})]) from a DSView CSV export."""
    rows = []
    header = None
    with open(os.path.join(DOCS, "captures", name)) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith(";"):
                continue
            cells = [c.strip() for c in line.split(",")]
            if header is None:
                header = cells
                continue
            rows.append((float(cells[0]), {h: int(v) for h, v in zip(header[1:], cells[1:])}))
    return header[1:], rows


def level_at(rows, t, name):
    level = rows[0][1][name]
    for when, levels in rows:
        if when > t:
            break
        level = levels[name]
    return level


def rising_edges(rows, name):
    out, prev = [], rows[0][1][name]
    for when, levels in rows:
        if levels[name] and not prev:
            out.append(when)
        prev = levels[name]
    return out


def fig_readback_capture():
    _, rows = load_capture("register-write-and-readback.csv")
    edges = rising_edges(rows, "CLK")
    period = min(b - a for a, b in zip(edges, edges[1:]))
    # Find the read command: a run of exactly 5 clock edges with LAT high.
    high = [level_at(rows, t, "LAT") for t in edges]
    start = None
    i = 0
    while i < len(edges):
        if high[i]:
            j = i
            while j + 1 < len(edges) and high[j + 1] and edges[j + 1] - edges[j] < 1.5 * period:
                j += 1
            if j - i + 1 == 5:
                start = i
            i = j + 1
        else:
            i += 1
    assert start is not None, "no 5-clock command in the capture"
    first = start - 3                                   # a few clocks of lead-in
    count = 3 + 5 + 64 + 3
    half = period / 2
    t0 = edges[first] - half                            # start of that clock's low half
    steps = count * 2
    tracks = []
    for label, column in (("DCLK", "CLK"), ("LE", "LAT"), ("SDO", "SDO")):
        tracks.append((label, [level_at(rows, t0 + (k + 0.5) * half, column) for k in range(steps)]))
    # Decode what came back: SDO sampled just before each following rising edge.
    words = []
    for chip in range(4):
        v = 0
        for bit in range(16):
            edge = edges[start + 5 + chip * 16 + bit]
            v = (v << 1) | level_at(rows, edge + 0.75 * period, "SDO")
        words.append(v)
    spans = [(6, 16, "read config 1: 5 clocks")]
    for chip, v in enumerate(words):
        a = (3 + 5 + chip * 16) * 2 + 1
        spans.append((a, a + 32, "chip %d: 0x%04X" % (4 - chip, v)))
    timing("readback-capture.svg", tracks, step=5.4, spans=spans, colours={"LE": BLUE, "SDO": RED})
    return words, period


def fig_scan_capture():
    """Returns the measured GCLK pulses between changes of row address A."""
    _, rows = load_capture("scan-rows.csv")
    a_changes, prev = [], rows[0][1]["A"]
    for when, levels in rows:
        if levels["A"] != prev:
            a_changes.append(when)
        prev = levels["A"]
    gclk = rising_edges(rows, "OE")
    counts = [sum(1 for t in gclk if a < t < b) for a, b in zip(a_changes, a_changes[1:])]
    periods = [b - a for a, b in zip(a_changes, a_changes[1:])]
    return counts, periods


# ---- block diagrams --------------------------------------------------------------

def box(x, y, w, h, label, sub=None, fill="#f3f4f6", stroke=INK):
    out = ["<rect x='%g' y='%g' width='%g' height='%g' rx='4' fill='%s' stroke='%s' stroke-width='1.2'/>"
           % (x, y, w, h, fill, stroke)]
    out.append(text(x + w / 2, y + h / 2 + (0 if sub else 4), label, 11, INK, "middle", "bold"))
    if sub:
        out.append(text(x + w / 2, y + h / 2 + 14, sub, 9.5, GREY, "middle"))
    return out


def arrow(x0, y0, x1, y1, colour=INK, label=None, above=True):
    out = ["<line x1='%g' y1='%g' x2='%g' y2='%g' stroke='%s' stroke-width='1.3' marker-end='url(#arr)'/>"
           % (x0, y0, x1, y1, colour)]
    if label:
        out.append(text((x0 + x1) / 2, (y0 + y1) / 2 + (-5 if above else 13), label, 9.5, GREY, "middle"))
    return out


DEFS = ("<defs><marker id='arr' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='7' markerHeight='7' "
        "orient='auto-start-reverse'><path d='M0 0 L10 5 L0 10 z' fill='%s'/></marker></defs>" % INK)


def fig_panel_block():
    body = [DEFS]
    body += box(10, 60, 86, 150, "HUB75 IN", "16-pin")
    body += box(126, 60, 70, 150, "MW245B", "buffers")
    y = 34
    rows = [("R1", RED), ("G1", GREEN), ("B1", BLUE), ("R2", RED), ("G2", GREEN), ("B2", BLUE)]
    for i, (name, colour) in enumerate(rows):
        yy = y + i * 34
        for c in range(4):
            body += box(250 + c * 74, yy, 62, 24, "SM16259", None, "#eef2ff")
            if c:
                body += arrow(250 + c * 74 - 12, yy + 12, 250 + c * 74, yy + 12, colour)
        body += arrow(196, 70 + i * 26, 250, yy + 12, colour, name)
        body += arrow(250 + 3 * 74 + 62, yy + 12, 250 + 3 * 74 + 62 + 34, yy + 12, colour)
    body += box(580, 60, 86, 150, "HUB75 OUT", "to next panel")
    body.append(text(374, 20, "six data chains, four chips each: 64 outputs = one 64-pixel row", 10.5, GREY, "middle"))
    body += arrow(96, 135, 126, 135)
    body += box(250, 246, 150, 34, "CLK, LAT, OE", "DCLK, LE, GCLK of every chip")
    body += box(250, 292, 150, 34, "A B C D E", "row address")
    body += box(430, 292, 236, 34, "74HC04 + 8 x SM5166PC", "switch one pair of LED rows on at a time")
    for x, y in ((172, 263), (150, 309)):
        body.append("<path d='M%g 210 V%g H250' fill='none' stroke='%s' stroke-width='1.3' "
                    "marker-end='url(#arr)'/>" % (x, y, INK))
    body += arrow(400, 309, 430, 309)
    save("panel-block.svg", svg(680, 336, body))


def fig_frame_sequence():
    body = [DEFS]
    steps = [("Config", "pre-active, then\nwrite config 1"),
             ("Frame data", "512 groups of 64 bits,\na data latch after each"),
             ("Settle", "50 or more GCLK\npulses, then stop GCLK"),
             ("VSYNC", "LE high for\n2 clocks"),
             ("Scan", "32 rows x 1027 GCLK,\nrepeated for ever")]
    w, h, gap = 118, 62, 16
    for i, (title, sub) in enumerate(steps):
        x = 8 + i * (w + gap)
        fill = "#eef2ff" if title != "Scan" else "#ecfdf5"
        body.append("<rect x='%g' y='22' width='%g' height='%g' rx='5' fill='%s' stroke='%s' stroke-width='1.2'/>"
                    % (x, w, h, fill, INK))
        body.append(text(x + w / 2, 41, title, 11.5, INK, "middle", "bold"))
        for j, line in enumerate(sub.split("\n")):
            body.append(text(x + w / 2, 57 + j * 12, line, 9.3, GREY, "middle"))
        if i:
            body += arrow(x - gap, 53, x, 53)
    body.append(text(8 + 1 * (w + gap) + w / 2, 14, "GCLK must be running", 9.5, BLUE, "middle"))
    body.append(text(8 + 3 * (w + gap) + w / 2, 14, "GCLK low and stopped", 9.5, RED, "middle"))
    # the "new frame" loop back
    x_scan = 8 + 4 * (w + gap) + w / 2
    x_data = 8 + 1 * (w + gap) + w / 2
    body.append("<path d='M%g 84 v34 H%g v-30' fill='none' stroke='%s' stroke-width='1.2' "
                "stroke-dasharray='4 3' marker-end='url(#arr)'/>" % (x_scan, x_data, GREY))
    body.append(text((x_scan + x_data) / 2, 131, "for the next picture: send frame data while scanning continues, "
                     "then VSYNC and restart the scan at row 0", 9.5, GREY, "middle"))
    save("frame-sequence.svg", svg(8 + 5 * (w + gap), 140, body))



# ---- bit-field diagrams ---------------------------------------------------------

def bitfield(name, fields, example=None, caption=None, nbits=16, cell=36):
    """A register drawn as a row of bit boxes, MSB on the left.
    fields: [(msb, lsb, label, fill)]; example: value whose bits are printed
    in the boxes (None leaves them empty)."""
    left, top = 12, 22
    width = left * 2 + nbits * cell
    body = []
    for i in range(nbits):
        bit = nbits - 1 - i
        x = left + i * cell
        body.append(text(x + cell / 2, top - 6, str(bit), 9.5, GREY, "middle"))
    for msb, lsb, label, fill in fields:
        x = left + (nbits - 1 - msb) * cell
        w = (msb - lsb + 1) * cell
        body.append("<rect x='%g' y='%g' width='%g' height='30' fill='%s' stroke='%s' stroke-width='1.2'/>"
                    % (x, top, w, fill, INK))
        for b in range(msb, lsb, -1):
            xb = left + (nbits - b) * cell
            body.append("<line x1='%g' y1='%g' x2='%g' y2='%g' stroke='%s' stroke-width='0.6'/>"
                        % (xb, top, xb, top + 30, GREY))
        if example is not None:
            for b in range(msb, lsb - 1, -1):
                xb = left + (nbits - 1 - b) * cell + cell / 2
                body.append(text(xb, top + 20, str((example >> b) & 1), 13, INK, "middle", "bold"))
        # bracket and label below
        body.append("<path d='M%g %g v6 H%g v-6' fill='none' stroke='%s' stroke-width='1'/>"
                    % (x + 3, top + 34, x + w - 3, INK))
        lines = label.split("\n")
        for j, line in enumerate(lines):
            body.append(text(x + w / 2, top + 54 + j * 12, line, 9.8, INK, "middle"))
    height = top + 54 + 12 * max(len(f[2].split("\n")) for f in fields) + 4
    if caption:
        body.append(text(left, height + 8, caption, 10, BLUE))
        height += 16
    save(name, svg(width, height, body))


F_KNOWN, F_PART, F_UNKNOWN, F_ZERO = "#dcfce7", "#fef3c7", "#f3f4f6", "#e0e7ff"


def fig_bitfields():
    bitfield("config1-bits.svg",
             [(15, 15, "?", F_UNKNOWN), (14, 13, "row timing\nmode", F_PART),
              (12, 8, "scan rows − 1", F_KNOWN), (7, 6, "?", F_UNKNOWN),
              (5, 0, "current gain G5..G0", F_KNOWN)],
             example=0x1F10,
             caption="Example shown: 0x1F10 = normal row timing, 32 scan rows (31), gain 0x10 (25 %)")
    bitfield("config2-bits.svg",
             [(15, 15, "?", F_UNKNOWN), (14, 12, "read back\ninverted", F_PART), (11, 0, "function unknown", F_UNKNOWN)],
             example=0x0000,
             caption="Power-up contents: 0x0000 (which reads back as 0x7000)")
    bitfield("word-bits.svg",
             [(15, 2, "brightness, 14 bits, most significant bit sent first", F_KNOWN),
              (1, 0, "sent as 0", F_ZERO)],
             example=0x3FFC,
             caption="Example shown: 0x3FFC, a quarter of full brightness")


def fig_command_ladder():
    """Every known command as an LE pulse against the same DCLK."""
    commands = [(1, "1  data latch"), (2, "2  VSYNC"), (4, "4  write config 1"),
                (5, "5  read config 1"), (8, "8  write config 2"), (10, "10  reset"),
                (13, "13  read config 2"), (14, "14  pre-active")]
    cycles, lead = 17, 1
    step, left, top, row_h, amp = 13, 132, 30, 26, 13
    width = left + cycles * 2 * step + 14
    body = []
    # clock on top, with the edge numbers
    base = top + amp
    pts = []
    for k, lv in enumerate(clock(cycles)):
        y = base - (amp if lv else 0)
        pts += [(left + k * step, y), (left + (k + 1) * step, y)]
    body.append(text(left - 10, base - 2, "DCLK", 11, INK, "end", "bold"))
    body.append("<polyline fill='none' stroke='%s' stroke-width='1.6' points='%s'/>"
                % (INK, " ".join("%.1f,%.1f" % q for q in pts)))
    for c in range(1, 15):
        x = left + ((lead + c - 1) * 2 + 1) * step
        body.append(text(x + step / 2, top - 6, str(c), 9, GREY, "middle"))
        body.append("<line x1='%g' y1='%g' x2='%g' y2='%g' stroke='%s' stroke-width='0.6' stroke-dasharray='2 3'/>"
                    % (x, top, x, top + (len(commands) + 1) * row_h + 4, LIGHT))
    for i, (n, label) in enumerate(commands):
        base = top + (i + 1) * row_h + amp + 8
        x0 = left
        xa = left + lead * 2 * step
        xb = left + (lead + n) * 2 * step
        x1 = left + cycles * 2 * step
        body.append(text(left - 10, base - 2, label, 10.5, BLUE, "end", "bold"))
        body.append("<polyline fill='none' stroke='%s' stroke-width='1.6' points='%g,%g %g,%g %g,%g %g,%g %g,%g %g,%g'/>"
                    % (BLUE, x0, base, xa, base, xa, base - amp, xb, base - amp, xb, base, x1, base))
    body.append(text(left, top + (len(commands) + 1) * row_h + 22,
                     "LE rises while DCLK is low and stays high across the numbered rising edges.", 10, GREY))
    save("commands.svg", svg(width, top + (len(commands) + 1) * row_h + 30, body))


def fig_frame_structure():
    """How a frame nests: rows, groups, words, bits."""
    W, left = 660, 12
    body = [DEFS]

    def bar(y, cells, title, note):
        body.append(text(left, y - 6, title, 10.5, INK, "start", "bold"))
        body.append(text(left + 84, y - 6, note, 9.5, GREY, "start"))
        n = len(cells)
        total = sum(w for _, w, _ in cells)
        x = left
        spans = []
        for label, w, fill in cells:
            cw = (W - left) * w / total
            body.append("<rect x='%g' y='%g' width='%g' height='24' fill='%s' stroke='%s' stroke-width='1'/>"
                        % (x, y, cw, fill, INK))
            body.append(text(x + cw / 2, y + 16, label, 9.8, INK, "middle"))
            spans.append((x, cw))
            x += cw
        return spans

    def zoom(y0, span, y1):
        x, w = span
        body.append("<path d='M%g %g L%g %g M%g %g L%g %g' stroke='%s' stroke-width='0.8' stroke-dasharray='3 3' fill='none'/>"
                    % (x, y0, left, y1, x + w, y0, W, y1, GREY))

    a = bar(26, [("row 0", 1.3, "#eef2ff"), ("row 1", 1, "white"), ("row 2", 1, "white"), ("...", 2.2, "white"),
                 ("row 31", 1, "white"), ("VSYNC", 0.8, "#fee2e2")],
            "One frame", "32 rows, then a VSYNC command")
    zoom(50, a[0], 82)
    b = bar(82, [("OUT15", 1.3, "#eef2ff"), ("OUT14", 1, "white"), ("OUT13", 1, "white"), ("...", 2.6, "white"),
                 ("OUT1", 1, "white"), ("OUT0", 1, "white")],
            "One row", "16 groups: one per driver output, 15 first")
    zoom(106, b[0], 138)
    c = bar(138, [("chip 4 (farthest)", 1, "#eef2ff"), ("chip 3", 1, "white"), ("chip 2", 1, "white"),
                  ("chip 1 (nearest the input)", 1, "white")],
            "One group", "one 16-bit word per chip; LE is high for the very last clock (red) = data latch")
    body.append("<rect x='%g' y='138' width='7' height='24' fill='%s'/>" % (W - 7, RED))
    zoom(162, c[0], 194)
    bar(194, [("bit 15", 1, "#eef2ff")] + [(str(i), 0.62, "white") for i in range(14, 1, -1)] +
        [("0", 0.62, "#e0e7ff"), ("0", 0.62, "#e0e7ff")],
        "One word", "most significant bit first; one bit per DCLK rising edge")
    body.append(text(left, 240, "All six data lines (R1 G1 B1 R2 G2 B2) carry their own word at the same time.", 10, GREY))
    save("frame-structure.svg", svg(W + 6, 248, body))


def fig_hub75():
    """The 16-pin connector with what each pin does on this panel."""
    pins = [("R1", "red data, rows 0-31", RED), ("G1", "green data, rows 0-31", GREEN),
            ("B1", "blue data, rows 0-31", BLUE), ("GND", "ground", GREY),
            ("R2", "red data, rows 32-63", RED), ("G2", "green data, rows 32-63", GREEN),
            ("B2", "blue data, rows 32-63", BLUE), ("E", "row address bit 4", INK),
            ("A", "row address bit 0", INK), ("B", "row address bit 1", INK),
            ("C", "row address bit 2", INK), ("D", "row address bit 3", INK),
            ("CLK", "DCLK: data clock", INK), ("LAT", "LE: commands", INK),
            ("OE", "GCLK: grayscale clock", "#b45309"), ("GND", "ground", GREY)]
    cx, top, pitch = 330, 20, 26
    body = ["<rect x='%g' y='%g' width='96' height='%g' rx='5' fill='#f3f4f6' stroke='%s' stroke-width='1.4'/>"
            % (cx - 48, top - 6, 8 * pitch + 6, INK),
            "<rect x='%g' y='%g' width='8' height='44' fill='white' stroke='%s' stroke-width='1.2'/>"
            % (cx - 54, top + 3.2 * pitch, INK)]
    for i, (name, role, colour) in enumerate(pins):
        row, right = divmod(i, 2)
        y = top + row * pitch + 10
        x = cx + (22 if right else -22)
        body.append("<circle cx='%g' cy='%g' r='8.5' fill='white' stroke='%s' stroke-width='1.2'/>" % (x, y, INK))
        body.append(text(x, y + 3.5, str(i + 1), 8.5, INK, "middle"))
        if right:
            body.append(text(cx + 58, y + 4, name, 11, colour, "start", "bold"))
            body.append(text(cx + 96, y + 4, role, 9.8, GREY, "start"))
        else:
            body.append(text(cx - 62, y + 4, name, 11, colour, "end", "bold"))
            body.append(text(cx - 98, y + 4, role, 9.8, GREY, "end"))
    body.append(text(cx, top + 8 * pitch + 18, "Input connector seen from the pin side, key notch on the left.",
                     9.8, GREY, "middle"))
    save("hub75.svg", svg(660, top + 8 * pitch + 28, body))

if __name__ == "__main__":
    fig_register_write()
    fig_data_latch()
    fig_scan_row()
    words, period = fig_readback_capture()
    print("  read-back capture decodes to:", " ".join("0x%04X" % w for w in words),
          " clock period %.2f us" % (period * 1e6))
    counts, periods = fig_scan_capture()
    print("  scan capture: GCLK pulses between row changes:", counts,
          " row period %.4f ms" % (1000 * sum(periods) / len(periods)))
    fig_panel_block()
    fig_frame_sequence()
    fig_bitfields()
    fig_command_ladder()
    fig_frame_structure()
    fig_hub75()

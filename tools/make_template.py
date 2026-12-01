#!/usr/bin/env python3
"""Generate keymap/corne-template.svg: a Corne drawn to match the real board.

Geometry (1u = 100 px, so MX pitch 19.05 mm = 100 px):
  * 3x6 column-staggered block, stagger per column from the real PCB.
  * Thumbs are rotated 0/15/30 deg relative to the block; the 3rd thumb is a
    1u x 1.5u key standing upright in its own (rotated) frame.
  * The whole half is tilted 15 deg, like the reference photo.
The case is the union of expanded key cells (drawn as overlapping rounded
rects), so it hugs the thumb cluster the way the real case does.
The glass plate, display module and screws are traced from the photo.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "keymap" / "corne-template.svg"

TILT = 15
STAGGER = [0.375, 0.375, 0.125, 0.0, 0.125, 0.25]   # per column, in u
PITCH = 100.0

# (cx, cy, rotation, width_u, height_u) of the thumb keys in the half frame.
THUMBS = [
    (398.0, 358.0, 0, 1.0, 1.0),
    (506.0, 375.0, 15, 1.0, 1.0),
    (619.0, 402.0, 30, 1.0, 1.5),
]

# Key cap tones sampled from the photo, brightened for display.
TONES = {
    "light": ("#b7bab9", "#d6d9d8"),
    "light2": ("#a3a7aa", "#bfc3c6"),
    "mid": ("#8c9093", "#a8acaf"),
    "dark": ("#666d77", "#818a96"),
}
CASE_RIM, CASE_OUTER, CASE_INNER = "#4a4e55", "#18191b", "#25272a"
EDGE_OUTER, EDGE_INNER = 12, 5      # how far the case extends past the key cells

SVG = "http://www.w3.org/2000/svg"


def cap(w_u, h_u, tone):
    rim, face = TONES[tone]
    w, h = w_u * PITCH - 9, h_u * PITCH - 9
    fw, fh = w - 17, h - 19
    return (
        f'<rect x="{-w/2:.1f}" y="{-h/2:.1f}" width="{w:.1f}" height="{h:.1f}" rx="13" fill="{rim}"/>'
        f'<rect x="{-fw/2:.1f}" y="{-h/2+6:.1f}" width="{fw:.1f}" height="{fh:.1f}" rx="10" fill="{face}"/>'
        '<g transform="translate(0,-3.5)"></g>')


# Straight-edged outline of the 3x6 block (left half, cell edges, 1u = 100).
# Top steps follow the column stagger; the bottom edge is one straight line.
BLOCK = [(0, 37.5), (200, 37.5), (200, 12.5), (300, 12.5), (300, 0), (400, 0),
         (400, 12.5), (500, 12.5), (500, 25), (600, 25), (600, 337.5), (0, 337.5)]

# The straight bottom edge ends at x=294 and steps diagonally down to the outer
# corner of the first thumb key, as on the real case (this triangle fills it).
BRIDGE = [(294, 337.5), (348, 337.5), (348, 408)]

# Glass plate over the controller (left half), traced from the photo. Its
# lower-left edge is cut diagonally and runs parallel to the 3rd thumb key's top
# edge, leaving a clear gap, so the key never sits on top of the glass.
PLATE = [(602, 43), (707, 43), (706, 342), (692, 351), (619, 304), (601, 301)]
SCREWS = [(612, 293), (687, 334)]


def case_shapes(keys):
    """Case layers in left-half coordinates: rim, outer, inner."""
    out = []
    for ext, colour in ((EDGE_OUTER + 3, CASE_RIM), (EDGE_OUTER, CASE_OUTER), (EDGE_INNER, CASE_INNER)):
        pts = " ".join(f"{x},{y}" for x, y in BLOCK)
        out.append(f'<polygon points="{pts}" fill="{colour}" stroke="{colour}" '
                   f'stroke-width="{2*ext}" stroke-linejoin="round"/>')
        pts = " ".join(f"{x},{y}" for x, y in BRIDGE)
        out.append(f'<polygon points="{pts}" fill="{colour}" stroke="{colour}" '
                   f'stroke-width="{2*ext}" stroke-linejoin="round"/>')
        pts = " ".join(f"{x},{y}" for x, y in PLATE)
        out.append(f'<polygon points="{pts}" fill="{colour}" stroke="{colour}" '
                   f'stroke-width="{2*(ext + 10)}" stroke-linejoin="round"/>')
        for (cx, cy, rot, w_u, h_u) in keys[18:]:      # thumb cells
            w, h = w_u * PITCH + 2 * ext, h_u * PITCH + 2 * ext
            out.append(
                f'<rect transform="translate({cx:.1f},{cy:.1f}) rotate({rot})" '
                f'x="{-w/2:.1f}" y="{-h/2:.1f}" width="{w:.1f}" height="{h:.1f}" '
                f'rx="{14 + ext/2:.0f}" fill="{colour}"/>')
    return out


def plate_art():
    """Glass plate and its two screws (left-half coordinates; mirrored on the right)."""
    pts = " ".join(f"{x},{y}" for x, y in PLATE)
    o = [f'<polygon points="{pts}" fill="#0b0c0e" fill-opacity="0.55" stroke="#c4c9ce" '
         f'stroke-width="2.5" stroke-linejoin="round"/>']
    for x, y in SCREWS:
        o.append(f'<circle cx="{x}" cy="{y}" r="7.5" fill="#0e0f10" stroke="#8d9298" stroke-width="2.5"/>')
    return o


MODULE_CX = 653.5   # centre of the display module, for un-mirroring it


def module_art():
    """Display module: same orientation on both halves (pins on the key side)."""
    o = [
         # black PCB, gold flex connector, grey screen, pads, pin header
         '<rect x="614" y="50" width="79" height="197" rx="4" fill="#0d0e10" stroke="#3a3e44" stroke-width="1.5"/>',
         '<rect x="628" y="50" width="55" height="12" rx="2" fill="#b3a58a"/>',
         '<rect x="623" y="80" width="62" height="146" rx="3" fill="#7b8086"/>',
         '<path d="M623,80 L685,80 L685,128 L623,170 Z" fill="#ffffff" opacity="0.07"/>']
    for i in range(5):
        o.append(f'<circle cx="{624 + i*14}" cy="243" r="3.6" fill="#8d9298" stroke="#2a2d31" stroke-width="1"/>')
    for i in range(14):
        o.append(f'<circle cx="{700 - i*0.35:.1f}" cy="{68 + i*11.6:.1f}" r="3.3" fill="#8d9298" stroke="#2a2d31" stroke-width="1"/>')
    o += ['<rect x="628" y="262" width="22" height="10" rx="2" fill="#5a5f66"/>',
          '<rect x="632" y="278" width="26" height="8" rx="2" fill="#3c4046"/>']
    return o


def half(sign, tones):
    """sign=+1 left half, -1 right half (mirrored). tones: 21 tone names."""
    keys = []   # (cx, cy, rot, w_u, h_u)
    for r in range(3):
        for c in range(6):
            keys.append((50 + 100 * c, PITCH * r + 50 + STAGGER[c] * PITCH, 0, 1.0, 1.0))
    keys += list(THUMBS)

    flip = "" if sign > 0 else ' transform="scale(-1,1)"'
    module = "".join(module_art())
    if sign < 0:   # the board is mirrored, the module is not
        module = f'<g transform="translate({2*MODULE_CX},0) scale(-1,1)">{module}</g>'
    out = [f'<g class="board"{flip}>' + "".join(case_shapes(keys)) + "".join(plate_art()) + module + "</g>"]
    for (cx, cy, rot, w_u, h_u), tone in zip(keys, tones):
        out.append(
            f'<g transform="translate({sign*cx:.1f},{cy:.1f}) rotate({sign*rot})">'
            f'{cap(w_u, h_u, tone)}</g>')
    return out


def main():
    L = ["light"] * 18 + ["light2", "dark", "mid"]
    R = ["light"] * 18 + ["light2", "dark", "mid"]
    R[0] = "mid"     # top-right corner key
    R[12] = "mid"    # bottom-right corner key (rows are listed outer -> inner)

    left = half(+1, L)
    right = half(-1, R)

    svg = (
        f'<svg xmlns="{SVG}" viewBox="0 0 1830.1 1830.1" width="1024" height="1024">\n'
        f'<g transform="translate(140.8,752.3) rotate({TILT} 700 0)">\n' + "\n".join(left) + "\n</g>\n"
        f'<g transform="translate(1689.2,752.3) rotate({-TILT} -700 0)">\n' + "\n".join(right) + "\n</g>\n</svg>\n")
    OUT.write_text(svg)
    print("wrote", OUT)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Render one SVG per layer from keymap/layers.json + keymap/corne-template.svg.

The template is a drawn Corne with 21 keys per half. We keep the key caps and
replace each key's legend with text from layers.json. Output SVGs are cropped
to the keyboard and every key group gets id="key-N" (N = ZMK position), so
highlighting a single key later is a one-line change.
"""
import copy
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "keymap" / "corne-template.svg"
LAYERS = ROOT / "keymap" / "layers.json"
OUT = ROOT / "extension" / "keyboard-layout@dobicinaitis.dev" / "layers"

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
Q = lambda tag: f"{{{SVG_NS}}}{tag}"

INK = "#1c1e21"
DIM = "#9d9b96"
ACCENT_CAP = "#9ec5f2"      # layer-key cap face
ACCENT_RIM = "#5f8fc7"
PAD = 70


def zmk_to_svg_index():
    """Map ZMK position (0..41) -> (half, child index inside that half)."""
    mapping = []
    for row in range(3):
        for col in range(6):
            mapping.append((0, row * 6 + col))
        for col in range(6):
            # Right half is listed outer->inner in the SVG; ZMK goes inner->outer.
            mapping.append((1, row * 6 + (5 - col)))
    mapping += [(0, 18 + i) for i in range(3)]
    mapping += [(1, 18 + (2 - i)) for i in range(3)]
    return mapping


def parse_transform(value):
    """'translate(x,y) rotate(a [cx cy])' -> list of 3x3-ish affine tuples."""
    m = [1, 0, 0, 1, 0, 0]  # a b c d e f

    def mul(m1, m2):
        a1, b1, c1, d1, e1, f1 = m1
        a2, b2, c2, d2, e2, f2 = m2
        return [a1*a2 + c1*b2, b1*a2 + d1*b2, a1*c2 + c1*d2, b1*c2 + d1*d2,
                a1*e2 + c1*f2 + e1, b1*e2 + d1*f2 + f1]

    for name, args in re.findall(r"(\w+)\(([^)]*)\)", value or ""):
        n = [float(x) for x in re.split(r"[ ,]+", args.strip()) if x]
        if name == "translate":
            t = [1, 0, 0, 1, n[0], n[1] if len(n) > 1 else 0]
        elif name == "rotate":
            a = math.radians(n[0])
            c, s = math.cos(a), math.sin(a)
            t = [c, s, -s, c, 0, 0]
            if len(n) == 3:
                t = mul(mul([1, 0, 0, 1, n[1], n[2]], t), [1, 0, 0, 1, -n[1], -n[2]])
        else:
            continue
        m = mul(m, t)
    return m


def apply(m, x, y):
    return m[0]*x + m[2]*y + m[4], m[1]*x + m[3]*y + m[5]


def mul(m1, m2):
    a1, b1, c1, d1, e1, f1 = m1
    a2, b2, c2, d2, e2, f2 = m2
    return [a1*a2 + c1*b2, b1*a2 + d1*b2, a1*c2 + c1*d2, b1*c2 + d1*d2,
            a1*e2 + c1*f2 + e1, b1*e2 + d1*f2 + f1]


def legend(label):
    """Return (<g> children xml, is_layer_key, is_transparent)."""
    layer_key = label.startswith("@")
    text = label[1:] if layer_key else label
    if not text:
        return "", layer_key, False
    transparent = text == "▽"
    lines = text.split("\n")
    longest = max(len(l) for l in lines)
    if len(lines) == 1:
        size = 29 if longest == 1 else 22 if longest <= 3 else 17 if longest <= 5 else 14
        ys = [10.5 * size / 29]
    else:
        size = 20 if longest <= 3 else 15
        ys = [-4, 18] if len(lines) == 2 else [-14, 4, 22]
    fill = DIM if transparent else INK
    out = []
    for line, y in zip(lines, ys):
        out.append(
            f'<text x="0" y="{y:.1f}" font-size="{size}" font-family="Montserrat, DejaVu Sans, sans-serif" '
            f'font-weight="700" fill="{fill}" text-anchor="middle">{escape(line)}</text>')
    return "".join(out), layer_key, transparent


def key_corners(half_m, key_el):
    km = parse_transform(key_el.get("transform"))
    full = mul(half_m, km)
    rect = key_el.find(Q("rect"))
    x, y = float(rect.get("x")), float(rect.get("y"))
    w, h = float(rect.get("width")), float(rect.get("height"))
    return [apply(full, px, py) for px, py in ((x, y), (x + w, y), (x, y + h), (x + w, y + h))]


def keys_of(half):
    """Key caps are the <g> children; the rest is board art (PCB, screws, ...)."""
    return [c for c in half if c.tag == Q("g") and c.get("class") != "board"]


def main():
    tree = ET.parse(TEMPLATE)
    root = tree.getroot()
    halves = [g for g in root if g.tag == Q("g")]
    if len(halves) != 2 or any(len(keys_of(h)) != 21 for h in halves):
        sys.exit(f"Unexpected template layout: {[len(keys_of(h)) for h in halves]}")

    half_m = [parse_transform(h.get("transform")) for h in halves]

    # Crop to the keyboard.
    pts = [p for hi, h in enumerate(halves) for k in keys_of(h) for p in key_corners(half_m[hi], k)]
    minx, maxx = min(p[0] for p in pts) - PAD, max(p[0] for p in pts) + PAD
    miny, maxy = min(p[1] for p in pts) - PAD, max(p[1] for p in pts) + PAD
    vb = (minx, miny, maxx - minx, maxy - miny)

    layers = json.loads(LAYERS.read_text())["layers"]
    mapping = zmk_to_svg_index()
    OUT.mkdir(parents=True, exist_ok=True)
    meta = []

    for layer in layers:
        keys = layer["keys"]
        if len(keys) != 42:
            sys.exit(f"Layer {layer['name']!r} has {len(keys)} keys, expected 42")
        r = copy.deepcopy(root)
        r.set("viewBox", "%.1f %.1f %.1f %.1f" % vb)
        r.set("width", "%d" % vb[2])
        r.set("height", "%d" % vb[3])
        rhalves = [g for g in r if g.tag == Q("g")]

        for pos, (hi, ci) in enumerate(mapping):
            key = keys_of(rhalves[hi])[ci]
            key.set("id", f"key-{pos}")
            inner = key.findall(Q("g"))[-1]
            for child in list(inner):
                inner.remove(child)
            body, layer_key, transparent = legend(keys[pos])
            rects = key.findall(Q("rect"))
            if layer_key:
                rects[0].set("fill", ACCENT_RIM)
                rects[1].set("fill", ACCENT_CAP)
            if body:
                frag = ET.fromstring(f'<g xmlns="{SVG_NS}">{body}</g>')
                inner.extend(list(frag))

        fname = re.sub(r"[^a-z0-9]+", "-", layer["name"].lower()).strip("-") + ".svg"
        ET.ElementTree(r).write(OUT / fname, encoding="utf-8", xml_declaration=True)
        meta.append({"name": layer["name"], "file": fname})

    (OUT / "index.json").write_text(json.dumps(
        {"aspect": vb[2] / vb[3], "layers": meta}, indent=2) + "\n")
    print(f"Wrote {len(meta)} layers to {OUT} (aspect {vb[2] / vb[3]:.2f})")


if __name__ == "__main__":
    main()

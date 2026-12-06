# SPDX-License-Identifier: Apache-2.0
"""structure_svg --model JSON --out SVG: what openEMS solves, for the
book's openEMS chapter, from kicad_em_model's model.json.

The modelled copper seen from above, the bottom layer first, so the top
covers it: the reference net (GND) in grey, darker on the top layer, and
the other nets in their own colours. The plated holes are white dots, and
each port a black ring at its pad, with a line to its reference pad if it
names one. The board's outline is a thin line.
The drawing has no text: svgpng draws none, and the book adds the labels.
SVG's Y grows down; the model's grows up, so it is flipped.
"""

import argparse
import json
import sys

# Fills by net; the reference net by layer. Any other net takes the next
# colour of OTHERS, in name order.
REFERENCE = "GND"
REFERENCE_FILL = {"B.Cu": "#c8c8c8", "F.Cu": "#9a9a9a"}
OTHERS = ["#1f77b4", "#d62728", "#2ca02c", "#9467bd"]
# Margin around the board, mm.
MARGIN = 0.5


def num(x):
    """A coordinate in mm, with 3 decimals; never "-0.000"."""
    t = "%.3f" % x
    return "0.000" if t == "-0.000" else t


def fills(nets):
    out, k = {}, 0
    for n in sorted(nets):
        if n == REFERENCE:
            continue
        out[n] = OTHERS[k % len(OTHERS)]
        k += 1
    return out


def svg(model):
    b = model["board"]
    x0, y0 = b["min_x"] - MARGIN, b["min_y"] - MARGIN
    w = b["max_x"] - b["min_x"] + 2 * MARGIN
    h = b["max_y"] - b["min_y"] + 2 * MARGIN
    top = b["max_y"] + MARGIN

    def pt(x, y):
        return "%s,%s" % (num(x - x0), num(top - y))

    colour = fills(model["nets"])
    order = [layer["name"] for layer in sorted(model["copper"], key=lambda layer: layer["z"])]
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="%smm" height="%smm" viewBox="0 0 %s %s">'
        % (num(w), num(h), num(w), num(h)),
        '<rect x="0" y="0" width="%s" height="%s" fill="#ffffff"/>' % (num(w), num(h)),
        '<rect x="%s" y="%s" width="%s" height="%s" fill="none" stroke="#000000" stroke-width="0.1"/>'
        % (num(MARGIN), num(MARGIN), num(w - 2 * MARGIN), num(h - 2 * MARGIN)),
    ]
    for layer in order:
        for s in model["shapes"]:
            if s["layer"] != layer:
                continue
            fill = REFERENCE_FILL.get(layer, "#9a9a9a") if s["net"] == REFERENCE else colour[s["net"]]
            out.append('<polygon points="%s" fill="%s"/>' % (" ".join(pt(x, y) for x, y in s["points"]), fill))
    for hole in model["holes"]:
        x, y = pt(hole["x"], hole["y"]).split(",")
        out.append('<circle cx="%s" cy="%s" r="%s" fill="#ffffff"/>' % (x, y, num(hole["drill"] / 2)))
    for p in model["ports"]:
        x, y = pt(p["x"], p["y"]).split(",")
        if p.get("ref_pad"):
            # A port to a reference pad: a line from its pad to that pad.
            rx, ry = pt(p["ref_x"], p["ref_y"]).split(",")
            out.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#000000" stroke-width="0.15"/>' % (x, y, rx, ry))
        out.append('<circle cx="%s" cy="%s" r="0.4" fill="none" stroke="#000000" stroke-width="0.15"/>' % (x, y))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    with open(a.model, encoding="utf-8") as f:
        model = json.load(f)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg(model))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

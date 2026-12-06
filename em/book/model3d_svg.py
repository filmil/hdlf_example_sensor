# SPDX-License-Identifier: Apache-2.0
"""model3d_svg --model JSON --out SVG: what openEMS solves, in 3D, for the
book's openEMS chapter, from kicad_em_model's model.json.

An axonometric view from above and to the front: the bottom copper, the
dielectric as a see-through slab, the top copper on it, each via a
barrel through the slab, and each port a black line from its pad: to its
reference pad along the layer if it names one, or else down to the
copper layer it is measured against. The board is 1.6 mm thick and
tens of mm across, so the thickness is drawn ZSCALE times larger, or the
layers would touch. Colours are those of structure_svg. No text: svgpng
draws none, and the book adds the labels.
"""

import argparse
import json
import math
import sys

import structure_svg

# The view: the board turned AZIMUTH degrees about Z, then seen from
# ELEVATION degrees above its plane.
AZIMUTH = -30.0
ELEVATION = 35.0
# How much thicker than it is the board is drawn.
ZSCALE = 4.0
# Margin around the drawing, mm.
MARGIN = 1.0
SLAB_FILL = "#e3d6a8"
SLAB_OPACITY = "0.35"


def project(x, y, z):
    """The drawing's (x, y) of a model point, in mm, Y up."""
    a, e = math.radians(AZIMUTH), math.radians(ELEVATION)
    u = x * math.cos(a) - y * math.sin(a)
    v = x * math.sin(a) + y * math.cos(a)
    return u, v * math.sin(e) + z * ZSCALE * math.cos(e)


def svg(model):
    b = model["board"]
    copper = sorted(model["copper"], key=lambda layer: layer["z"])
    z_of = {layer["name"]: layer["z"] for layer in copper}
    z_lo, z_hi = copper[0]["z"], copper[-1]["z"]
    box = [(b["min_x"], b["min_y"]), (b["max_x"], b["min_y"]), (b["max_x"], b["max_y"]), (b["min_x"], b["max_y"])]

    # The drawing's extent, from the board's corners top and bottom.
    pts = [project(x, y, z) for x, y in box for z in (z_lo, z_hi)]
    x0 = min(p[0] for p in pts) - MARGIN
    x1 = max(p[0] for p in pts) + MARGIN
    y0 = min(p[1] for p in pts) - MARGIN
    y1 = max(p[1] for p in pts) + MARGIN
    w, h = x1 - x0, y1 - y0
    num = structure_svg.num

    def pt(x, y, z):
        u, v = project(x, y, z)
        return "%s,%s" % (num(u - x0), num(y1 - v))

    def poly(points, z, fill, extra=""):
        return '<polygon points="%s" fill="%s"%s/>' % (" ".join(pt(x, y, z) for x, y in points), fill, extra)

    colour = structure_svg.fills(model["nets"])

    def fill(s):
        if s["net"] == structure_svg.REFERENCE:
            return structure_svg.REFERENCE_FILL.get(s["layer"], "#9a9a9a")
        return colour[s["net"]]

    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="%smm" height="%smm" viewBox="0 0 %s %s">'
        % (num(w), num(h), num(w), num(h)),
        '<rect x="0" y="0" width="%s" height="%s" fill="#ffffff"/>' % (num(w), num(h)),
    ]
    # Bottom up: each layer's copper, then the slab above it; the vias go
    # in before the top layer's copper, which covers their tops.
    def vias():
        for hole in model["holes"]:
            zs = [z_of[layer] for layer in hole["layers"] if layer in z_of] or [z_lo, z_hi]
            a, c = pt(hole["x"], hole["y"], min(zs)), pt(hole["x"], hole["y"], max(zs))
            out.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#5a4a2a" stroke-width="%s"/>'
                       % (*a.split(","), *c.split(","), num(max(hole["drill"], 0.2))))

    for i, layer in enumerate(copper):
        if i == len(copper) - 1:
            vias()
        for s in model["shapes"]:
            if s["layer"] == layer["name"]:
                out.append(poly(s["points"], layer["z"], fill(s)))
        if i + 1 < len(copper):
            za, zb = layer["z"], copper[i + 1]["z"]
            # The slab's four sides, then its top, all see-through.
            for k in range(4):
                (xa, ya), (xb, yb) = box[k], box[(k + 1) % 4]
                side = '<polygon points="%s %s %s %s" fill="%s" fill-opacity="%s" stroke="#8a7a4a" stroke-width="0.05"/>' % (
                    pt(xa, ya, za), pt(xb, yb, za), pt(xb, yb, zb), pt(xa, ya, zb), SLAB_FILL, SLAB_OPACITY)
                out.append(side)
            out.append(poly(box, zb, SLAB_FILL, ' fill-opacity="%s" stroke="#8a7a4a" stroke-width="0.05"' % SLAB_OPACITY))
    # The ports: from the pad to its reference pad along the layer, or else
    # down to the copper below it (kicad_em_sim measures such a pad against
    # the nearest copper layer away from it).
    for p in model["ports"]:
        z = z_of[p["layer"]]
        if p.get("ref_pad"):
            # Against a reference pad: along the layer (kicad_em_model puts
            # it on the port's), to that pad.
            a, c = pt(p["x"], p["y"], z), pt(p["ref_x"], p["ref_y"], z)
        else:
            below = [zz for zz in z_of.values() if zz < z] or [zz for zz in z_of.values() if zz > z]
            ref = max(below) if all(zz < z for zz in below) else min(below)
            a, c = pt(p["x"], p["y"], z), pt(p["x"], p["y"], ref)
        out.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#000000" stroke-width="0.15"/>'
                   % (*a.split(","), *c.split(",")))
        out.append('<circle cx="%s" cy="%s" r="0.4" fill="none" stroke="#000000" stroke-width="0.15"/>'
                   % tuple(a.split(",")))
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

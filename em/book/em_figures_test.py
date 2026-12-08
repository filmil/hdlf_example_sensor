# SPDX-License-Identifier: Apache-2.0
"""The openEMS chapter's figures, before and after the GND pour, as built
from //em:usb_se_model_nopour and //em:usb_se_model.

No solver: they need only the model, so CI runs this. Each figure is its
width in the book, under 300 KB, has no text, and shows copper and the
port.
"""

import os
import struct
import unittest

# The figures' widths in the book, px: half and full.
WIDTHS = {"structure": 700, "model3d": 1350}
MAX_BYTES = 300 * 1024


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("%s: not a PNG" % path)
    return struct.unpack(">II", head[16:24])


class FiguresTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Keyed by <variant>/<file>, such as before/structure.png.
        cls.out = {"/".join(p.split("/")[-2:]): p for p in os.environ["FIGURES"].split()}

    def test_figures(self):
        self.assertEqual(sorted({k.split("/")[0] for k in self.out}), ["after", "before"])
        for (variant, fig), width in [((v, f), w) for v in ["after", "before"] for f, w in WIDTHS.items()]:
            name = variant + "/" + fig
            for ext in [".svg", ".png"]:
                self.assertLess(os.path.getsize(self.out[name + ext]), MAX_BYTES, name + ext)
            with open(self.out[name + ".svg"], encoding="utf-8") as f:
                svg = f.read()
            self.assertNotIn("<text", svg, name)
            # Copper, and the port: its ring at the pad and its line to
            # the reference pad.
            self.assertGreater(svg.count("<polygon"), 10, name)
            self.assertIn('r="0.4" fill="none" stroke="#000000"', svg, name)
            self.assertIn('stroke="#000000" stroke-width="0.15"/>', svg, name)
            self.assertEqual(png_size(self.out[name + ".png"])[0], width, name)

    def test_before_and_after_differ(self):
        # The after model has the pour, the before GND traces: the
        # drawings differ. (Not by size: the pour is one polygon of few
        # points, the traces many.)
        for fig in WIDTHS:
            with open(self.out["before/%s.svg" % fig], encoding="utf-8") as f:
                before = f.read()
            with open(self.out["after/%s.svg" % fig], encoding="utf-8") as f:
                after = f.read()
            self.assertNotEqual(before, after, fig)


if __name__ == "__main__":
    unittest.main()

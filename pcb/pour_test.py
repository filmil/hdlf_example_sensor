# SPDX-License-Identifier: Apache-2.0
"""Checks that the board has its GND pour, filled, and that the board
without it has none.

    pour_test.py BOARD.kicad_pcb NOPOUR.kicad_pcb FILL_REPORT.md

The DRC alone would pass a board whose pour came out empty while
Freerouting routed GND as tracks; this test would not.
"""

import re
import sys
import unittest

# The pour covers most of the 49 by 29 mm bottom layer; the keep-outs, the
# slot and the bottom layer's tracks take the rest.
MIN_FILLED_MM2 = 500.0

ARGS = None


def gnd_zones(text):
    """The text of each zone on net GND."""
    out = []
    for m in re.finditer(r"\(zone\b", text):
        depth, i = 0, m.start()
        while True:
            c = text[i]
            depth += c == "("
            depth -= c == ")"
            i += 1
            if depth == 0:
                break
        zone = text[m.start():i]
        if '(net_name "GND")' in zone:
            out.append(zone)
    return out


class PourTest(unittest.TestCase):
    def test_board_has_a_filled_pour(self):
        with open(ARGS[0], encoding="utf-8") as f:
            zones = gnd_zones(f.read())
        self.assertEqual(len(zones), 1, "want one GND zone on the board")
        self.assertIn('(layer "B.Cu")', zones[0])
        self.assertIn("(filled_polygon", zones[0], "the GND pour is not filled")

    def test_nopour_board_has_none(self):
        with open(ARGS[1], encoding="utf-8") as f:
            self.assertEqual(gnd_zones(f.read()), [])

    def test_fill_report(self):
        with open(ARGS[2], encoding="utf-8") as f:
            rows = [r for r in f if r.startswith("| GND | B.Cu |")]
        self.assertEqual(len(rows), 1, "the fill report has no GND row on B.Cu")
        area = float(rows[0].rstrip().rstrip("|").split("|")[-1])
        self.assertGreater(area, MIN_FILLED_MM2)


if __name__ == "__main__":
    ARGS = sys.argv[1:4]
    unittest.main(argv=sys.argv[:1])

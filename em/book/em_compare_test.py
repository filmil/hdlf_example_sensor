# SPDX-License-Identifier: Apache-2.0
"""Before against after: the two sims ran the same way, on boards that
differ by the pour, and their results differ.

Tagged fdtd: it needs both solver runs.
"""

import os
import unittest

# What both sims must share: the band, its grid, the mesh's largest cell,
# the air, the steps and the TDR's step. (The cell count and the time
# simulated follow the copper, which differs.)
SAME = ["f_start_ghz", "f_stop_ghz", "points", "mesh_max_mm", "air_mm", "steps", "tdr_rise_ps", "ports"]


def rows(path):
    with open(path, encoding="utf-8") as f:
        return [line.rstrip("\n").split("\t") for line in f]


class CompareTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        files = os.environ["BOOK_FILES"].split()
        # Keyed by <variant>/<file>, such as before/setup.tsv.
        cls.out = {"/".join(p.split("/")[-2:]): p for p in files}

    def test_same_setup(self):
        before = dict(rows(self.out["before/setup.tsv"])[1:])
        after = dict(rows(self.out["after/setup.tsv"])[1:])
        for k in SAME:
            self.assertEqual(before[k], after[k], k)

    def test_same_columns_and_grid(self):
        for name in ["s_params.tsv", "impedance.tsv", "tdr_se.tsv", "setup.tsv"]:
            b, a = rows(self.out["before/" + name]), rows(self.out["after/" + name])
            self.assertEqual(b[0], a[0], name)
        b, a = rows(self.out["before/impedance.tsv"]), rows(self.out["after/impedance.tsv"])
        self.assertEqual([r[0] for r in b], [r[0] for r in a])

    def test_the_pour_shows(self):
        # D+ with its far end open is a capacitor at 100 MHz; the pour adds
        # capacitance to ground, so its reactance shrinks by more than 10 %.
        b = rows(self.out["before/impedance.tsv"])[1]
        a = rows(self.out["after/impedance.tsv"])[1]
        self.assertEqual((b[0], a[0]), ("100000000", "100000000"))
        xb, xa = float(b[2]), float(a[2])
        self.assertLess(xb, 0)
        self.assertLess(xa, 0)
        self.assertLess(abs(xa), 0.9 * abs(xb), "reactance before %g, after %g ohm" % (xb, xa))


if __name__ == "__main__":
    unittest.main()

# SPDX-License-Identifier: Apache-2.0
"""One variant's tables (before or after the GND pour), as built from its
usb_se_sim.

Tagged fdtd: it needs the solver's run. The tables agree with the sim's
own Touchstone file and TDR; the result is passive and the port does not
float. em_figures_test checks the figures, which need no solver.
"""

import os
import unittest

import em_tables

def rows(path):
    with open(path, encoding="utf-8") as f:
        return [line.rstrip("\n").split("\t") for line in f]


class BookTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sim = os.environ["SIM_DIR"]
        cls.out = {os.path.basename(p): p for p in os.environ["BOOK_FILES"].split()}
        cls.n, cls.z0, cls.freqs, cls.S = em_tables.read_touchstone(
            os.path.join(cls.sim, os.environ["SIM_NAME"] + ".s1p"))

    def test_grid(self):
        # 100 MHz to 6 GHz in 100 MHz steps, against 50 ohm.
        self.assertEqual((self.n, self.z0), (1, 50))
        self.assertEqual(len(self.freqs), 60)
        self.assertAlmostEqual(self.freqs[0], 1e8, delta=1)
        self.assertAlmostEqual(self.freqs[-1], 6e9, delta=1)
        for name in ["s_params.tsv", "impedance.tsv"]:
            got = [int(r[0]) for r in rows(self.out[name])[1:]]
            self.assertEqual(got, [round(f) for f in self.freqs], name)

    def test_passive(self):
        for f, s in zip(self.freqs, self.S):
            self.assertLessEqual(abs(s[0][0]), 1.05, "|S11| at %g Hz" % f)

    def test_port_does_not_float(self):
        # The port names a reference pad, so the report may not say its pad
        # has nothing under it, and the port is no open circuit: D+ with its
        # far end open looks like a capacitor at low frequency, not an
        # infinite impedance (S11 exactly 1).
        with open(os.path.join(self.sim, "report.md"), encoding="utf-8") as f:
            self.assertNotIn("no modelled copper under", f.read())
        self.assertGreater(abs(self.S[0][0][0] - 1), 1e-3, "S11 at 100 MHz is 1: an open circuit")
        z = em_tables.zin(self.S[0][0][0], self.z0)
        self.assertLess(z.imag, 0, "D+ at 100 MHz should look capacitive: %s" % z)

    def test_tables_match_the_sim(self):
        self.assertEqual(rows(self.out["s_params.tsv"]), list(em_tables.s_params_rows(self.freqs, self.S)))
        self.assertEqual(rows(self.out["impedance.tsv"]), list(em_tables.impedance_rows(self.freqs, self.S, self.z0)))
        got = rows(self.out["tdr_se.tsv"])
        self.assertEqual(got[0], ["t_ps", "zse_esd"])
        self.assertEqual(got[1:], rows(os.path.join(self.sim, "tdr.tsv"))[1:])
        setup = dict(rows(self.out["setup.tsv"])[1:])
        self.assertEqual((setup["ports"], setup["points"]), ("1", "60"))


if __name__ == "__main__":
    unittest.main()

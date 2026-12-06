# SPDX-License-Identifier: Apache-2.0
"""The openEMS chapter's tables and figures, as built from //em:usb_se_sim.

Tagged fdtd: it needs the solver's run. The tables agree with the sim's
own Touchstone file and TDR; the result is passive and the port does not
float; the figures are the book's widths, small, and have no text.
"""

import os
import struct
import unittest

import em_tables

# The figures' widths in the book, px: half and full.
WIDTH = 700
FULL_WIDTH = 1350
MAX_BYTES = 300 * 1024


def rows(path):
    with open(path, encoding="utf-8") as f:
        return [line.rstrip("\n").split("\t") for line in f]


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("%s: not a PNG" % path)
    return struct.unpack(">II", head[16:24])


class BookTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sim = os.environ["SIM_DIR"]
        cls.out = {os.path.basename(p): p for p in os.environ["BOOK_FILES"].split()}
        cls.n, cls.z0, cls.freqs, cls.S = em_tables.read_touchstone(os.path.join(cls.sim, "usb_se_sim.s1p"))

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
        self.assertLess(abs(self.S[0][0][0]), 0.9999)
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

    def test_figures(self):
        for name, width in [("structure", WIDTH), ("model3d", FULL_WIDTH)]:
            for ext in [".svg", ".png"]:
                self.assertLess(os.path.getsize(self.out[name + ext]), MAX_BYTES, name + ext)
            with open(self.out[name + ".svg"], encoding="utf-8") as f:
                self.assertNotIn("<text", f.read(), name)
            self.assertEqual(png_size(self.out[name + ".png"])[0], width, name)


if __name__ == "__main__":
    unittest.main()

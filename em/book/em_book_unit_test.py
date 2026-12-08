# SPDX-License-Identifier: Apache-2.0
"""The book tools on made-up input: no openEMS run, so CI runs it."""

import os
import re
import tempfile
import unittest

import em_tables
import model3d_svg
import structure_svg


def touchstone(d, name, n, rows, z0=50):
    """Writes rows, each (f, S as a list of lists), the way kicad_em_sim
    does: four pairs a line, a frequency's first line led by it."""
    path = os.path.join(d, "%s.s%dp" % (name, n))
    with open(path, "w") as f:
        f.write("! made up\n# Hz S RI R %g\n" % z0)
        for fr, s in rows:
            if n == 2:
                vals = [s[0][0], s[1][0], s[0][1], s[1][1]]
                f.write("%.6e %s\n" % (fr, " ".join("%.6e %.6e" % (v.real, v.imag) for v in vals)))
                continue
            for i in range(n):
                pairs = ["%.6e %.6e" % (v.real, v.imag) for v in s[i]]
                for c in range(0, n, 4):
                    lead = "%.6e" % fr if i == 0 and c == 0 else " " * 12
                    f.write("%s %s\n" % (lead, " ".join(pairs[c:c + 4])))
    return path


REPORT = """# usb_sim

openEMS FDTD, 4 ports, each excited in turn; copper as sheets.

* Band: 0.1 to 6 GHz, 60 points.
* Mesh: 2689008 cells, at most 0.25 mm; 4 mm of air, its outer 8 cells an absorbing boundary (PML).
* Each run takes 20000 time steps.
* Ports: lumped, 50 ohm, from the pad to the nearest copper layer with copper under it.
* TDR: a step of 161 ps rise time (10 to 90 %), over the 2877 ps each run simulated.
"""


class TouchstoneTest(unittest.TestCase):
    def test_four_ports(self):
        with tempfile.TemporaryDirectory() as d:
            s = [[complex(i, j) for j in range(4)] for i in range(4)]
            n, z0, freqs, S = em_tables.read_touchstone(touchstone(d, "x", 4, [(1e8, s), (2e8, s)]))
        self.assertEqual((n, z0, freqs), (4, 50, [1e8, 2e8]))
        self.assertEqual(S[1][2][3], complex(2, 3))

    def test_two_ports_order(self):
        with tempfile.TemporaryDirectory() as d:
            s = [[1 + 0j, 2 + 0j], [3 + 0j, 4 + 0j]]
            _, _, _, S = em_tables.read_touchstone(touchstone(d, "x", 2, [(1e9, s)]))
        self.assertEqual(S[0], s)

    def test_one_port(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "x.s1p")
            with open(path, "w") as f:
                f.write("# Hz S RI R 50\n1e8 0.5 0.25\n2e8 0.1 0\n")
            n, _, freqs, S = em_tables.read_touchstone(path)
        self.assertEqual((n, freqs, S[0]), (1, [1e8, 2e8], [[complex(0.5, 0.25)]]))

    def test_bad_options(self):
        with tempfile.TemporaryDirectory() as d:
            for opts in ["# Hz S RI R", "# Hz S RI R 50 extra", "# Hz S MA R 50"]:
                path = os.path.join(d, "x.s1p")
                with open(path, "w") as f:
                    f.write(opts + "\n1e8 0.5 0\n")
                with self.assertRaises(ValueError, msg=opts):
                    em_tables.read_touchstone(path)

    def test_main_name_and_out_dir(self):
        # --name picks <name>.s1p; --out_dir is made if missing.
        with tempfile.TemporaryDirectory() as d:
            sim = os.path.join(d, "sim")
            os.mkdir(sim)
            touchstone(sim, "usb_se_sim_nopour", 1, [(1e8, [[0.5 + 0j]])])
            with open(os.path.join(sim, "tdr.tsv"), "w") as f:
                f.write("t_ps\tZ_P1\n-1.000\t50.0000\n")
            with open(os.path.join(sim, "report.md"), "w") as f:
                f.write(REPORT.replace("4 ports", "1 port"))
            out = os.path.join(d, "x", "before")
            em_tables.main(["--sim", sim, "--name", "usb_se_sim_nopour", "--out_dir", out])
            self.assertEqual(sorted(os.listdir(out)), ["impedance.tsv", "s_params.tsv", "setup.tsv", "tdr_se.tsv"])

    def test_bad_count(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "x.s2p")
            with open(path, "w") as f:
                f.write("# Hz S RI R 50\n1e9 1 2 3\n")
            with self.assertRaises(ValueError):
                em_tables.read_touchstone(path)


class TablesTest(unittest.TestCase):
    def test_s_params(self):
        rows = list(em_tables.s_params_rows([1e8], [[[0.5 + 0j]]]))
        self.assertEqual(rows, [["f_hz", "s11_db"], ["100000000", "-6.021"]])

    def test_impedance(self):
        # S11 = 0.5 against 50 ohm: 150 ohm.
        rows = list(em_tables.impedance_rows([1e8], [[[0.5 + 0j]]], 50))
        self.assertEqual(rows, [["f_hz", "re_zse_esd", "im_zse_esd"], ["100000000", "150.000", "0.000"]])

    def test_renamed(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "tdr.tsv")
            with open(path, "w") as f:
                f.write("t_ps\tZ_P1\tZ_P2\n-1.000\t100.0000\t99.0000\n")
            self.assertEqual(list(em_tables.renamed(path, ["t_ps", "a", "b"])),
                             [["t_ps", "a", "b"], ["-1.000", "100.0000", "99.0000"]])
            with self.assertRaises(ValueError):
                list(em_tables.renamed(path, ["t_ps", "a"]))
            # A short row, and an empty file.
            with open(path, "w") as f:
                f.write("t_ps\tZ_P1\n-1.000\n")
            with self.assertRaises(ValueError):
                list(em_tables.renamed(path, ["t_ps", "a"]))
            open(path, "w").close()
            with self.assertRaises(ValueError):
                list(em_tables.renamed(path, ["t_ps", "a"]))

    def test_no_negative_zero(self):
        self.assertEqual(em_tables.fmt(-0.0001, 3), "0.000")
        self.assertEqual(em_tables.fmt(-0.5, 3), "-0.500")

    def test_setup(self):
        rows = dict(list(em_tables.setup_rows(REPORT))[1:])
        self.assertEqual(rows, {
            "f_start_ghz": "0.1", "f_stop_ghz": "6", "points": "60",
            "mesh_cells": "2689008", "mesh_max_mm": "0.25", "air_mm": "4",
            "steps": "20000", "tdr_rise_ps": "161", "simulated_ps": "2877", "ports": "4",
        })

    def test_setup_one_port_and_fractions(self):
        # "1 port" and fractional times read too.
        report = REPORT.replace("4 ports", "1 port").replace("2877 ps", "2877.5 ps")
        rows = dict(list(em_tables.setup_rows(report))[1:])
        self.assertEqual((rows["ports"], rows["simulated_ps"]), ("1", "2877.5"))

    def test_setup_missing(self):
        with self.assertRaises(ValueError):
            list(em_tables.setup_rows("# nothing\n"))


MODEL = {
    "board": {"min_x": 0, "min_y": 0, "max_x": 10, "max_y": 5, "thickness": 1.6},
    "copper": [{"name": "F.Cu", "z": 1.6, "thickness": 0.035}, {"name": "B.Cu", "z": 0, "thickness": 0.035}],
    "nets": ["GND", "USB_DM", "USB_DP"],
    "ports": [{"name": "P1", "pad": "U4.4", "net": "USB_DP", "layer": "F.Cu", "x": 1, "y": 4}],
    "holes": [{"net": "GND", "x": 5, "y": 1, "drill": 0.3, "size": 0.6, "layers": ["F.Cu", "B.Cu"]}],
    "shapes": [
        {"layer": "F.Cu", "net": "USB_DP", "points": [[1, 4], [9, 4], [9, 3.8], [1, 3.8]]},
        {"layer": "B.Cu", "net": "GND", "points": [[0, 0], [10, 0], [10, 5], [0, 5]]},
    ],
}


class StructureTest(unittest.TestCase):
    def test_drawing(self):
        s = structure_svg.svg(MODEL)
        self.assertNotIn("<text", s)
        # 10 by 5 mm and a 0.5 mm margin.
        self.assertIn('width="11.000mm" height="6.000mm"', s)
        # The bottom layer first, so the top covers it.
        self.assertLess(s.index("#c8c8c8"), s.index("#d62728"))
        # Y flipped: y = 4 is 1.5 mm from the top.
        self.assertIn("1.500,1.500", s)
        self.assertEqual(s.count("<circle"), 2)

    def test_reference_pad_port(self):
        m = dict(MODEL, ports=[dict(MODEL["ports"][0], ref_pad="U4.6", ref_x=1, ref_y=2)])
        s = structure_svg.svg(m)
        # A line from the pad (1.5, 1.5 in the drawing) to the reference
        # pad, 2 mm lower (3.5).
        self.assertIn('x1="1.500" y1="1.500" x2="1.500" y2="3.500"', s)
        # In 3D, along the layer: from the pad to the reference pad, both
        # projected at the top layer's height.
        s3 = model3d_svg.svg(m)
        (u1, v1), (u2, v2) = model3d_svg.project(1, 4, 1.6), model3d_svg.project(1, 2, 1.6)
        # The line's two ends differ as the projections of the two pads do.
        line = [l for l in s3.splitlines() if l.startswith("<line") and 'stroke="#000000"' in l][0]
        x1, y1, x2, y2 = [float(v) for v in re.findall(r'[xy][12]="([-\d.]+)"', line)]
        self.assertAlmostEqual(x2 - x1, u2 - u1, places=2)
        self.assertAlmostEqual(-(y2 - y1), v2 - v1, places=2)


class Model3dTest(unittest.TestCase):
    def test_drawing(self):
        s = model3d_svg.svg(MODEL)
        self.assertNotIn("<text", s)
        # The bottom copper, then the slab, then the top copper.
        self.assertLess(s.index("#c8c8c8"), s.index(model3d_svg.SLAB_FILL))
        self.assertLess(s.index(model3d_svg.SLAB_FILL), s.index("#d62728"))
        # Four sides and a top for the one slab.
        self.assertEqual(s.count(model3d_svg.SLAB_FILL), 5)
        # A via barrel and a port line; the port's ring.
        self.assertEqual(s.count("<line"), 2)
        self.assertEqual(s.count("<circle"), 1)

    def test_thickness_drawn_larger(self):
        # A point on the top copper sits ZSCALE times higher than 1.6 mm
        # alone would put it.
        _, lo = model3d_svg.project(0, 0, 0)
        _, hi = model3d_svg.project(0, 0, 1.6)
        self.assertAlmostEqual(hi - lo, 1.6 * model3d_svg.ZSCALE * 0.8191520, places=5)


if __name__ == "__main__":
    unittest.main()

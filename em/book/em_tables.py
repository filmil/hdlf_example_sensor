# SPDX-License-Identifier: Apache-2.0
"""em_tables --sim DIR [--name NAME] --out_dir DIR: the openEMS chapter's
tables, from a usb_se_sim's outputs (//em:usb_se_sim, the board with its
GND pour, or //em:usb_se_sim_nopour, without).

usb_se_sim's one port is D+ alone at the ESD part, against its GND pin,
50 ohm. It writes:

  s_params.tsv   f_hz, then s11_db: D+'s return loss at the ESD end
  impedance.tsv  f_hz, then D+'s input impedance there (ohm), real and
                 imaginary (re_zse_esd, im_zse_esd)
  tdr_se.tsv     usb_se_sim's tdr.tsv, its columns named: t_ps, then
                 D+'s TDR impedance (zse_esd)
  setup.tsv      the numbers the text quotes, from the sim's report.md: a
                 key and a value per line

Every number has a fixed format, so the files' bytes depend only on the
sim's. Pure Python: the book's tables need no numpy.
"""

import argparse
import math
import os
import re
import sys

def read_touchstone(path):
    """Reads a Touchstone 1.1 file of N ports, S in real and imaginary
    (RI), as kicad_em_sim writes it. Returns (n, z0, freqs, S), where
    S[k][i][j] is S(i+1, j+1) at freqs[k], in Hz.

    The port count comes from the extension, .s<N>p. A frequency's data
    are N*N complex numbers, row by row: for N > 2 a row takes one or
    more lines, and only a frequency's first line starts with it; for
    N = 2 the order is S11 S21 S12 S22, on one line.
    """
    m = re.search(r"\.s(\d+)p$", path)
    if not m:
        raise ValueError("%s: not a .s<N>p file" % path)
    n = int(m.group(1))
    z0 = None
    nums = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.split("!", 1)[0].strip()
            if not line:
                continue
            if line.startswith("#"):
                opts = line[1:].upper().split()
                if len(opts) != 5 or opts[:4] != ["HZ", "S", "RI", "R"]:
                    raise ValueError("%s: options %r, want Hz S RI R <z0>" % (path, line))
                z0 = float(opts[4])
                continue
            nums += [float(x) for x in line.split()]
    if z0 is None:
        raise ValueError("%s: no option line" % path)
    per = 1 + 2 * n * n
    if len(nums) % per:
        raise ValueError("%s: %d numbers, not a multiple of %d" % (path, len(nums), per))
    freqs, S = [], []
    for k in range(0, len(nums), per):
        freqs.append(nums[k])
        vals = [complex(nums[k + 1 + 2 * i], nums[k + 2 + 2 * i]) for i in range(n * n)]
        if n == 2:
            s11, s21, s12, s22 = vals
            S.append([[s11, s12], [s21, s22]])
        else:
            S.append([vals[i * n:(i + 1) * n] for i in range(n)])
    return n, z0, freqs, S


def db(s):
    """|s| in dB, floored at -240 dB."""
    return 20 * math.log10(max(abs(s), 1e-12))


def zin(s, z0):
    """The input impedance of a reflection s against z0."""
    if s == 1:
        return complex(math.inf, 0)
    return z0 * (1 + s) / (1 - s)


def fmt(x, digits):
    """A number with `digits` decimals; never "-0.0..."."""
    t = "%.*f" % (digits, x)
    return t[1:] if re.fullmatch(r"-0\.?0*", t) else t


def s_params_rows(freqs, S):
    """D+'s S11, from usb_se_sim's one port."""
    yield ["f_hz", "s11_db"]
    for f, s in zip(freqs, S):
        yield ["%d" % round(f), fmt(db(s[0][0]), 3)]


def impedance_rows(freqs, S, z0):
    """D+'s input impedance at the ESD end."""
    yield ["f_hz", "re_zse_esd", "im_zse_esd"]
    for f, s in zip(freqs, S):
        z = zin(s[0][0], z0)
        yield ["%d" % round(f), fmt(z.real, 3), fmt(z.imag, 3)]


def renamed(path, names):
    """A sim's tdr.tsv, its header replaced by names, its rows as they are."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    if len(lines) < 2:
        raise ValueError("%s: no data" % path)
    head = lines[0].split("\t")
    if len(head) != len(names):
        raise ValueError("%s: %d columns, want %d" % (path, len(head), len(names)))
    yield names
    for n, line in enumerate(lines[1:], 2):
        row = line.split("\t")
        if len(row) != len(names):
            raise ValueError("%s:%d: %d columns, want %d" % (path, n, len(row), len(names)))
        yield row


# What setup.tsv takes from report.md, by the lines kicad_em_sim writes.
REPORT = [
    (r"^\* Band: ([\d.]+) to ([\d.]+) GHz, (\d+) points\.", ["f_start_ghz", "f_stop_ghz", "points"]),
    (r"^\* Mesh: (\d+) cells, at most ([\d.]+) mm; ([\d.]+) mm of air", ["mesh_cells", "mesh_max_mm", "air_mm"]),
    (r"^\* Each run takes (\d+) time steps\.", ["steps"]),
    (r"^\* TDR: a step of ([\d.]+) ps rise time .*, over the ([\d.]+) ps each run simulated\.",
     ["tdr_rise_ps", "simulated_ps"]),
    (r"^openEMS FDTD, (\d+) ports?\b", ["ports"]),
]


def setup_rows(report):
    found = {}
    for line in report.splitlines():
        for pattern, keys in REPORT:
            m = re.match(pattern, line)
            if m:
                found.update(zip(keys, m.groups()))
    missing = [k for _, keys in REPORT for k in keys if k not in found]
    if missing:
        raise ValueError("report.md has no %s" % ", ".join(missing))
    yield ["key", "value"]
    for _, keys in REPORT:
        for k in keys:
            yield [k, found[k]]


def write(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write("\t".join(r) + "\n")


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sim", required=True, help="the kicad_em_sim's output directory")
    ap.add_argument("--name", default="usb_se_sim", help="the sim's name, for its <name>.s1p")
    ap.add_argument("--out_dir", required=True)
    a = ap.parse_args(argv)
    n, z0, freqs, S = read_touchstone(os.path.join(a.sim, a.name + ".s1p"))
    if n != 1:
        raise ValueError("%d ports, want 1" % n)
    os.makedirs(a.out_dir, exist_ok=True)
    out = lambda name: os.path.join(a.out_dir, name)  # noqa: E731
    write(out("s_params.tsv"), s_params_rows(freqs, S))
    write(out("impedance.tsv"), impedance_rows(freqs, S, z0))
    write(out("tdr_se.tsv"), renamed(os.path.join(a.sim, "tdr.tsv"), ["t_ps", "zse_esd"]))
    with open(os.path.join(a.sim, "report.md"), encoding="utf-8") as f:
        write(out("setup.tsv"), setup_rows(f.read()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

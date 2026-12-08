<!-- SPDX-License-Identifier: Apache-2.0 -->
# The openEMS chapter's tables and figures

bazel-cad-book pins this repository and takes these files through its
`example_file` rule for its openEMS chapter, so its plots follow the board.
The chapter shows the board before its GND pour and after it, so every
table and figure comes twice, in `before/` (`//pcb:sensor_nopour`) and
`after/` (`//pcb:sensor`, the board), with the same names in both.
The book draws the plots itself, in TikZ, from the tables. The two figures
here are the model's copper, flat and in 3D: each an SVG, and a PNG made
from it at the book's width (700 or 1350 pixels at 300 dpi), under
300 KB.

Each file below is in both `before/` and `after/`, such as
`before/s_params.tsv` and `after/s_params.tsv`.

| Target | Files | What |
|---|---|---|
| `:tables_before`, `:tables_after` | `s_params.tsv` | Per frequency (`f_hz`), D+'s return loss at the ESD end, in dB (`s11_db`), against 50 ohm. |
| | `impedance.tsv` | Per frequency, D+'s input impedance there, real and imaginary (ohm): `re_zse_esd`, `im_zse_esd`. |
| | `tdr_se.tsv` | the sim's TDR, its columns named: the time (`t_ps`), then D+'s TDR impedance (`zse_esd`), not clipped. |
| | `setup.tsv` | The numbers the text quotes, from the sim's report: the band and its points, the mesh's cells and largest cell, the air, the time steps, the time each run simulates, the TDR step's rise time, and the ports. |
| `:before/structure`, `:after/structure` | `structure.svg/.png` | What openEMS solves, from above: GND in grey (darker on top), D+ and D- in colour, the vias as white dots, the port a black ring at its pad with a line to its reference pad, and
the board's outline. No text: the book adds the labels. Half width. |
| `:before/model3d`, `:after/model3d` | `model3d.svg/.png` | The same model in 3D, from above and to the front: the bottom copper, the dielectric as a see-through slab, the top copper, the vias as barrels through it, and the port a black line from its pad to its reference pad, along the layer. The thickness is drawn 4 times larger, or the layers would touch. Same colours, no text. Full width. |

The board before its pour has no plane under the USB pads (GND is
traces), so the port is measured against a reference pad beside it, not
the copper under it, on both boards alike:
`//em:usb_se_sim` (after) and `//em:usb_se_sim_nopour` (before) measure D+ alone at the ESD part, against that part's
own GND pin (U4.4 to U4.2), 50 ohm. D+ on its own depends on the ground
under it entirely, so it shows what a ground pour changes. Differential
ports (D+ against D-) read as open circuits on both boards, for a reason
not yet found (https://github.com/filmil/bazel_rules_em/issues/16), so
there is no differential table.

The tables and everything that uses them need the solver's runs, one per
board, about 3 minutes each on the build machine, so they are tagged `fdtd`: build or test them with
`--config=fdtd`. The figures need only the models, so the default build
makes them.

The checks:
- `:em_book_unit_test`: the Touchstone reader, the impedance sum, the report reader and both drawings, on made-up input.
  No solver: CI runs it.
- `:em_figures_test`: each figure is its width (700 or 1350 pixels),
  under 300 KB, has no `<text>`, and shows copper and the port; after
  differs from before. No
  solver: CI runs it.
- `:em_book_test_before`, `:em_book_test_after` (`fdtd`): the tables agree with the sim's Touchstone
  file and its `tdr.tsv`, on its frequency grid. S11 is passive. The
  port does not float: the report says no pad has nothing under it, and
  D+ looks like a capacitor at 100 MHz, not an open circuit.
- `:em_compare_test` (`fdtd`): before and after ran with the same band,
  grid, mesh, air, steps and TDR step, their tables have the same
  columns, and the pour shows: D+'s reactance at 100 MHz is more than
  10 % smaller after.
- `:em_book_determinism_test` (`fdtd`): two builds give the same bytes.
  It solves twice.

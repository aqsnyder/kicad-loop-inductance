# kicad-loop-inductance

**Loop inductance of the switching loops on a KiCad board, in nH, solved from the real copper with FastHenry.**

A DC/DC converter, a boost or a charge pump is only as quiet as its hot loop is small. KiCad's DRC can't
see that, and an autorouter doesn't care. This tool reads the `.kicad_pcb`, takes the tracks, vias and
filled pours of each loop you name, hands them to [FastHenry](https://github.com/ediloren/FastHenry2)
(the MIT inductance solver), and reports the inductance the switch sees. Give a loop a limit and the
check fails when layout makes it worse, on your PC or in CI.

```
$ kicad-loop-inductance hw/tag-board/tag-board.kicad_pcb
| Loop | L (nH) | Limit (nH) | R (mΩ) | Result |
|---|---|---|---|---|
| EPD boost: Q2, D1, VGH cap C14 | 51.6 | 8 | 238 | OVER LIMIT |
| Module supply: U1 VDD, C5 (100n) | 3.5 | 5 | 15 | ok |
```

## Install

```
pip install git+https://github.com/aqsnyder/kicad-loop-inductance
kicad-loop-inductance-fasthenry       # builds the solver into ~/.local/bin (or the folder you name)
```

Python 3.11 or newer and numpy. No KiCad install is needed: only the board file is read.

FastHenry isn't on PyPI or in the distro repositories, so `kicad-loop-inductance-fasthenry` clones it at
a pinned commit and builds it (needs git, make and a C compiler; about 20 seconds). The tool looks for
`fasthenry` in `--fasthenry`, then `$FASTHENRY`, then `PATH`, then `~/.local/bin`. On Windows, run it
under WSL.

## The loops file

Loops are listed in `<board>.loops.toml` beside the board (or `-c FILE`):

```toml
freq = 10e6      # Hz the loop is solved at (default 10 MHz)
margin = 4.0     # mm of pour meshed around each loop's pads (default 4)
mesh = 0.5       # mm pour grid (default 0.5)

[[loop]]
name = "EPD boost: Q2, D1, VGH cap C14"
port = "Q2:3-2"                             # the loop is opened here: L is what this part sees
path = ["R2:1-2", "C14:2-1", "D1:1-2"]     # the other parts, shorted pad to pad
max_nH = 8                                  # optional limit
```

A step is `REF:PAD-PAD`. Write the steps in the order the current goes round, starting at the port: it
leaves the port's second pad, enters the next part at its first pad, and so on back to the port's first
pad. The tool checks that each step ends on the net the next one starts on, and says which hop has no
copper if the loop is open. `freq`, `margin` and `mesh` can also be set per loop. Where a part has
several pads with the same name, the nearest one is used.

### Which loop to name

The hot loop is the one whose current switches on and off each cycle. A loop in series with the power
inductor doesn't count: its few nH add to µH.

| Converter | Hot loop | Port |
|---|---|---|
| Buck | input cap, high-side switch, low-side switch or diode | the IC's VIN and GND pins, through the input cap |
| Boost | switch, diode, output cap | the switch |
| Charge pump | switch, flying cap, diode, reservoir cap | the switch |
| IC decoupling | supply pin, cap, ground pin | the IC's supply and ground pins |

## What the number means

`L` is the inductance of the copper loop at `freq`, with every part in the loop replaced by a short
between its pads. Compare it between layouts of the same loop: halve it and the ringing energy halves.
As a rough guide (*guess*, from typical two-layer layouts), a tight loop of 0402 to 0603 parts lands
at 2 to 6 nH; tens of nH means the parts are spread out or the return path is cut.

`R` is the copper's AC resistance at `freq`.

## What is modelled, and what isn't

- **Tracks and arcs**: every one on the loop's nets, board-wide, cut where tracks, vias and pads meet.
- **Vias and through-hole pads**: a bar between the layers with the hole's cross-section.
- **Pours**: the filled copper saved in the board, as a grid of filaments within `margin` of the loop.
  Fill the zones and save before running. Slots and clearances in the fill stay open.
- **Parts**: shorts between pad centres, at copper level. Package and capacitor ESL are not included,
  so the result is the layout's share of the loop.
- **Not modelled**: dielectric (no capacitance, so no resonance), copper on nets outside the loop,
  and eddy currents in pours beyond `margin`.

Pour features narrower than the grid can be missed: with thermal spokes of 0.3 mm on a loop's pads,
use `mesh = 0.15` for that loop.

### Checked against

| Case | Textbook | Solved |
|---|---|---|
| 20 × 10 mm rectangle of 0.3 mm track | 53.0 nH (Grover) | 51.6 nH |
| 20 mm of 0.3 mm track, 1 mm over a pour | 13.1 nH (microstrip) plus two vias | 14.0 nH |
| The same track with the return 5 mm away on the same layer | | 37.8 nH |

These run as tests (`pytest`); they skip where `fasthenry` isn't installed.

Mesh size on a 40 × 14 mm loop over a broken pour: 53.3 nH at 0.8 mm, 51.6 at 0.5, 50.5 at 0.35.
Solve time grows fast with the grid (1 s, 28 s, 81 s), so 0.5 mm is the default.

## Options

| Option | |
|---|---|
| `-c FILE` | loops file, if not `<board>.loops.toml` |
| `--loop TEXT` | only loops whose name contains TEXT (repeatable) |
| `--json FILE` | write the results as JSON too |
| `--keep DIR` | keep each loop's FastHenry input, to open in FastHenry or inspect |
| `--jobs N` | loops solved at once (default 2) |

Exit code 0: every loop is closed and within its limit. 1: a loop is open or over its limit.
2: the board, the loops file or FastHenry couldn't be used.

## In CI

```yaml
- run: pip install git+https://github.com/aqsnyder/kicad-loop-inductance@v0.1.1
- run: kicad-loop-inductance-fasthenry
- run: kicad-loop-inductance hw/my-board/my-board.kicad_pcb | tee -a "$GITHUB_STEP_SUMMARY"
  shell: bash        # bash runs with pipefail, so the step fails when a loop does
```

No KiCad is needed in the job, and the table lands in the run summary.

## Development

```
pip install -e ".[test]"
kicad-loop-inductance-fasthenry
pytest
```

## Licence

MIT. FastHenry is a separate program under its own licence and isn't included here.

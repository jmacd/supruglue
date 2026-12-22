# UI-1203 / Sensus cape — schematic as code

> **⚠️ WORK IN PROGRESS / HYPOTHETICAL** — see [`../hardware.md`](../hardware.md).

This directory captures the BeagleBone Black interface circuit
([`../sensus_bbb_interface.svg`](../sensus_bbb_interface.svg)) as an executable
[SKiDL](https://devbisme.github.io/skidl/) schematic, so the design is
reviewable in code and the netlist/BOM regenerate deterministically — no
hand-drawing required. This plays to software strengths: the *design* lives in
the repo; only the final PCB layout/routing needs a GUI (KiCad) or a fab's
design service.

## Files

- [`cape.py`](cape.py) — the schematic as code (parts, nets, connections).
- [`pinmux.md`](pinmux.md) — **BeagleBone Black** pin choice (P8_11/P8_15) and
  device-tree / `config-pin` enablement.
- [`pocketbeagle2.md`](pocketbeagle2.md) — **PocketBeagle 2 (AM62x)** variant:
  pin choice (P1_29/P1_31) and k3 device-tree overlay enablement.
- `cape.net` — generated KiCad-compatible netlist (import target for layout).
- `cape_bom.csv` — generated bill of materials.

`cape.net` and `cape_bom.csv` are generated artifacts; regenerate them rather
than editing by hand.

## Regenerate

```sh
python3 -m venv .venv-hw          # from the repo root; .venv-hw is git-ignored
.venv-hw/bin/pip install skidl
cd lib/ui1203/hardware
../../../.venv-hw/bin/python cape.py   # writes cape.net and cape_bom.csv
```

## Design notes

- **CLK/PWR:** BBB 3.3 V PRU0 output (R30_15) → 74AHCT125 buffer (VCC = 5 V) → 220 Ω series →
  meter RED. Buffer `1OE` tied low (enabled); unused gates: inputs low, `/OE`
  high, outputs left floating.
- **DATA:** meter GREEN (open collector) → 220 Ω series → node → BBB PRU0 input (R31_15),
  with a 10 kΩ pull-up to 3.3 V (keeps the input at a BBB-safe 3.3 V high).
- **Protection:** a unidirectional TVS on each exposed meter line (cathode on
  the line, anode to GND) plus a 0.1 µF decoupling cap on the buffer VCC.
- **Pins:** signals are on **P8_11 (clock out) / P8_15 (data in)** — the
  lowest-conflict PRU0 pins; power/ground on P9. See
  [`pinmux.md`](pinmux.md) for the rationale and device-tree enablement.
  Confirm on hardware during Phase 0.

### Expected ERC output

`ERC()` reports **0 errors** and 6 benign warnings:

- 3 × "unconnected pin" for the three unused 74AHCT125 outputs — correct; a
  buffer output must not be tied.
- 3 × "insufficient drive on net GND" — ground is physically supplied by the
  BBB, which has no schematic driver symbol here.

Values marked `TVS_uni_5V0` / `TVS_uni_3V3` and the 220 Ω series resistors are
starting points to confirm during Phase 0 bring-up.

# PocketBeagle 2 (AM62x) variant

> **⚠️ WORK IN PROGRESS / HYPOTHETICAL** — see [`../hardware.md`](../hardware.md).
> Pin and register values below are taken from upstream BeagleBoard sources
> (cited at the end); confirm against the board's System Reference Manual and on
> real hardware during bring-up.

This is the PocketBeagle 2 counterpart to [`pinmux.md`](pinmux.md) (which covers
the BeagleBone Black). Both boards are first-class targets for this reader.

## What's shared vs. what's different

**Shared — the interface circuit is essentially identical.** PB2's GPIO is still
**3.3 V and not 5 V tolerant**, and the meter still needs 5 V. So the 74AHCT125
buffer + 3.3 V pull-up + TVS design in
[`sensus_bbb_interface.svg`](../sensus_bbb_interface.svg) and
[`cape.py`](cape.py) carries over unchanged; only the **host-header connector**
(which pins the signals land on) differs.

**Different — the platform.** PB2 is a different SoC and needs its own pin pick,
device-tree enablement, and PRU firmware port.

| | BeagleBone Black | PocketBeagle 2 |
|---|---|---|
| SoC | AM335x (single Cortex-A8) | **AM62x / AM6254** (quad Cortex-A53 + M4F) |
| PRU | PRU-ICSS, R30/R31, up to 32 out / 30 in | **PRUSS** (PR0_PRU0), R30/R31 single-cycle, ~16 out / 16 in |
| PRU mux mode | mode 6 | **mode 5** (`AM62X_IOPAD(..., 5)`) |
| Pin enablement | `config-pin`, overlays, or baked DTS | **k3 device-tree overlay only** (no `config-pin`) |
| Header | P8 / P9 (2× 2×23, BBB cape) | **P1 / P2** (2× 2×18, PocketBeagle form factor) |
| 5 V for buffer | SYS_5V on P9_7 | VIN / USB-C VBUS on the header (confirm pin via SRM) |
| GPIO | 3.3 V, not 5 V tolerant | 3.3 V, not 5 V tolerant (same) |

## PRU pins on the AM62x

An important structural fact: on the AM62x the **PRU0 GP signals are muxed onto
the VOUT0 (display) pads**. In the default PB2 pinmux those pads come up as plain
GPIO (mode 7), i.e. they are *not* driving a display — so re-muxing them to the
PRU (mode 5) conflicts with nothing enabled out of the box. (The tradeoff is only
that a parallel-RGB display cape can't coexist with PRU0 GP use.)

Each PRU0 GP pad carries both an output (`R30`/GPO) and an input (`R31`/GPI) at
the same bit index; the pad's `PIN_OUTPUT` vs `PIN_INPUT` config selects the
direction.

### Recommended pin pair

Chosen to stay clear of the board's fixed/shared functions (ADC `AINx`, the
MSPM0 SWD pins, I²C1, and the debug UART), both on the P1 header:

| Signal     | Header | SoC ball | Pad offset | PRU function      | R-reg bit | GPIO      |
|------------|--------|----------|------------|-------------------|-----------|-----------|
| CLK / PWR  | P1_29  | Y20      | `0x00FC`   | `PR0_PRU0_GPO7`   | R30 bit 7 | GPIO0_62  |
| DATA       | P1_31  | Y22      | `0x00F0`   | `PR0_PRU0_GPI4`   | R31 bit 4 | GPIO0_59  |

(Plenty of alternates exist — e.g. P2_24/Y23/`0x00D0`/GPO14, P2_28/AB24/`0x00F8`/
GPO6 — all on VOUT0 pads. Pick to suit board routing.)

## Enablement — device-tree overlay

Model it on the upstream `k3-am62-pocketbeagle2-pru0-out.dtso`. Clock is an
output; data is an input on the matching GPI bit. Because the cape supplies an
external 10 kΩ pull-up on DATA and drives CLK push-pull through the buffer, no
internal pulls are requested.

```dts
// SPDX-License-Identifier: GPL-2.0-only OR MIT
/dts-v1/;
/plugin/;

#include "ti/k3-pinctrl.h"

&main_pmx0 {
    ui1203_pru0_pins: ui1203-pru0-pins {
        pinctrl-single,pins = <
            AM62X_IOPAD(0x00fc, PIN_OUTPUT|PIN_DRIVE_STRENGTH_NOMINAL, 5) /* P1_29 (Y20) VOUT0_DE.PR0_PRU0_GPO7   -> CLK out */
            AM62X_IOPAD(0x00f0, PIN_INPUT |PIN_DRIVE_STRENGTH_NOMINAL, 5) /* P1_31 (Y22) VOUT0_DATA14.PR0_PRU0_GPI4 <- DATA in */
        >;
    };
};

&pru0 {
    pinctrl-names = "default";
    pinctrl-0 = <&ui1203_pru0_pins>;
    status = "okay";
};
```

In firmware: drive the clock via `R30` bit 7 and sample data via `R31` bit 4.

## Firmware port notes

- The AM62x PRUSS is a different subsystem generation from the AM335x PRU-ICSS:
  the **memory map, base addresses, and linker/loader differ**, so the existing
  reader's PRU firmware must be re-targeted (via the TI PRU SDK / `pru-rproc` on
  the k3 kernel). The R30/R31 single-cycle I/O model itself is the same.
- PRU GP width is narrower (~16 vs 32), which is irrelevant here — we use two
  pins.
- Loading: PB2 uses `remoteproc`/`pru-rproc`; no `config-pin`.

## Power and mechanical (confirm before layout)

- **5 V** for the 74AHCT125 is available from VIN / USB-C VBUS on the header, but
  the exact header pin numbers for 5 V, 3.3 V, and GND must be taken from the PB2
  System Reference Manual pinout (they are power rails, not in the pinmux DTS).
- **Mechanical:** this is a PocketBeagle-form board (P1/P2, 2×18), **not** a BBB
  cape — a separate board outline/footprint from the BBB cape. The schematic's
  buffer + protection stage is shared; only the host-header connector changes.

## References

- PocketBeagle 2 overview & specs:
  <https://docs.beagleboard.org/boards/pocketbeagle-2/index.html>
- Upstream PRU0 overlay (pad/mux reference):
  `beagleboard/BeagleBoard-DeviceTrees:src/arm64/overlays/k3-am62-pocketbeagle2-pru0-out.dtso`
- PB2 pinmux + `gpio-line-names` (header↔ball↔GPIO map):
  `beagleboard/BeagleBoard-DeviceTrees:src/arm64/ti/k3-am62-pocketbeagle2-pinmux.dtsi`
- PRU GPIO access discussion (config-pin removed on PB2):
  <https://forum.beagleboard.org/t/pru-gpio-access-in-the-pocketbeagle2/42264>

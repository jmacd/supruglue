# BeagleBone Black pin enablement (device tree / pinmux)

> **⚠️ WORK IN PROGRESS / HYPOTHETICAL** — see [`../hardware.md`](../hardware.md).
> Pin values here are the design intent; confirm on real hardware during the
> Phase 0 breadboard test.
>
> For the **PocketBeagle 2 (AM62x)** target, see
> [`pocketbeagle2.md`](pocketbeagle2.md) instead — different SoC, pins, and
> enablement.

Getting pins *electrically connected* on a BeagleBone Black is easy; getting the
kernel to *enable them with the right mux mode* is the part that trips people up.
This document records the pin choice and three ways to enable it, from the
quickest bench path to the most robust deployment path.

## Pins

| Signal       | Pin    | PRU function          | Plain GPIO | Direction |
|--------------|--------|-----------------------|------------|-----------|
| CLK / PWR    | P8_11  | `pr1_pru0_pru_r30_15` | `gpio1_13` | output (BBB &rarr; buffer &rarr; meter) |
| DATA         | P8_15  | `pr1_pru0_pru_r31_15` | `gpio1_15` | input (meter &rarr; BBB) |

### Why these pins (lowest conflict for broad users)

The two things that consume pins on almost every BBB image are the **on-board
eMMC** (P8_3–6, P8_20–25) and the **HDMI/LCD framer** (P8_27–46, plus McASP0
audio on P9_25/28/29/30/31). P8_11 and P8_15 fall in the free gap between those
two zones, so they are available on stock images **without disabling HDMI or
eMMC**, and they don't touch I²C2 (P9_19/P9_20, which is also the cape-ID EEPROM
bus).

They also serve both reader implementations:

- **PRU bit-banger:** P8_11 = R30_15 (output register), P8_15 = R31_15 (input
  register) — single-instruction, deterministic toggling/sampling.
- **Plain GPIO reader:** the same balls are `gpio1_13` / `gpio1_15`.

**Variant caveat:** these are chosen for the standard BeagleBone Black. Board
variants reserve pins differently (BeagleBone Black Wireless uses extra pins for
the WL1835 module; PocketBeagle has an entirely different header). Verify against
your exact board before committing a layout.

## Mux value derivation

The AM335x pin-config byte (pinctrl-single) packs:

| bit | meaning                         |
|-----|---------------------------------|
| 2:0 | mux mode (PRU = **mode 6**)     |
| 3   | pull **disable** (1 = disabled) |
| 4   | pull up/down select             |
| 5   | **RXACTIVE** (1 = input buffer enabled) |
| 6   | slew (0 = fast)                 |

Because the cape supplies an **external 10 kΩ pull-up** on DATA and drives CLK
push-pull through the buffer, disable the internal pulls (bit 3 = 1). The classic
gotcha: an **input pin reads nothing unless RXACTIVE (bit 5) is set**.

| Pin   | Role   | bits                               | value |
|-------|--------|------------------------------------|-------|
| P8_11 | output | mode6 + pull-disable               | `0x0E` |
| P8_15 | input  | mode6 + pull-disable + RXACTIVE    | `0x2E` |

Control-module register offsets (for the DTS below): P8_11 = `gpmc_ad13` @
`0x834`; P8_15 = `gpmc_ad15` @ `0x83C`. In `pinctrl-single` the offset is
register − `0x800`, i.e. `0x034` and `0x03C`.

---

## Tier 1 — `config-pin` (runtime, no compiling)

Fastest path for bench bring-up. The stock `cape-universal` overlay is loaded by
default on current images, so just set the modes after boot:

```sh
config-pin P8_11 pruout   # CLK  -> PRU0 R30_15
config-pin P8_15 pruin    # DATA <- PRU0 R31_15
# plain-GPIO reader instead? use:  config-pin P8_11 out  /  config-pin P8_15 in
```

Make it persistent with a small systemd unit or an `@reboot` entry if you stay
on this approach.

## Tier 2 — U-boot overlay (persistent, image-level)

Compile a `.dtbo` that declares the pinmux group and enables it from
`/boot/uEnv.txt` (`uboot_overlay_addr...`). Works, but it is the fiddliest path
and is why many people avoid overlays entirely. Prefer Tier 1 for iteration and
Tier 3 for deployment.

## Tier 3 — Kernel-baked pinmux (most robust)

Since you build your own kernels, bake the mux straight into the board DTS so the
pins come up correct every boot with no capemgr, overlay, or `config-pin`. Add a
pinmux group in the `am33xx_pinmux` node and reference it from the PRU
(`pruss`/`pru-rproc`) consumer node.

Modern (macro) form:

```dts
&am33xx_pinmux {
    ui1203_pins: ui1203-pins {
        pinctrl-single,pins = <
            AM33XX_IOPAD(0x834, PIN_OUTPUT | MUX_MODE6)  /* P8_11 CLK  -> pru0 r30_15 */
            AM33XX_IOPAD(0x83c, PIN_INPUT  | MUX_MODE6)  /* P8_15 DATA <- pru0 r31_15 */
        >;
    };
};
```

Raw-value form (equivalent; `PIN_OUTPUT`=`0x0E`, `PIN_INPUT`=`0x2E` once the mode
bits are OR'd in):

```dts
pinctrl-single,pins = <
    0x034 0x0E   /* P8_11 gpmc_ad13 -> pr1_pru0_pru_r30_15, output, pull off */
    0x03c 0x2E   /* P8_15 gpmc_ad15 -> pr1_pru0_pru_r31_15, input (RXACTIVE), pull off */
>;
```

Then have the PRU consumer claim the group:

```dts
&pruss { /* or the pru-rproc / remoteproc node for your kernel */
    pinctrl-names = "default";
    pinctrl-0 = <&ui1203_pins>;
};
```

For a plain-GPIO (non-PRU) build, use `MUX_MODE7` (gpio) instead of `MUX_MODE6`
and claim the group from the consuming driver/node.

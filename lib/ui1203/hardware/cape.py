#!/usr/bin/env python3
"""UI-1203 / Sensus BeagleBone Black cape - schematic as code (SKiDL).

WORK IN PROGRESS / HYPOTHETICAL. This captures the interface circuit from
lib/ui1203/sensus_bbb_interface.svg as an executable, reviewable, in-repo
schematic. Running it regenerates a KiCad-compatible netlist and a BOM, so the
open-hardware design is reproducible without hand-drawing anything.

    python cape.py            # writes cape.net and cape_bom.csv

The physical PCB layout/routing is a separate step done in KiCad (or handed to
a fab's design service) using the generated netlist. Pin numbers on the BBB
header are PROVISIONAL until the breadboard test locks them.

Circuit summary (see the SVG for the drawn version):
  * CLK/PWR: BBB 3.3V GPIO -> 74AHCT125 buffer (VCC=5V) -> series R -> meter RED
  * DATA:    meter GREEN (open collector) -> series R -> node -> BBB GPIO in,
             with a 10k pull-up to 3.3V
  * Field protection: series resistors + TVS clamps on the two exposed meter
    lines; 0.1uF decoupling on the buffer VCC
"""

from skidl import Part, Pin, Net, SKIDL, TEMPLATE, generate_netlist, ERC

PASSIVE = Pin.types.PASSIVE
PWRIN = Pin.types.PWRIN
PWROUT = Pin.types.PWROUT
INPUT = Pin.types.INPUT
OUTPUT = Pin.types.OUTPUT
OPENCOLL = Pin.types.OPENCOLL

PARTS = []


def part(name, ref_prefix, value, footprint, pins):
    """Create a self-contained SKiDL part (no external KiCad symbol libs)."""
    p = Part(name=name, ref_prefix=ref_prefix, tool=SKIDL, dest=TEMPLATE)
    p.value = value
    p.footprint = footprint
    for num, pname, func in pins:
        p += Pin(num=num, name=pname, func=func)
    inst = p()
    PARTS.append(inst)
    return inst


# --- Nets ------------------------------------------------------------------
v5 = Net("+5V")          # BBB SYS_5V (P9_7/P9_8)
v3v3 = Net("+3V3")       # BBB VDD_3V3 (P9_3/P9_4)
gnd = Net("GND")
clk_3v3 = Net("CLK_3V3")  # 3.3V logic from BBB GPIO into the buffer
clk_5v = Net("CLK_5V")    # 5V buffer output toward the meter
data = Net("DATA")        # data node: pull-up, series R, and BBB GPIO input
red = Net("METER_RED")    # clock/power to meter
green = Net("METER_GRN")  # data from meter (open collector)

# --- Parts -----------------------------------------------------------------
# BeagleBone Black P9 header (only the pins this cape uses). Power & ground
# come from P9; the meter signals live on the P8 header below.
p9 = part(
    "BBB_P9_HEADER", "J", "BBB_P9",
    "Connector_PinHeader_2.54mm:PinHeader_2x23_P2.54mm_Vertical",
    [
        ("1", "DGND", PWRIN),
        ("2", "DGND", PWRIN),
        ("3", "VDD_3V3", PWROUT),
        ("7", "SYS_5V", PWROUT),
    ],
)

# BeagleBone Black P8 header. Signal pins chosen for lowest conflict across the
# broad BBB ecosystem: P8_11/P8_15 sit between the eMMC (P8_3-6, P8_20-25) and
# HDMI (P8_27-46) pin zones, so they are free on stock images without disabling
# either. They are also the PRU0 R30_15 (out) / R31_15 (in) pins, and double as
# plain gpio1_13 / gpio1_15 for the non-PRU reader. See pinmux.md.
p8 = part(
    "BBB_P8_HEADER", "J", "BBB_P8",
    "Connector_PinHeader_2.54mm:PinHeader_2x23_P2.54mm_Vertical",
    [
        ("11", "P8_11_CLK", OUTPUT),  # PRU0 R30_15 / gpio1_13 -> BBB drives CLK out
        ("15", "P8_15_DATA", INPUT),  # PRU0 R31_15 / gpio1_15 <- meter drives DATA in
    ],
)

# 74AHCT125 quad buffer (level 3.3V -> 5V). Uses gate 1; unused inputs tied.
u1 = part(
    "74AHCT125", "U", "74AHCT125",
    "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm",
    [
        ("1", "1OE", INPUT), ("2", "1A", INPUT), ("3", "1Y", OUTPUT),
        ("4", "2OE", INPUT), ("5", "2A", INPUT), ("6", "2Y", OUTPUT),
        ("7", "GND", PWRIN),
        ("8", "3Y", OUTPUT), ("9", "3A", INPUT), ("10", "3OE", INPUT),
        ("11", "4Y", OUTPUT), ("12", "4A", INPUT), ("13", "4OE", INPUT),
        ("14", "VCC", PWRIN),
    ],
)

r_pu = part("R", "R", "10k", "Resistor_SMD:R_0805_2012Metric",
            [("1", "1", PASSIVE), ("2", "2", PASSIVE)])
rs_clk = part("R", "R", "220", "Resistor_SMD:R_0805_2012Metric",
              [("1", "1", PASSIVE), ("2", "2", PASSIVE)])
rs_data = part("R", "R", "220", "Resistor_SMD:R_0805_2012Metric",
               [("1", "1", PASSIVE), ("2", "2", PASSIVE)])
c1 = part("C", "C", "0.1uF", "Capacitor_SMD:C_0805_2012Metric",
          [("1", "1", PASSIVE), ("2", "2", PASSIVE)])
tvs_clk = part("D_TVS", "D", "TVS_uni_5V0", "Diode_SMD:D_SOD-323",
               [("1", "A", PASSIVE), ("2", "K", PASSIVE)])
tvs_data = part("D_TVS", "D", "TVS_uni_3V3", "Diode_SMD:D_SOD-323",
                [("1", "A", PASSIVE), ("2", "K", PASSIVE)])

# 3-pin meter connector: RED (clk/pwr), GREEN (data), BLACK (gnd).
j_meter = part(
    "METER_CONN", "J", "SENSUS_3W",
    "TerminalBlock:TerminalBlock_bornier-3_P5.08mm",
    [("1", "RED_CLK", PASSIVE), ("2", "GRN_DATA", OPENCOLL), ("3", "BLK_GND", PASSIVE)],
)

# --- Power ----------------------------------------------------------------
p9["1"] += gnd
p9["2"] += gnd
p9["3"] += v3v3
p9["7"] += v5
u1["14"] += v5
u1["7"] += gnd
c1[1] += v5           # decoupling across the buffer supply
c1[2] += gnd

# --- Clock / power path ----------------------------------------------------
p8["11"] += clk_3v3   # P8_11 GPIO out
u1["2"] += clk_3v3    # 1A input
u1["1"] += gnd        # 1OE active-low -> enabled
u1["3"] += clk_5v     # 1Y output (5V)
rs_clk[1] += clk_5v
rs_clk[2] += red
j_meter["1"] += red
tvs_clk["2"] += red   # cathode on the line, anode to GND (unidirectional TVS)
tvs_clk["1"] += gnd

# --- Data path -------------------------------------------------------------
j_meter["2"] += green
tvs_data["2"] += green  # cathode on the line, anode to GND (unidirectional TVS)
tvs_data["1"] += gnd
rs_data[1] += green
rs_data[2] += data
r_pu[1] += v3v3         # pull-up to 3.3V keeps GPIO high safe
r_pu[2] += data
p8["15"] += data        # P8_15 GPIO input

# --- Ground & unused gates -------------------------------------------------
j_meter["3"] += gnd
# Tie the three unused buffers off: inputs low, /OE high (disabled). Their Y
# outputs are intentionally left unconnected (do not tie a buffer output).
for oe, a in (("4", "5"), ("10", "9"), ("13", "12")):
    u1[oe] += v5
    u1[a] += gnd

if __name__ == "__main__":
    ERC()
    generate_netlist(file_="cape.net")
    # Simple BOM grouped by identical part/value/footprint.
    from collections import defaultdict
    groups = defaultdict(list)
    for p in PARTS:
        groups[(p.name, str(p.value), str(p.footprint))].append(p.ref)
    with open("cape_bom.csv", "w") as f:
        f.write("qty,refs,part,value,footprint\n")
        for (name, value, fp), refs in sorted(groups.items()):
            f.write(f"{len(refs)},{' '.join(sorted(refs))},{name},{value},{fp}\n")
    print("wrote cape.net and cape_bom.csv")

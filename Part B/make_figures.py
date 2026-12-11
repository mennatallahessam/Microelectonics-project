"""Build report plots and schematic drawings from the circuit and simulation data."""
import csv
from pathlib import Path
import shutil
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, Rectangle
import numpy as np

from build_and_verify import INPUTS, OUTPUTS, ROOT, SIGNALS, REFERENCE_MHZ, bits, expected

FIGURES = ROOT / "figures"
RESULTS = ROOT / "results"
INK = "#182940"
TEAL = "#06776f"
BLUE = "#145a9e"
AMBER = "#a65011"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK,
    "axes.labelcolor": INK, "axes.edgecolor": "#96a8ba",
    "xtick.color": INK, "ytick.color": INK,
    "figure.facecolor": "white", "axes.spines.top": False, "axes.spines.right": False,
})


def csv_rows(name):
    with (RESULTS / name).open() as stream:
        return list(csv.DictReader(stream))


def save(fig, name):
    fig.savefig(FIGURES / f"{name}.png", dpi=240, bbox_inches="tight", pad_inches=.12)
    plt.close(fig)


def gate_scheme():
    dot = r"""
digraph Comparator {
graph [bgcolor="white", rankdir=LR, splines=polyline, nodesep=.27, ranksep=.58,
       margin=.08, fontname="DejaVu Sans", fontcolor="#182940"];
node [color="#42758b", fontname="DejaVu Sans", fontcolor="#182940", fontsize=11,
      shape=box, style="rounded,filled", fillcolor="#eef6f8", penwidth=1.15];
edge [color="#28556b", arrowsize=.55, fontname="DejaVu Sans",
      fontcolor="#182940", fontsize=9];
subgraph cluster_top {
label="Top level"; color="#9db6c4"; labelloc=t;
a1 [shape=plaintext, label="A1, B1"]; a0 [shape=plaintext, label="A0, B0"];
hi [shape=plain, label=<
<TABLE BORDER="1" CELLBORDER="0" CELLPADDING="7" COLOR="#42758b" BGCOLOR="#eef6f8">
<TR><TD ROWSPAN="3">High-bit slice</TD><TD PORT="g">NG1</TD></TR>
<TR><TD PORT="e">NE1</TD></TR><TR><TD PORT="l">NL1</TD></TR>
</TABLE>>];
lo [shape=plain, label=<
<TABLE BORDER="1" CELLBORDER="0" CELLPADDING="7" COLOR="#42758b" BGCOLOR="#eef6f8">
<TR><TD ROWSPAN="3">Low-bit slice</TD><TD PORT="g">NG0</TD></TR>
<TR><TD PORT="e">NE0</TD></TR><TR><TD PORT="l">NL0</TD></TR>
</TABLE>>];
gt [label="OAI21\n(NE1, NG0, NG1)"]; eq [label="NOR2\n(NE1, NE0)"];
lt [label="OAI21\n(NE1, NL0, NL1)"];
gto [shape=plaintext, label="GT"]; eqo [shape=plaintext, label="EQ"];
lto [shape=plaintext, label="LT"];
{rank=same; hi; lo;} {rank=same; gt; eq; lt;} {rank=same; gto; eqo; lto;}
a1 -> hi; a0 -> lo; hi:g:e -> gt; lo:g:e -> gt;
hi:e:e -> gt; hi:e:e -> eq; lo:e:e -> eq;
hi:e:e -> lt; hi:l:e -> lt; lo:l:e -> lt;
gt -> gto; eq -> eqo; lt -> lto;
}
subgraph cluster_bits {
label="Bit slice i (used twice)"; color="#9db6c4"; labelloc=t;
a [shape=plaintext, label="Ai"]; b [shape=plaintext, label="Bi"];
an [label="INV\nAN"]; bn [label="INV\nBN"];
g [label="NAND2\nNGi"]; l [label="NAND2\nNLi"]; e [label="NAND2\nNEi"];
gout [shape=plaintext, label="NGi"]; lout [shape=plaintext, label="NLi"];
eout [shape=plaintext, label="NEi"];
{rank=same; a; b;} {rank=same; an; bn;} {rank=same; g; l;} {rank=same; gout;lout;eout;}
a -> an; b -> bn; a -> g; bn -> g; an -> l; b -> l;
g -> e; l -> e; g -> gout; l -> lout; e -> eout;
}
}
"""
    dot_path = FIGURES / "gate_schematic.dot"
    dot_path.write_text(dot)
    if shutil.which("dot"):
        for extension in ("png", "svg"):
            subprocess.run(["dot", f"-T{extension}", "-Gdpi=210", str(dot_path),
                            "-o", str(FIGURES / f"gate_schematic.{extension}")], check=True)


LT_BG = "#f3f3f3"
LT_GRID = "#d6d6d6"
LT_BORDER = "#b5b5b5"
LT_WIRE = "#000099"
LT_DEV = "#000080"
LT_TEXT = "#000000"


def schematic_axis(ax, title):
    ax.set(xlim=(0, 10.2), ylim=(0, 10.6))
    ax.set_aspect("equal", adjustable="box")
    ax.set_facecolor(LT_BG)
    # Draw small square grid ("cubes") like an LTspice schematic sheet
    step = 0.4
    xs = np.arange(0, 10.21, step)
    ys = np.arange(0, 10.61, step)
    for gx in xs:
        ax.plot((gx, gx), (0, 10.6), color=LT_GRID, lw=0.45, zorder=0)
    for gy in ys:
        ax.plot((0, 10.2), (gy, gy), color=LT_GRID, lw=0.45, zorder=0)
    ax.add_patch(Rectangle((0, 0), 10.2, 10.6, fill=False, edgecolor=LT_BORDER, lw=1.0, zorder=5))
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.text(0.35, 10.15, title, fontsize=11.5, fontweight="bold", va="center", color=LT_TEXT,
            bbox={"facecolor": LT_BG, "edgecolor": "none", "pad": 1.5}, zorder=6)


def wire(ax, x1, y1, x2, y2, color=LT_WIRE, lw=1.35):
    ax.plot((x1, x2), (y1, y2), color=color, lw=lw, solid_capstyle="round", zorder=2)


def gnd_symbol(ax, x, y):
    wire(ax, x, y, x, y - 0.30, LT_WIRE, lw=1.35)
    tri = Polygon([(x - 0.28, y - 0.30), (x + 0.28, y - 0.30), (x, y - 0.62)],
                  closed=True, edgecolor=LT_WIRE, facecolor="none", lw=1.25, zorder=3)
    ax.add_patch(tri)


def rail(ax, y, xs, label, side="left"):
    wire(ax, min(xs) - .36, y, max(xs) + .36, y, LT_WIRE)
    for x in xs:
        ax.plot(x, y, marker="s", markersize=3.2, color=LT_WIRE, zorder=4)
    if label == "VSS":
        gnd_symbol(ax, xs[0], y)
    xpos = min(xs) - .48 if side == "left" else max(xs) + .48
    ax.text(xpos, y, label, va="center", ha="right" if side == "left" else "left",
            fontsize=9.4, fontweight="bold", color=LT_TEXT,
            bbox={"facecolor": LT_BG, "edgecolor": "none", "pad": 0.8}, zorder=6)


def mos(ax, x, top, bottom, name, gate, device, size, *, label_right=True):
    mid = (top + bottom) / 2
    wire(ax, x, top, x, mid + .40, LT_WIRE)
    wire(ax, x, mid - .40, x, bottom, LT_WIRE)
    wire(ax, x, mid + .40, x - .32, mid + .40, LT_DEV, lw=1.4)
    wire(ax, x, mid - .40, x - .32, mid - .40, LT_DEV, lw=1.4)
    wire(ax, x - .32, mid + .40, x - .32, mid - .40, LT_DEV, lw=1.4)
    wire(ax, x - .49, mid + .37, x - .49, mid - .37, LT_DEV, lw=1.5)
    if device == "P":
        ax.add_patch(Circle((x - .61, mid), .105, edgecolor=LT_DEV, facecolor=LT_BG, lw=1.2, zorder=4))
        wire(ax, x - .72, mid, x - .98, mid, LT_WIRE)
    else:
        wire(ax, x - .49, mid, x - .98, mid, LT_WIRE)
    ax.text(x - 1.08, mid, gate, ha="right", va="center", fontsize=9.4, color=LT_TEXT,
            fontweight="bold", bbox={"facecolor": LT_BG, "edgecolor": "none", "pad": 0.6}, zorder=6)
    xpos = x + .16 if label_right else x - 1.42
    ax.text(xpos, mid, f"{name}\n{size:g} / 0.18", ha="left" if label_right else "right",
            va="center", fontsize=8.2, color=LT_TEXT, linespacing=1.25,
            bbox={"facecolor": LT_BG, "edgecolor": "none", "pad": 0.8}, zorder=6)


def transistor_scheme():
    fig, axes = plt.subplots(2, 2, figsize=(10.4, 9.2), gridspec_kw={"hspace": .06, "wspace": .06})
    fig.patch.set_facecolor("white")
    ax = axes[0, 0]
    schematic_axis(ax, "INV")
    x = 4.6
    rail(ax, 9.2, [x], "VDD")
    rail(ax, 5.1, [x], "Y", "right")
    rail(ax, 1.0, [x], "VSS")
    mos(ax, x, 9.2, 5.1, "MP1", "A", "P", 1.8)
    mos(ax, x, 5.1, 1.0, "MN1", "A", "N", .9)

    ax = axes[0, 1]
    schematic_axis(ax, "NAND2")
    left, right = 3.0, 6.8
    rail(ax, 9.2, [left, right], "VDD")
    rail(ax, 5.1, [left, right], "Y", "right")
    rail(ax, 1.0, [left], "VSS")
    mos(ax, left, 9.2, 5.1, "MP1", "A", "P", 1.8)
    mos(ax, right, 9.2, 5.1, "MP2", "B", "P", 1.8)
    mos(ax, left, 5.1, 3.05, "MN1", "A", "N", 1.8)
    mos(ax, left, 3.05, 1.0, "MN2", "B", "N", 1.8)
    ax.text(left + .22, 3.05, "NX", fontsize=8.2, va="center", color=LT_TEXT, fontweight="bold",
            bbox={"facecolor": LT_BG, "edgecolor": "none", "pad": 0.6}, zorder=6)

    ax = axes[1, 0]
    schematic_axis(ax, "NOR2")
    rail(ax, 9.2, [left], "VDD")
    rail(ax, 5.1, [left, right], "Y", "right")
    rail(ax, 1.0, [left, right], "VSS")
    mos(ax, left, 9.2, 7.15, "MP2", "B", "P", 3.6)
    mos(ax, left, 7.15, 5.1, "MP1", "A", "P", 3.6)
    ax.text(left + .22, 7.15, "PX", fontsize=8.2, va="center", color=LT_TEXT, fontweight="bold",
            bbox={"facecolor": LT_BG, "edgecolor": "none", "pad": 0.6}, zorder=6)
    mos(ax, left, 5.1, 1.0, "MN1", "A", "N", .9)
    mos(ax, right, 5.1, 1.0, "MN2", "B", "N", .9)

    ax = axes[1, 1]
    schematic_axis(ax, "OAI21")
    rail(ax, 9.2, [left, right], "VDD")
    rail(ax, 5.1, [left, right], "Y", "right")
    rail(ax, 3.05, [left, right], "NX", "right")
    rail(ax, 1.0, [left], "VSS")
    mos(ax, left, 9.2, 7.15, "MP2", "B", "P", 3.6)
    mos(ax, left, 7.15, 5.1, "MP1", "A", "P", 3.6)
    ax.text(left + .22, 7.15, "PX", fontsize=8.2, va="center", color=LT_TEXT, fontweight="bold",
            bbox={"facecolor": LT_BG, "edgecolor": "none", "pad": 0.6}, zorder=6)
    mos(ax, right, 9.2, 5.1, "MP3", "C", "P", 1.8)
    mos(ax, left, 5.1, 3.05, "MN1", "A", "N", 1.8)
    mos(ax, right, 5.1, 3.05, "MN2", "B", "N", 1.8)
    mos(ax, left, 3.05, 1.0, "MN3", "C", "N", 1.8)
    save(fig, "transistor_schematic")


def reference_plot(summary):
    wave = np.load(RESULTS / "reference_waveforms.npz")
    frame = 1000 / REFERENCE_MHZ
    slot = frame / 16
    fig, axes = plt.subplots(7, 1, sharex=True, figsize=(10.5, 6.3),
                             gridspec_kw={"hspace": .14})
    selected = (wave["time"] >= frame) & (wave["time"] <= 2 * frame)
    time = wave["time"][selected] - frame
    for index, (signal, ax) in enumerate(zip(SIGNALS, axes)):
        color = BLUE if signal in INPUTS else TEAL
        for position in range(16):
            if position % 2 == 0:
                ax.axvspan(position * slot, (position + 1) * slot, color="#edf3f7", lw=0)
        ax.plot(time, wave[signal][selected], color=color, lw=1.15)
        ax.set(ylim=(-.10, 1.94), yticks=(0, 1.8), ylabel=signal)
        ax.tick_params(axis="y", labelsize=8, length=2)
        ax.yaxis.set_label_coords(-.059, .5)
        if index == 0:
            for position, state in enumerate(summary["gray"]):
                ax.text((position + .5) * slot, 1.12, f"{state:04b}", fontsize=7.5,
                        ha="center", transform=ax.get_xaxis_transform(), clip_on=False)
        if signal in OUTPUTS:
            marks = (np.arange(16) + .8) * slot
            ax.scatter(marks, np.interp(marks, time, wave[signal][selected]),
                       color=AMBER, s=9, zorder=4)
    axes[-1].set(xlim=(0, frame), xlabel="Time within measured sequence (ns)",
                 xticks=np.arange(0, frame + .1, 25))
    save(fig, "reference_waveforms")


def detail_timing_plot(delays):
    wave = np.load(RESULTS / "timing_waveforms.npz")
    worst = max(delays, key=lambda row: float(row["delay_ps"]))
    pin, output = worst["input"], worst["output"]
    a, b = float(worst["input_50_ns"]), float(worst["output_50_ns"])
    time = wave["time"] - a
    selected = (time > -.18) & (time < max(1.2, (b - a) * 2.8))
    fig, ax = plt.subplots(figsize=(8.2, 3.25))
    ax.plot(time[selected], wave[pin][selected], color=BLUE, label=f"Input {pin}", lw=1.65)
    ax.plot(time[selected], wave[output][selected], color=TEAL, label=f"Output {output}", lw=1.85)
    ax.axhline(.9, color="#718397", ls="--", lw=.9)
    ax.scatter([0, b - a], [.9, .9], color=AMBER, zorder=4, s=23)
    ax.annotate("", xy=(0, .72), xytext=(b - a, .72),
                arrowprops={"arrowstyle": "<->", "color": AMBER})
    ax.text((b-a)/2, .59, f"{(b-a)*1000:.2f} ps", color=AMBER, ha="center")
    ax.set(xlabel="Time relative to the input 0.9 V crossing (ns)", ylabel="Voltage (V)",
           ylim=(-.08, 1.92), yticks=(0, .9, 1.8))
    ax.legend(loc="center right", frameon=False)
    save(fig, "worst_delay")


def power_plot(power):
    f = np.array([float(row["frame_MHz"]) for row in power])
    p = np.array([float(row["Pavg_uW"]) for row in power])
    slope, intercept = np.polyfit(f, p, 1)
    fig, ax = plt.subplots(figsize=(8.2, 3.5))
    ax.plot(f, slope*f + intercept, color="#7991a5", ls="--", lw=1.1, label="Linear fit")
    ax.scatter(f, p, s=37, color=TEAL, zorder=4, label="Measured")
    ref = list(f).index(REFERENCE_MHZ)
    ax.scatter([f[ref]], [p[ref]], s=111, facecolors="none", edgecolors=AMBER,
               label="PDP reference", zorder=3)
    ax.grid(axis="y", color="#e5edf3")
    ax.set(xlabel="Input sequence repetition frequency (MHz)", ylabel="Average supply power (µW)",
           xticks=f, xlim=(.5, 8.5), ylim=(0, max(p)*1.12))
    ax.legend(loc="upper left", frameon=False)
    save(fig, "power_vs_frequency")


if __name__ == "__main__":
    import json
    FIGURES.mkdir(exist_ok=True)
    gate_scheme()
    transistor_scheme()
    summary = json.loads((RESULTS / "summary.json").read_text())
    reference_plot(summary)
    detail_timing_plot(csv_rows("timing_all_edges.csv"))
    power_plot(csv_rows("power.csv"))

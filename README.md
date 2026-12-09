# Part B · 2-bit CMOS magnitude comparator

This package implements the assigned comparator using 48 static CMOS MOSFETs and the original 0.18 µm Level-1 device models. It verifies the three active-high outputs GT, EQ, and LT for unsigned operands A = A1 A0 and B = B1 B0.

## Start here

- **Part_B_Comparator_Report.pdf** contains the Boolean derivation, both schematic levels, complete truth table, delay measurements, five-frequency power characterization, and reference PDP.
- **decks/** contains the two shared include files and six standalone LTspice simulation entry points. Keep these files together after unzipping.
- **results/** contains settled voltages at all 80 samples, the 65 timing vectors, all 80 output-edge delays, five supply-power measurements, simulator logs, saved waveform arrays, and the full 48-instance device ledger.
- **figures/** contains the diagrams and simulation plots used in the report.
- **Demo_Outline.md** contains a two-presenter outline for recording the Part B demonstration.

## Run in LTspice

1. Open `decks/power_04MHz.cir` and press Run.
2. Add seven traces via the waveform viewer’s Add Trace command. Use `V(A1)`, `V(A0)`, `V(B1)`, `V(B0)`, `V(GT)`, `V(EQ)`, and `V(LT)`. Separate plot panes make the input/output relationships easier to see.
3. Zoom to 250–500 ns for the measured 4 MHz sequence. Open the SPICE Error Log to read `iavg` and the samples named `s00_GT` through `s15_LT`. Convert the signed average current to power with `Pavg = -1.8 * iavg`, in watts for current in amperes.
4. Repeat for the 1, 2, 6, and 8 MHz power decks. The deck comments and measurement commands identify each interval.
5. Run `decks/timing_all_edges.cir`. The results named `dNN_GT`, `dNN_EQ`, and `dNN_LT` give input-to-output delay in seconds for event NN when that output changes. To inspect the worst measured transition, plot `V(B1)` and `V(LT)` around 484.4–484.7 ns.

The named frequencies are repetitions of the full 16-vector sequence. The input-vector rate is 16 times the named frequency. The timing run uses a different sequence to cover every directed single-input change and uses the same 15.625 ns dwell as the 4 MHz power run.

## Reproduce the supplied results

The included reference results were obtained with ngspice 44.2 at 27 °C. The decks use standard SPICE device definitions, PWL sources and .meas statements for LTspice. Run them there to obtain your own LTspice results.

From the extracted package directory, with Python 3.10+, NumPy, Matplotlib, Pillow, ReportLab, Graphviz, and a discoverable ngspice shared library:

```sh
python build_and_verify.py
python make_figures.py
python make_report.py
```

The report script uses DejaVu fonts from the standard Linux font directory. For LTspice-only use, none of these Python or Linux dependencies are required. The shared 0.18 µm model file is unchanged from the one supplied with the project.

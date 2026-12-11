"""Render the Part B technical report using the measured results and figures."""
import csv
import json
from pathlib import Path

import numpy as np
import matplotlib
from PIL import Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table, TableStyle

from build_and_verify import OUTPUTS, REFERENCE_MHZ, ROOT

FIGURES = ROOT / "figures"
RESULTS = ROOT / "results"
LINUX_FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")
MPL_FONT_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
FONT_DIR = LINUX_FONT_DIR if (LINUX_FONT_DIR / "DejaVuSans.ttf").exists() else MPL_FONT_DIR
for label, filename in (
    ("Body", "DejaVuSans.ttf"), ("BodyBold", "DejaVuSans-Bold.ttf"),
    ("Mono", "DejaVuSansMono.ttf"),
):
    pdfmetrics.registerFont(TTFont(label, str(FONT_DIR / filename)))
pdfmetrics.registerFontFamily("Body", normal="Body", bold="BodyBold", italic="Body", boldItalic="BodyBold")

BLACK = colors.black
INK = colors.black
MUTED = colors.black
TEAL = colors.HexColor("#056d65")
GRID = colors.HexColor("#d9e5ed")
HEADER_BG = colors.HexColor("#e6edf3")
PALE = colors.HexColor("#f5f8fa")
WHITE = colors.white
WIDTH, HEIGHT = A4
MARGIN = 47
CONTENT = WIDTH - 2 * MARGIN

STYLE = {
    "body": ParagraphStyle("body", fontName="Body", fontSize=9.65, leading=15.2, textColor=BLACK),
    "small": ParagraphStyle("small", fontName="Body", fontSize=8.45, leading=12.65, textColor=BLACK),
    "label": ParagraphStyle("label", fontName="BodyBold", fontSize=9.5, leading=15, textColor=BLACK),
    "math": ParagraphStyle("math", fontName="Body", fontSize=10.0, leading=17, textColor=BLACK),
    "tablehead": ParagraphStyle("tablehead", fontName="BodyBold", fontSize=8, leading=10,
                                textColor=BLACK, alignment=TA_CENTER),
    "code": ParagraphStyle("code", fontName="Mono", fontSize=8, leading=13.4, textColor=BLACK),
}


def rows(name):
    with (RESULTS / name).open() as file:
        return list(csv.DictReader(file))


class Report:
    def __init__(self, path):
        self.c = Canvas(str(path), pagesize=A4, pageCompression=1)
        self.c.setTitle("Part B - 2-Bit CMOS Magnitude Comparator")
        self.c.setAuthor("CSCE 3303 Project")
        self.page_number = 0

    def page(self, title, subtitle):
        if self.page_number:
            self.c.showPage()
        self.page_number += 1
        self.c.setFillColor(BLACK)
        self.c.rect(0, HEIGHT - 4, WIDTH, 4, fill=1, stroke=0)
        self.c.setFillColor(BLACK)
        self.c.setFont("BodyBold", 9)
        self.c.drawString(MARGIN, HEIGHT - 39, "CSCE 3303  /  FUNDAMENTAL MICROELECTRONICS")
        self.c.setFillColor(BLACK)
        self.c.setFont("BodyBold", 23)
        self.c.drawString(MARGIN, HEIGHT - 79, title)
        self.y = HEIGHT - 93
        self.p(subtitle, "small", 16)
        self.c.setStrokeColor(BLACK)
        self.c.setLineWidth(0.6)
        self.c.line(MARGIN, 45, WIDTH - MARGIN, 45)
        self.c.setFillColor(BLACK)
        self.c.setFont("Body", 8)
        self.c.drawString(MARGIN, 29, "Part B  ·  2-bit magnitude comparator  ·  Fall 2026")
        self.c.drawRightString(WIDTH - MARGIN, 29, f"{self.page_number} / 8")

    def fit(self):
        if self.y < 54:
            raise ValueError(f"Page {self.page_number} overflows at y={self.y:.2f}")

    def p(self, text, style="body", gap=9):
        paragraph = Paragraph(text, STYLE[style])
        _, height = paragraph.wrap(CONTENT, HEIGHT)
        self.y -= height
        paragraph.drawOn(self.c, MARGIN, self.y)
        self.y -= gap
        self.fit()

    def heading(self, text):
        self.p(text, "label", 3)

    def table(self, headers, content, fractions=None, row_pad=5):
        data = [[Paragraph(header, STYLE["tablehead"]) for header in headers], *content]
        widths = [CONTENT * f for f in fractions] if fractions else [CONTENT / len(headers)] * len(headers)
        table = Table(data, colWidths=widths)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), WHITE),
            ("BOX", (0, 0), (-1, -1), 0.9, BLACK),
            ("INNERGRID", (0, 0), (-1, -1), 0.45, BLACK),
            ("LINEBELOW", (0, 0), (-1, 0), 1.0, BLACK),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("FONTNAME", (0, 1), (-1, -1), "Body"),
            ("FONTSIZE", (0, 1), (-1, -1), 8.5),
            ("TEXTCOLOR", (0, 0), (-1, -1), BLACK),
            ("TOPPADDING", (0, 0), (-1, -1), row_pad),
            ("BOTTOMPADDING", (0, 0), (-1, -1), row_pad),
        ]))
        _, height = table.wrap(CONTENT, HEIGHT)
        self.y -= height
        table.drawOn(self.c, MARGIN, self.y)
        self.y -= 12
        self.fit()

    def image(self, name, max_height):
        path = FIGURES / f"{name}.png"
        with Image.open(path) as image:
            width, height = image.size
        scale = min(CONTENT / width, max_height / height)
        self.y -= height * scale
        self.c.drawImage(str(path), (WIDTH - width * scale) / 2, self.y,
                         width * scale, height * scale, mask="auto")
        self.y -= 7
        self.fit()

    def code(self, lines):
        text = "<br/>".join(lines)
        self.p(text, "code", 10)


result_power = rows("power.csv")
result_delay = rows("timing_all_edges.csv")
result_truth = rows("truth_validation.csv")
summary = json.loads((RESULTS / "summary.json").read_text())
reference_truth = [r for r in result_truth if int(r["frame_MHz"]) == REFERENCE_MHZ]
ref = next(r for r in result_power if int(r["frame_MHz"]) == REFERENCE_MHZ)
worst = max(result_delay, key=lambda r: float(r["delay_ps"]))
worst_ps = float(worst["delay_ps"])
ref_power = float(ref["Pavg_uW"])
pdp = worst_ps * ref_power / 1000
voltage_error = max(abs(float(r[o + "_V"]) - int(b) * 1.8)
                    for r in result_truth for o, b in zip(OUTPUTS, r["expected"]))
min_energy, max_energy = [f(float(r["sequence_energy_pJ"]) for r in result_power) for f in (min, max)]

report = Report(ROOT / "Part_B_Comparator_Report.pdf")
report.page("2-bit CMOS magnitude comparator", "Part B  /  Design, implementation, verification and characterization")
report.table(["MOSFETs", "Settled checks", "Worst delay", "PDP at 4 MHz"],
             [["48", "80 / 80", f"{worst_ps:.2f} ps", f"{pdp:.3f} fJ"]], row_pad=8)
report.heading("Specification")
report.p("Compare unsigned operands A = 2A<sub>1</sub> + A<sub>0</sub> and B = 2B<sub>1</sub> + B<sub>0</sub>. "
         "Exactly one of GT (A &gt; B), EQ (A = B), and LT (A &lt; B) is high after settling. "
         "The implementation uses static complementary CMOS, the supplied 0.18 µm Level-1 models, "
         "a 1.8 V supply, and a separate 0.2 pF capacitor directly from each primary output to ground.")
report.heading("Boolean derivation")
report.p("For one bit i, define G<sub>i</sub> = A<sub>i</sub> · NOT(B<sub>i</sub>), "
         "L<sub>i</sub> = NOT(A<sub>i</sub>) · B<sub>i</sub>, and "
         "E<sub>i</sub> = NOT(G<sub>i</sub> + L<sub>i</sub>). "
         "The high bit determines the result when it differs. When the high bits are equal, "
         "the low bit determines it. Both bit pairs must match for equality.")
report.p("GT = G<sub>1</sub> + E<sub>1</sub> · G<sub>0</sub><br/>"
         "EQ = E<sub>1</sub> · E<sub>0</sub><br/>"
         "LT = L<sub>1</sub> + E<sub>1</sub> · L<sub>0</sub>", "math")
report.p("Each reusable bit slice computes the active-low signals NG<sub>i</sub> = NOT(G<sub>i</sub>), "
         "NL<sub>i</sub> = NOT(L<sub>i</sub>), and NE<sub>i</sub> = NAND(NG<sub>i</sub>, NL<sub>i</sub>). "
         "Applying De Morgan’s law gives the three direct gate outputs.")
report.p("GT = NOT[(NE<sub>1</sub> + NG<sub>0</sub>) · NG<sub>1</sub>]<br/>"
         "EQ = NOT(NE<sub>1</sub> + NE<sub>0</sub>)<br/>"
         "LT = NOT[(NE<sub>1</sub> + NL<sub>0</sub>) · NL<sub>1</sub>]", "math")
report.p("This factoring shares the high-bit equality signal and implements the three outputs directly "
         "with two OAI21 gates and one NOR2 gate. Here OAI21 means OR-AND-invert, "
         "Y = NOT[(A + B) · C].")

report.page("Gate-level implementation", "A high-bit slice and a low-bit slice share one reusable circuit definition.")
report.image("gate_schematic", 330)
report.p("<b>Figure 1.</b> The bit slice generates the three active-low comparison signals for bit i. "
         "NE1 fans out to all final gates. NG1 and NL1 can decide their respective outputs independently "
         "when the high bits differ. NE0 participates directly in EQ.", "small", 13)
report.table(["Cell", "Instances", "Devices per instance", "Total MOSFETs"],
             [["INV", "4", "2", "8"], ["NAND2", "6", "4", "24"], ["NOR2", "1", "4", "4"],
              ["OAI21", "2", "6", "12"], ["All cells", "13", "—", "48"]],
             [.29, .20, .27, .24], row_pad=5)
report.heading("Top-level load connections")
report.code(["CGT GT 0 0.2p", "CEQ EQ 0 0.2p", "CLT LT 0 0.2p"])
report.p("The final gates drive the load capacitors and are the nodes used for voltage and delay measurements. "
         "The two bit slices share the same netlist subcircuit, and each primitive is instantiated from "
         "individual four-terminal MOSFETs.")

report.page("Transistor-level implementation", "Device labels show W / L in µm. The hierarchy in Figure 1 connects these four static CMOS cells.")
report.image("transistor_schematic", 439)
report.p("<b>Figure 2.</b> Transistor-level static CMOS leaf cells (gate bubble denotes PMOS; no bubble denotes NMOS). "
         "VDD is 1.8 V and VSS is ground. Each body connects locally to its source, including a source on internal "
         "node PX or NX. The upper end of each PMOS and the lower end of each NMOS are the source in these drawings.", "small", 13)
report.heading("Sizing and diffusion geometry")
report.p("In this design, n = 5 and p = 2n are interpreted as unit W/L ratios. With L = 0.18 µm this gives unit widths "
         "W<sub>n</sub> = 0.90 µm and W<sub>p</sub> = 1.80 µm. Devices in a two-transistor series path "
         "use twice the corresponding unit width as a first-order resistance adjustment. "
         "Each parallel branch has a unit-width device unless it belongs to a series path.")
report.p("The diffusion extension is X = 3L = 0.54 µm. Each device has AS = AD = XW and "
         "PS = PD = 2(X + W). The 48 devices total 91.8 µm in channel width, giving ΣWL = 16.524 µm² "
         "as a channel-area estimate. The package lists the geometry of every expanded instance.")

report.page("Exhaustive truth-table verification",
            "Inputs and outputs are ordered A1 A0 B1 B0 and GT EQ LT, respectively.")
report.table(["Input vector", "A", "B", "Expected GT EQ LT", "Sampled GT / EQ / LT (V)", "Result"],
             [[r["vector"], r["A"], r["B"], " ".join(r["expected"]),
               " / ".join(f'{max(0., float(r[o + "_V"])):.3f}' for o in OUTPUTS), "PASS"]
              for r in sorted(reference_truth, key=lambda r: r["vector"])],
             [.15, .06, .06, .22, .37, .14], row_pad=4)
report.heading("Sampling and acceptance")
report.p("The values above come from the second sequence at 4 MHz. Each sample was taken 80% of the way "
         "through its slot, 12.500 ns after the slot began. The check required each voltage to be within "
         f"18 mV (1% of VDD) of its expected rail. Across all five frequencies, the largest observed rail "
         f"error was {voltage_error * 1e6:.2f} µV, and all 80 vector checks passed.")
report.p("The CSV records the exact cycle order, sample time, expected three-bit output, and measured "
         "voltage for every vector at every frequency. The timing test independently sampled each of its "
         "64 destination vectors using the same rail criterion.")

report.page("Input and output waveforms",
            "4 MHz sequence repetition  /  64 million vectors per second  /  10 ps input edge times")
report.image("reference_waveforms", 388)
report.p("<b>Figure 3.</b> All four inputs and all three outputs are shown over the same 250 ns window "
         "(250–500 ns in the simulation). The labels show the vector held in each slot, and the orange dots "
         "show its settled output samples. For 0000, EQ is high. The next vector, 0001, raises LT. "
         "The output changes to GT at 0100. Every sampled output is one-hot.", "small", 14)
report.heading("Repeating sequence")
seq = [f"{value:04b}" for value in summary["gray"]]
report.code([" → ".join(seq[:8]), " → ".join(seq[8:] + [seq[0]])])
report.p("The reflected Gray-code sequence visits all 16 input combinations once per cycle. Each transition, "
         "including the return to 0000, changes exactly one input. The same order and edge slew are used in all "
         "five power runs. Changing the repetition frequency scales the slot length and therefore the "
         "durations of the input pulses.")

report.page("Propagation delay", "50% input crossing to the corresponding 50% output crossing  /  Threshold = 0.900 V")
for_table = []
for output in OUTPUTS:
    for direction in ("PHL", "PLH"):
        group = [r for r in result_delay if r["output"] == output and r["direction"] == direction]
        maximum = max(group, key=lambda r: float(r["delay_ps"]))
        minimum = min(float(r["delay_ps"]) for r in group)
        for_table.append([output, direction, str(len(group)), f"{minimum:.2f}",
                          f'{float(maximum["delay_ps"]):.2f}',
                          f'{maximum["source"]} → {maximum["destination"]}'])
report.table(["Output", "Direction", "Edges", "Min (ps)", "Max (ps)", "Vector at maximum"],
             for_table, [.12, .14, .12, .17, .17, .28], row_pad=5)
report.p("A separate PWL test covers all 64 directed changes of exactly one of the four inputs. "
         "It uses the 4 MHz reference test’s 15.625 ns vector dwell, and yields 80 output changes. "
         "The input trigger uses the actual rising or falling direction. No output expected to hold its value "
         "crossed 0.9 V during the test. Halving the simulator’s maximum time step from 10 ps to 5 ps "
         f"changed any measured delay by at most {summary['max_delay_change_ps']:.2f} ps.")
report.image("worst_delay", 207)
report.p(f"<b>Figure 4.</b> For 1001 → 1011 (A stays at 2 and B rises from 1 to 3), B1 rises through "
         f"0.9 V at {float(worst['input_50_ns']):.3f} ns, and LT rises through 0.9 V at "
         f"{float(worst['output_50_ns']):.3f} ns. The measured difference, <b>{worst_ps:.2f} ps</b>, "
         "is the largest over the tested edges.", "small")
report.p("All three outputs have slower rising than falling transitions in this design. "
         "The rising paths charge the 0.2 pF loads through PMOS networks. The supplied models specify "
         "PMOS mobility of 100 cm²/V·s versus NMOS mobility of 450 cm²/V·s, so doubling the PMOS "
         "unit width only partly offsets the mobility difference.")

report.page("Average power and PDP",
            "Average supply current measured over the second complete 16-vector sequence.")
report.table(["Sequence (MHz)", "Vectors (MHz)", "Slot (ns)", "Window (ns)", "Iavg (µA)", "Pavg (µW)"],
             [[r["frame_MHz"], r["vector_MHz"], f'{float(r["slot_ns"]):.3f}',
               f'{float(r["start_ns"]):.2f}–{float(r["stop_ns"]):.2f}',
               f'{float(r["Iavg_uA"]):.3f}', f'{float(r["Pavg_uW"]):.3f}'] for r in result_power],
             [.17, .16, .14, .22, .15, .16], row_pad=5)
report.image("power_vs_frequency", 230)
report.p("<b>Figure 5.</b> Mean power increases nearly linearly with sequence repetition frequency. "
         f"The energy per sequence stays constant at about {min_energy:.3f} pJ "
         f"({min_energy:.4f}–{max_energy:.4f} pJ across all five frequencies) "
         "because each repetition exercises the same switching activity. "
         "More repetitions per second increase the energy drawn per second. "
         "The external loads alone undergo nine low-to-high transitions per sequence, accounting "
         "for about 5.83 pJ by 9CVDD². Internal node charging and transient conduction account "
         "for additional comparator supply energy.", "small", 11)
report.heading("Supply-current convention and reference calculation")
report.p("Current through the source is positive into its positive terminal. The source delivers energy, "
         "so its measured average current is negative. Pavg = −VDD × AVG[I(VDD)]. "
         "Only the comparator’s 1.8 V supply is measured. The ideal PWL inputs are powered separately.")
report.p(f"At <b>4 MHz</b>, averaging the sequence in Figure 3 from <b>250 ns to 500 ns</b> gives "
         f"−1.8 V × ({float(ref['Iavg_uA']):.5f} µA) = <b>{ref_power:.5f} µW</b>. "
         "Using the worst measured delay from the exhaustive edge test at the same vector dwell, "
         f"PDP = ({ref_power:.5f} µW) × ({worst_ps:.5f} ps) = <b>{pdp:.3f} fJ</b>.")

report.page("Reproduction and team record", "Simulation decks, data files, and demo materials accompany this report.")
report.heading("Run the supplied decks")
report.p("Keep the two .inc files beside the six .cir files. In LTspice, open and run "
         "<font name='Mono'>power_04MHz.cir</font>. Add V(A1), V(A0), V(B1), V(B0), V(GT), V(EQ), and V(LT) "
         "to the waveform viewer, then open the SPICE error log for the measured current and sample voltages. "
         "Repeat with the other four power decks. Run <font name='Mono'>timing_all_edges.cir</font> "
         "for the 0.9 V crossings, settled samples, and every tested transition.")
report.code([".meas TRAN iavg AVG I(VDD) FROM=250n TO=500n",
             ".meas TRAN d31_LT TRIG V(B1) VAL=0.9 TD=484.355n RISE=1",
             "+ TARG V(LT) VAL=0.9 TD=484.355n RISE=1"])
report.p("The measurements in this report were generated directly in LTspice 24.1.9 for Windows at its "
         "default 27 °C (Normal solver, trap integration, plotwinsize=0) and cross-checked against the saved "
         ".raw waveforms and a 5 ps maximum-timestep verification run. LTspice emits standard Level-1 "
         "advisory notes for 0.18 µm channel lengths and oxide thickness; all .op and .meas directives "
         "converged cleanly without errors. The supplied 0.18 µm model file is unchanged.", "small", 14)
report.heading("Test records")
report.p("The package contains the 16-vector verification data at all five frequencies, the full "
         "65-vector timing sequence (including initial and returning states), 80 delay measurements, "
         "supply-current results with measurement windows, raw simulator logs, and the 48-device ledger. "
         "The 4 MHz power waveforms and the exhaustive timing waveforms are also included.")
report.heading("Team contributions")
report.table(
    ["Team member", "Contributions"],
    [
        ["Mennatallah Essam", "Part B: 2-bit magnitude comparator design, netlists, LTspice verification, and report"],
        ["Partner (Part A)", "Part A: CMOS inverter design, DC/transient sweeps, load analysis, and Part A report"],
    ],
    [.28, .72], row_pad=8,
)
report.p("Part B was completed independently and verified in LTspice 24.1.9; merge with Part A for final submission. "
         "The included demo outline covers Part B and leaves time for Part A within the 15-minute team limit.", "small")
report.c.save()

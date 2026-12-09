# Part B · 2-Bit CMOS Magnitude Comparator

CSCE 3303 — Fundamental Microelectronics (Fall 2026)

This repository contains the Part B static complementary CMOS implementation, LTspice 24.1.9 simulation decks, verification data, figures, and technical report for a **2-bit unsigned magnitude comparator** (`A = A1 A0`, `B = B1 B0` → active-high `GT`, `EQ`, `LT`) in 0.18 µm Level-1 CMOS technology (`VDD = 1.8 V`, `L = 0.18 µm`, `0.2 pF` capacitive load on each output).

## Summary of LTspice 24.1.9 Results

| Metric | Measured Value (LTspice 24.1.9) |
|---|---|
| Total MOSFET count | 48 static CMOS devices (`INV`, `NAND2`, `NOR2`, `OAI21`) |
| Functional verification | `80 / 80` vector checks PASS across 5 frequencies (`240 / 240` output rails, max error `1.205 µV`) |
| Exhaustive edge timing | `80 / 80` output edges across all 64 directed single-input transitions (`192 / 192` settled checks PASS) |
| Worst-case propagation delay (`tp,worst`) | **`290.81 ps`** (`1001 → 1011`, `B1`↑ → `LT`↑, `tPLH`) |
| Reference average power (`4 MHz`, `250–500 ns`) | **`31.103 µW`** (`AVG[I(VDD)] = -17.279 µA`, energy `7.776 pJ/seq`) |
| Reference PDP (`4 MHz`) | **`9.045 fJ`** |
| Timestep sensitivity (`10 ps → 5 ps`) | Max delay shift `0.12 ps` |

---

## Circuit Schematics

### Gate-Level Hierarchy
Two reusable bit slices (`BITS`) generate active-low `NGi`, `NLi`, and `NEi`, feeding two `OAI21` gates (`GT`, `LT`) and one `NOR2` gate (`EQ`).

![Gate-Level Schematic](figures/gate_schematic.png)

### Transistor-Level Leaf Cells
Unit widths use `n = 5` (`Wn = 0.90 µm`) and `p = 2n` (`Wp = 1.80 µm`), doubled in two-transistor series stacks (`1.80 µm` NMOS, `3.60 µm` PMOS), with all channel lengths `L = 0.18 µm` and bodies tied locally to sources.

![Transistor-Level Schematic](figures/transistor_schematic.png)

---

## LTspice 24.1.9 Simulation Waveforms & Results

### 1. Exhaustive Truth-Table Verification (4 MHz Reference Sequence)
All 16 input combinations are driven in single-bit-changing Gray-code order (`0000 → 0001 → … → 1000 → 0000`) with `10 ps` rise/fall edges and sampled at 80% of each slot.

![4 MHz Reference Input and Output Waveforms](figures/reference_waveforms.png)

### 2. Propagation Delay & Worst-Case Transition
Measured at the 50% `VDD` (`0.9 V`) crossings across all 64 directed single-input transitions in `decks/timing_all_edges.cir`:

| Output | Direction | Edges | Min (ps) | Max (ps) | Vector at Maximum |
|---|---|---:|---:|---:|---|
| `GT` | `tPHL` | 13 | 127.24 | 188.32 | `1110 → 0110` |
| `GT` | `tPLH` | 13 | 215.10 | 285.28 | `0110 → 1110` |
| `EQ` | `tPHL` | 14 | 140.09 | 183.97 | `1111 → 0111` |
| `EQ` | `tPLH` | 14 | 260.75 | 283.96 | `1101 → 1111` |
| `LT` | `tPHL` | 13 | 131.14 | 184.86 | `1011 → 1001` |
| `LT` | `tPLH` | 13 | 217.80 | **290.81** | **`1001 → 1011`** |

![Worst-Case Propagation Delay Waveform](figures/worst_delay.png)

### 3. Average Power vs. Frequency & Reference PDP
Using `.meas TRAN iavg AVG I(VDD) FROM=... TO=...` over the second complete 16-vector repetition after initial transients settle, with `Pavg = -1.8 × AVG[I(VDD)]`:

| Sequence Freq (MHz) | Vector Rate (MHz) | Slot (ns) | Measurement Window (ns) | `Iavg` (µA) | `Pavg` (µW) | Energy / Seq (pJ) |
|---:|---:|---:|---|---:|---:|---:|
| 1 | 16 | 62.500 | `1000.00–2000.00` | −4.320 | 7.776 | 7.776 |
| 2 | 32 | 31.250 | `500.00–1000.00` | −8.640 | 15.552 | 7.776 |
| **4 (ref)** | **64** | **15.625** | **`250.00–500.00`** | **−17.279** | **31.103** | **7.776** |
| 6 | 96 | 10.417 | `166.67–333.33` | −25.919 | 46.653 | 7.776 |
| 8 | 128 | 7.813 | `125.00–250.00` | −34.560 | 62.207 | 7.776 |

![Average Supply Power vs Sequence Frequency](figures/power_vs_frequency.png)

**LTspice 24.1.9 SPICE Error Log excerpts:**
```text
# decks/power_04MHz.cir
iavg: AVG(I(VDD))=-1.72792167242e-05 FROM 2.5e-07 TO 5e-07
-> Pavg = -1.8 V * (-17.279217 uA) = 31.10259 uW

# decks/timing_all_edges.cir (worst-case edge, event 31: 1001 -> 1011)
d31_lt=2.90805556708e-10 FROM 4.8438e-07 TO 4.84670805557e-07
-> tp,worst = 290.80556 ps
-> PDP (4 MHz) = 31.10259 uW * 290.80556 ps = 9.045 fJ
```

---

## Repository Contents

- **`Part_B_Comparator_Report.pdf`** — Complete 8-page Part B report (Boolean derivation, schematics, truth table, delay characterization, 5-frequency power & PDP analysis).
- **`decks/`** — Static CMOS cell library (`comparator_cells.inc`) and six standalone LTspice netlists (`power_01MHz.cir` … `power_08MHz.cir`, `timing_all_edges.cir`).
- **`results/`** — LTspice 24.1.9 `.log` files, settled truth-table CSV, 80-edge delay CSV, 5-frequency power CSV, saved waveform `.npz` arrays, and 48-MOSFET device ledger.
- **`figures/`** — Schematics and simulation plots rendered directly from the LTspice 24.1.9 waveforms.
- **`Demo_Outline.md`** — Presenter outline for the Part B portion of the team demo recording.

## How to Run in LTspice

> **Note:** The course-supplied 0.18 µm Level-1 MOSFET model file (`MOSFET_models_0p18.inc`) is excluded from Git via `.gitignore`. Place your copy of the course model file inside `decks/MOSFET_models_0p18.inc` before simulating.

1. Open `decks/power_04MHz.cir` in **LTspice** and press **Run**.
2. Plot `V(A1)`, `V(A0)`, `V(B1)`, `V(B0)`, `V(GT)`, `V(EQ)`, and `V(LT)` in separate panes, and zoom to `250–500 ns`.
3. Open **View → SPICE Error Log** (`Ctrl+L`) to inspect `iavg` and all 48 settled samples (`s00_GT` through `s15_LT`).
4. Repeat for `power_01MHz.cir`, `power_02MHz.cir`, `power_06MHz.cir`, and `power_08MHz.cir`.
5. Run `decks/timing_all_edges.cir` and zoom to `V(B1)` and `V(LT)` around `484.35–484.80 ns` to inspect the worst-case `290.81 ps` transition.

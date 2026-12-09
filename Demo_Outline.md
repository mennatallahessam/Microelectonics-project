# Part B recording outline

**Target length** 7 minutes for Part B, leaving up to 8 minutes for Part A within the team's 15-minute limit.

| Time | Presenter | On screen | What to explain |
|---|---|---|---|
| 0:00–0:45 | Member 1 | Report page 1 | Show the two unsigned inputs and the three active-high results. The high bit decides the comparison unless the high bits are equal. |
| 0:45–2:00 | Member 1 | Report pages 2–3 and the cell include | Follow NG, NL, and NE from a single bit slice into the final OAI21 and NOR2 gates. Point out the 0.90 µm and 1.80 µm unit widths, doubled widths in series paths, source-to-body ties, total of 48 devices, and the 0.2 pF loads. |
| 2:00–3:25 | Member 2 | 4 MHz deck, truth table, and waveforms | Run the 4 MHz test. Show 0000 giving EQ, 0001 giving LT, and 0100 giving GT. Explain the single-bit changing Gray-code sequence and the 80% slot sampling rule. |
| 3:25–4:50 | Member 2 | Timing deck and report page 6 | Show how both input and output are measured at 0.9 V. Zoom to B1 and LT around 484.4 ns. The event 1001 → 1011 changes the comparison from greater than to less than, with LT rising after about 298.82 ps in the reference results. |
| 4:50–6:10 | Member 1 | SPICE log and power graph | Show the 4 MHz `AVG I(VDD)` entry over 250–500 ns. Use the negative current sign to compute about 32.283 µW. Show how raising the sequence frequency raises average power because similar energy is drawn per repetition. |
| 6:10–7:00 | Both | Report pages 7–8 | Show the 4 MHz PDP calculation, about 9.647 fJ. State each member's actual project contribution. |

The numeric examples are from the measured ngspice baseline. If the live LTspice values differ, present the values from the simulator visible in the recording and identify its measurement interval.

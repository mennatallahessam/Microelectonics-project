"""Generate portable SPICE decks and reproduce the Part B measurements with ngspice."""
import argparse
import csv
import ctypes as ct
import ctypes.util
import json
import os
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
DECKS = ROOT / "decks"
RESULTS = ROOT / "results"
VDD = 1.8
EDGE_NS = 0.010
REFERENCE_MHZ = 4
FREQUENCIES = (1, 2, 4, 6, 8)
INPUTS = ("A1", "A0", "B1", "B0")
OUTPUTS = ("GT", "EQ", "LT")
SIGNALS = INPUTS + OUTPUTS

# Per transistor: identifier, drain, gate, source, channel type, width in micrometres.
# In every device line the source and body nodes are identical.
CELLS = {
    "INV": ("A Y VDD VSS", (
        ("MP1", "Y", "A", "VDD", "P", 1.8),
        ("MN1", "Y", "A", "VSS", "N", 0.9),
    )),
    "NAND2": ("A B Y VDD VSS", (
        ("MP1", "Y", "A", "VDD", "P", 1.8),
        ("MP2", "Y", "B", "VDD", "P", 1.8),
        ("MN1", "Y", "A", "NX", "N", 1.8),
        ("MN2", "NX", "B", "VSS", "N", 1.8),
    )),
    "NOR2": ("A B Y VDD VSS", (
        ("MP1", "Y", "A", "PX", "P", 3.6),
        ("MP2", "PX", "B", "VDD", "P", 3.6),
        ("MN1", "Y", "A", "VSS", "N", 0.9),
        ("MN2", "Y", "B", "VSS", "N", 0.9),
    )),
    "OAI21": ("A B C Y VDD VSS", (
        ("MP1", "Y", "A", "PX", "P", 3.6),
        ("MP2", "PX", "B", "VDD", "P", 3.6),
        ("MP3", "Y", "C", "VDD", "P", 1.8),
        ("MN1", "Y", "A", "NX", "N", 1.8),
        ("MN2", "Y", "B", "NX", "N", 1.8),
        ("MN3", "NX", "C", "VSS", "N", 1.8),
    )),
}

BIT_INSTANCES = (
    ("XNotA", "A AN", "INV"),
    ("XNotB", "B BN", "INV"),
    ("XNgt", "A BN NG", "NAND2"),
    ("XNlt", "AN B NL", "NAND2"),
    ("XNe", "NG NL NE", "NAND2"),
)
TOP_INSTANCES = (
    ("XHigh", "A1 B1 NG1 NL1 NE1", "BITS"),
    ("XLow", "A0 B0 NG0 NL0 NE0", "BITS"),
    ("XGt", "NE1 NG0 NG1 GT", "OAI21"),
    ("XEq", "NE1 NE0 EQ", "NOR2"),
    ("XLt", "NE1 NL0 NL1 LT", "OAI21"),
)


def cell_lines(instances):
    return [f"{name} {nodes} VDD VSS {cell}" for name, nodes, cell in instances]


def circuit_include():
    lines = ["* Static CMOS 2-bit unsigned magnitude comparator.",
             "* MOSFET node order: drain gate source bulk. Dimensions are SI-suffixed.",
             "* Xdiff = 0.54 um. A = W*Xdiff. P = 2*(W+Xdiff)."]
    for cell, (pins, devices) in CELLS.items():
        lines.extend(("", f".subckt {cell} {pins}"))
        for name, drain, gate, source, kind, width in devices:
            area = 0.54 * width
            perimeter = 2 * (0.54 + width)
            lines.append(f"{name} {drain} {gate} {source} {source} {kind}MOS0P18 "
                         f"W={width:g}u L=0.18u AS={area:g}p AD={area:g}p "
                         f"PS={perimeter:g}u PD={perimeter:g}u")
        lines.append(f".ends {cell}")
    lines.extend(("", ".subckt BITS A B NG NL NE VDD VSS", *cell_lines(BIT_INSTANCES),
                  ".ends BITS", "",
                  ".subckt COMP2 A1 A0 B1 B0 GT EQ LT VDD VSS", *cell_lines(TOP_INSTANCES),
                  ".ends COMP2", ""))
    return "\n".join(lines)


def bits(state):
    return tuple((state >> shift) & 1 for shift in (3, 2, 1, 0))


def expected(state):
    a, b = divmod(state, 4)
    return (int(a > b), int(a == b), int(a < b))


def euler_states():
    outgoing = {i: [i ^ (1 << bit) for bit in reversed(range(4))] for i in range(16)}
    stack, trail = [0], []
    while stack:
        node = stack[-1]
        if outgoing[node]:
            stack.append(outgoing[node].pop())
        else:
            trail.append(stack.pop())
    states = tuple(reversed(trail))
    edges = tuple(zip(states, states[1:]))
    assert len(edges) == len(set(edges)) == 64
    assert states[0] == states[-1] == 0
    assert all((a ^ b).bit_count() == 1 for a, b in edges)
    return states


def ns(value):
    return f"{value:.12g}n"


def pwl(states, slot, index):
    data = [(0, bits(states[0])[index] * VDD)]
    for position, (before, after) in enumerate(zip(states, states[1:]), start=1):
        previous, following = bits(before)[index], bits(after)[index]
        if previous != following:
            data.extend(((position * slot, previous * VDD),
                         (position * slot + EDGE_NS, following * VDD)))
    return [f"V{INPUTS[index]} {INPUTS[index]} 0 PWL("] + [
        f"+ {ns(time)} {volts:g}" for time, volts in data
    ] + ["+ )"]


def make_deck(title, states, slot, *, power_window=None, timing=False, max_step=0.01):
    stop = len(states) * slot if timing else power_window[1] + slot / 4
    lines = [title, ".include MOSFET_models_0p18.inc", ".include comparator_cells.inc",
             "VDD VDD 0 1.8",
             "XComparator A1 A0 B1 B0 GT EQ LT VDD 0 COMP2",
             *(f"C{o} {o} 0 0.2p" for o in OUTPUTS)]
    for pin in range(4):
        lines.extend(pwl(states, slot, pin))
    lines.extend((".options plotwinsize=0 reltol=0.0001 abstol=1e-13 vntol=1e-7",
                  f".tran {ns(max_step)} {ns(stop)} 0 {ns(max_step)}",
                  ".save V(A1) V(A0) V(B1) V(B0) V(GT) V(EQ) V(LT) I(VDD)"))
    if timing:
        lines.append("* Positive TD values isolate the crossings for each tested vector change.")
        for number, (a, b) in enumerate(zip(states, states[1:]), start=1):
            pin = next(i for i in range(4) if bits(a)[i] != bits(b)[i])
            input_edge = "RISE" if bits(b)[pin] else "FALL"
            threshold_start = ns(number * slot - 0.020)
            for name, old, new in zip(OUTPUTS, expected(a), expected(b)):
                if old != new:
                    output_edge = "RISE" if new else "FALL"
                    lines.extend((
                        f".meas TRAN d{number:02d}_{name} TRIG V({INPUTS[pin]}) "
                        f"VAL=0.9 TD={threshold_start} {input_edge}=1",
                        f"+ TARG V({name}) VAL=0.9 TD={threshold_start} {output_edge}=1",
                    ))
            for name in OUTPUTS:
                lines.append(f".meas TRAN s{number:02d}_{name} FIND V({name}) "
                             f"AT={ns((number + 0.8) * slot)}")
    else:
        start, end = power_window
        lines.extend(("* Average over the second complete 16-vector sequence.",
                      f".meas TRAN iavg AVG I(VDD) FROM={ns(start)} TO={ns(end)}",
                      "* Pavg (W) = -1.8 * iavg (A)."))
        for number in range(16):
            for name in OUTPUTS:
                lines.append(f".meas TRAN s{number:02d}_{name} FIND V({name}) "
                             f"AT={ns(start + (number + 0.8) * slot)}")
    lines.extend((".end", ""))
    return "\n".join(lines)


class VectorInfo(ct.Structure):
    _fields_ = [
        ("name", ct.c_char_p), ("type", ct.c_int), ("flags", ct.c_short),
        ("real_data", ct.POINTER(ct.c_double)), ("complex_data", ct.c_void_p),
        ("length", ct.c_int),
    ]


class Ngspice:
    def __init__(self):
        self.lib = ct.CDLL(ct.util.find_library("ngspice") or "libngspice.so.0")
        callback = ct.CFUNCTYPE(ct.c_int, ct.c_char_p, ct.c_int, ct.c_void_p)
        self.messages = []
        self.callback = callback(self._record)
        self.lib.ngSpice_Init.argtypes = [callback, ct.c_void_p, ct.c_void_p,
                                        ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_void_p]
        self.lib.ngSpice_Command.argtypes = [ct.c_char_p]
        self.lib.ngGet_Vec_Info.argtypes = [ct.c_char_p]
        self.lib.ngGet_Vec_Info.restype = ct.POINTER(VectorInfo)
        self.lib.ngSpice_Init(self.callback, None, None, None, None, None, None)
        self.command("set noaskquit")
        self.command("set numdgt=12")
        self.command("version")

    def _record(self, line, _identifier, _user):
        self.messages.append(line.decode(errors="replace"))
        return 0

    def command(self, command):
        code = self.lib.ngSpice_Command(command.encode())
        if code:
            raise RuntimeError(f"ngspice returned {code} for {command}")

    def run(self, path, logfile):
        self.messages.clear()
        self.command(f"source {path.name}")
        self.command("run")
        logfile.write_text("\n".join(self.messages) + "\n")
        if any("error" in line.lower() or "failed" in line.lower() for line in self.messages):
            raise RuntimeError(f"Check simulator messages in {logfile}")
        data = {}
        for signal in ("time", *SIGNALS, "vdd#branch"):
            pointer = self.lib.ngGet_Vec_Info(signal.lower().encode())
            if not pointer:
                raise RuntimeError(f"Missing simulator vector {signal}")
            vector = pointer.contents
            data[signal] = np.ctypeslib.as_array(vector.real_data, shape=(vector.length,)).copy()
        data["time"] *= 1e9
        self.command("destroy all")
        return data


def write_csv(name, rows):
    with (RESULTS / name).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_measures(log_path):
    return {name: float(value) for name, value in re.findall(
        r"^stdout\s+(\w+)\s*=\s*([-+.\deE]+)", log_path.read_text(), re.MULTILINE
    )}


def write_device_ledger():
    cells = []
    for name, nodes, cell in TOP_INSTANCES:
        if cell == "BITS":
            cells.extend((f"XComparator.{name}.{subname}", subcell)
                         for subname, _, subcell in BIT_INSTANCES)
        else:
            cells.append((f"XComparator.{name}", cell))
    rows = []
    for path, cell in cells:
        for name, drain, gate, source, kind, width in CELLS[cell][1]:
            rows.append(dict(instance=f"{path}.{name}", cell=cell, channel=kind + "MOS",
                             drain_local=drain, gate_local=gate, source_local=source,
                             bulk_local=source, W_um=width, L_um=0.18,
                             AS_um2=round(0.54 * width, 6), AD_um2=round(0.54 * width, 6),
                             PS_um=round(2 * (0.54 + width), 6), PD_um=round(2 * (0.54 + width), 6)))
    assert len(rows) == 48
    write_csv("device_ledger.csv", rows)


def mean_current(vectors, start, end):
    t = vectors["time"]
    current = vectors["vdd#branch"]
    inner = (t > start) & (t < end)
    window_t = np.r_[start, t[inner], end]
    window_i = np.r_[np.interp(start, t, current), current[inner], np.interp(end, t, current)]
    return float(np.sum(np.diff(window_t) * (window_i[1:] + window_i[:-1]) / 2) / (end - start))


def sample(vectors, state, time_ns):
    values = [float(np.interp(time_ns, vectors["time"], vectors[signal])) for signal in SIGNALS]
    required = bits(state) + expected(state)
    for value, bit in zip(values, required):
        if abs(value - bit * VDD) > 0.01 * VDD:
            raise ValueError(f"Rail check failed at {time_ns} ns for {state:04b}: {values}")
    return values[4:]


def crossings(vectors, signal, low, high):
    t = vectors["time"]
    sl = slice(max(0, np.searchsorted(t, low) - 1), np.searchsorted(t, high) + 1)
    t, voltage = t[sl], vectors[signal][sl]
    left, right = voltage[:-1], voltage[1:]
    up = (left < 0.9) & (right >= 0.9)
    down = (left > 0.9) & (right <= 0.9)
    indices = np.flatnonzero(up | down)
    return [(float(t[i] + (0.9 - left[i]) * (t[i + 1] - t[i]) / (right[i] - left[i])),
             "PLH" if up[i] else "PHL") for i in indices]


def measure_timing(vectors, sequence, slot):
    delays, unchanged_crossings = [], []
    for index, (a, b) in enumerate(zip(sequence, sequence[1:]), start=1):
        when = index * slot
        pin = next(i for i in range(4) if bits(a)[i] != bits(b)[i])
        input_name = INPUTS[pin]
        input_time, input_edge = crossings(vectors, input_name, when - 0.02, when + 0.02)[0]
        sample(vectors, b, when + 0.8 * slot)
        for name, old, new in zip(OUTPUTS, expected(a), expected(b)):
            output_edges = crossings(vectors, name, when - 0.02, when + 0.8 * slot)
            if old == new:
                if output_edges:
                    unchanged_crossings.append((index, name, len(output_edges)))
                continue
            direction = "PLH" if new else "PHL"
            output_time = next(t for t, d in output_edges if d == direction)
            delay_ns = output_time - input_time
            if delay_ns <= 0:
                raise ValueError(f"Invalid delay on {index}, {name}: {delay_ns}")
            delays.append(dict(event=index, source=f"{a:04b}", destination=f"{b:04b}",
                               input=input_name, input_edge=input_edge, output=name, direction=direction,
                               input_50_ns=input_time, output_50_ns=output_time,
                               delay_ps=delay_ns * 1000, output_crossings=len(output_edges)))
    return delays, unchanged_crossings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decks-only", action="store_true", help="Generate files for LTspice without running ngspice.")
    args = parser.parse_args()
    RESULTS.mkdir(exist_ok=True)
    (DECKS / "comparator_cells.inc").write_text(circuit_include())
    gray = tuple(i ^ (i >> 1) for i in range(16))
    timing = euler_states()
    slot_ref = 1000 / (16 * REFERENCE_MHZ)
    power_decks = []
    for rate in FREQUENCIES:
        slot = 1000 / (16 * rate)
        frame = 1000 / rate
        path = DECKS / f"power_{rate:02d}MHz.cir"
        path.write_text(make_deck(f"Part B comparator power at {rate} MHz sequence repetition",
                                  gray * 3, slot, power_window=(frame, 2 * frame)))
        power_decks.append((rate, slot, frame, path))
    path = DECKS / "timing_all_edges.cir"
    path.write_text(make_deck("Part B comparator timing across 64 directed single-input transitions",
                              timing, slot_ref, timing=True))
    if args.decks_only:
        return
    os.chdir(DECKS)
    spice = Ngspice()
    (RESULTS / "simulator_version.txt").write_text("\n".join(spice.messages) + "\n")
    write_device_ledger()
    power, validation = [], []
    for rate, slot, frame, path in power_decks:
        log = RESULTS / f"{path.stem}.log"
        wave = spice.run(path, log)
        measures = read_measures(log)
        for index, state in enumerate(gray):
            time_ns = frame + (index + 0.8) * slot
            volts = sample(wave, state, time_ns)
            for signal, volts_value in zip(OUTPUTS, volts):
                assert np.isclose(measures[f"s{index:02d}_{signal.lower()}"], volts_value, atol=2e-6)
            validation.append(dict(frame_MHz=rate, slot=index, time_ns=time_ns, vector=f"{state:04b}",
                                   A=state // 4, B=state % 4,
                                   expected="".join(map(str, expected(state))),
                                   GT_V=volts[0], EQ_V=volts[1], LT_V=volts[2], check="PASS"))
        iavg = measures["iavg"]
        assert np.isclose(mean_current(wave, frame, frame * 2), iavg, rtol=1e-4, atol=1e-10)
        power.append(dict(frame_MHz=rate, vector_MHz=16 * rate, slot_ns=slot,
                          start_ns=frame, stop_ns=2 * frame, Iavg_uA=iavg * 1e6,
                          Pavg_uW=-VDD * iavg * 1e6, sequence_energy_pJ=-VDD * iavg * frame * 1e3))
        if rate == REFERENCE_MHZ:
            np.savez_compressed(RESULTS / "reference_waveforms.npz", **wave)
    path = DECKS / "timing_all_edges.cir"
    wave = spice.run(path, RESULTS / f"{path.stem}.log")
    delays, glitches = measure_timing(wave, timing, slot_ref)
    measured_delays = read_measures(RESULTS / f"{path.stem}.log")
    for row in delays:
        measure = f'd{row["event"]:02d}_{row["output"].lower()}'
        assert np.isclose(measured_delays[measure] * 1e12, row["delay_ps"], atol=0.01)
    np.savez_compressed(RESULTS / "timing_waveforms.npz", **wave)
    write_csv("truth_validation.csv", validation)
    write_csv("power.csv", power)
    write_csv("timing_all_edges.csv", delays)
    write_csv("timing_sequence.csv",
              [dict(slot=i, vector=f"{state:04b}", expected="".join(map(str, expected(state))))
               for i, state in enumerate(timing)])

    # Repeat the same timing experiment at half the maximum integration step.
    fine = DECKS / "_timing_finer_tmp.cir"
    try:
        fine.write_text(make_deck("Comparator timing integration-step verification",
                                  timing, slot_ref, timing=True, max_step=0.005))
        wave_fine = spice.run(fine, RESULTS / "timing_finer.log")
        fine_delays, fine_glitches = measure_timing(wave_fine, timing, slot_ref)
        assert [(d["event"], d["output"]) for d in delays] == [
            (d["event"], d["output"]) for d in fine_delays]
        assert glitches == fine_glitches
    finally:
        fine.unlink(missing_ok=True)
    summary = dict(reference_MHz=REFERENCE_MHZ, gray=list(gray), timing=list(timing),
                   max_delay_change_ps=max(abs(a["delay_ps"] - b["delay_ps"])
                                           for a, b in zip(delays, fine_delays)),
                   unchanged_crossings=glitches)
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2))
    print(f"PASS: {len(validation)} settled vectors and {len(delays)} measured output transitions.")
    print(max(delays, key=lambda row: row["delay_ps"]))
    print(power)


if __name__ == "__main__":
    main()

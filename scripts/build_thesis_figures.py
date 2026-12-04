"""Build the SVG figures for thesis-carbon-aware-manufacturing.html.

Inputs are public:
  * Raw Hurco CNC logs (1 Hz power meter + controller signals) in
    github.com/ASM-21/Oil-Pump-and-WattTime-Sustainability-Scripts (Al6061Body/).
  * Chapter 3 scheduling numbers committed in that repo at
    "WattTime Analysis Folder/ch3_outputs/ch3_numbers.md" (Table 3-2 and the
    method comparison). They are copied below so this script runs without
    WattTime credentials.

Usage:
    python3 scripts/build_thesis_figures.py /path/to/Oil-Pump-and-WattTime-Sustainability-Scripts

Writes images/thesis/fig-power-trace.svg and images/thesis/fig-scheduling.svg.
Needs pandas only; the SVG is written by hand so it stays small and crisp.
"""
import os
import sys
from html import escape

import pandas as pd

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "images", "thesis")
FONT = "font-family=\"-apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif\""

# ---------------------------------------------------------------- figure 2 --
TRACE_FILE = "Al6061_body20_p1.csv"   # a typical complete run of body program 1

FAMILIES = [  # (label, colour, test)
    ("Facing", "#8ecae6", lambda o: o.startswith("FACE") or o == "FLOOR_FACING"),
    ("Roughing and profiling", "#4CAF50", lambda o: o.startswith(("CAVITY", "WALL_FLOOR", "PLANAR_PROFILING"))),
    ("Finishing", "#f4a261", lambda o: o.startswith("FINISH")),
    ("Spot, drill and tap", "#9b72cf", lambda o: o.startswith(("SPOTTING", "DRILLING", "TAPPING"))),
    ("Deburr and engrave", "#e76f51", lambda o: o.startswith(("PLANAR_DEBURRING", "ENGRAVING"))),
]


def family(op):
    for label, colour, test in FAMILIES:
        if test(op):
            return label, colour
    return "Between operations", "#e9e9e9"


def read_trace(repo):
    path = os.path.join(repo, "Al6061Body", TRACE_FILE)
    d = pd.read_csv(path)
    d["T"] = pd.to_datetime(d["Time"], errors="coerce", format="mixed")
    d = d.dropna(subset=["T"])
    w = d.pivot_table(index="T", columns="Dataname", values="Value", aggfunc="first").sort_index()
    sys.path.insert(0, os.path.join(repo, "Machine Specific Scripts", "CNC"))
    from EnergyForFeatureLib import EnergyAnalyzer  # repo's own UUID -> operation map
    names = EnergyAnalyzer().uuid_to_operation
    s = pd.DataFrame(index=w.index)
    s["P"] = pd.to_numeric(w["active power"], errors="coerce").ffill().clip(lower=0) / 1000.0
    s["kwh"] = pd.to_numeric(w["forward kWh"], errors="coerce").ffill()
    s["op"] = w["processKindId"].ffill().astype(str).str.strip().str.upper().map(lambda u: names.get(u, "NONE"))
    s = s.dropna(subset=["P"])
    s["t"] = (s.index - s.index[0]).total_seconds() / 60.0
    return s


def power_trace_svg(s):
    W, H, L, R, T, B = 900, 400, 64, 20, 24, 112
    tmax = s["t"].max()
    pmax = 7.0
    x = lambda t: L + (W - L - R) * t / tmax
    y = lambda p: T + (H - T - B) * (1 - p / pmax)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" {FONT} font-size="13" role="img" '
             f'aria-labelledby="t2 d2"><title id="t2">Metered power during one CNC run of the pump body</title>'
             f'<desc id="d2">Active power in kilowatts over about 18 minutes, shaded by the operation the controller '
             f'reported as active.</desc><rect width="{W}" height="{H}" fill="#fff"/>']
    # operation bands
    blk = (s["op"] != s["op"].shift()).cumsum()
    for _, g in s.groupby(blk):
        label, colour = family(g["op"].iloc[0])
        x0, x1 = x(g["t"].iloc[0]), x(g["t"].iloc[-1] + 1 / 60)
        parts.append(f'<rect x="{x0:.1f}" y="{T}" width="{max(x1 - x0, 0.6):.1f}" height="{H - T - B}" '
                     f'fill="{colour}" fill-opacity="0.35"><title>{escape(g["op"].iloc[0].replace("_", " ").title())}</title></rect>')
    # axes and grid
    for p in range(0, 8):
        parts.append(f'<line x1="{L}" x2="{W - R}" y1="{y(p):.1f}" y2="{y(p):.1f}" stroke="#ddd" stroke-width="1"/>'
                     f'<text x="{L - 8}" y="{y(p) + 4:.1f}" text-anchor="end" fill="#555">{p}</text>')
    for m in range(0, int(tmax) + 1, 2):
        parts.append(f'<text x="{x(m):.1f}" y="{H - B + 18}" text-anchor="middle" fill="#555">{m}</text>')
    parts.append(f'<text x="{(L + W - R) / 2}" y="{H - B + 38}" text-anchor="middle" fill="#333">Minutes into program</text>')
    parts.append(f'<text transform="translate(18 {(T + H - B) / 2}) rotate(-90)" text-anchor="middle" fill="#333">'
                 f'Machine power (kW)</text>')
    # power line
    pts = " ".join(f"{x(t):.1f},{y(p):.1f}" for t, p in zip(s["t"], s["P"]))
    parts.append(f'<polyline points="{pts}" fill="none" stroke="#333" stroke-width="1.2"/>')
    # legend
    items = [(f[0], f[1]) for f in FAMILIES] + [("Between operations", "#e9e9e9")]
    for k, (label, colour) in enumerate(items):
        lx, ly = L + 270 * (k % 3), H - 36 + 22 * (k // 3)
        parts.append(f'<rect x="{lx}" y="{ly - 11}" width="14" height="14" fill="{colour}" fill-opacity="0.6"/>'
                     f'<text x="{lx + 20}" y="{ly + 1}" fill="#333">{escape(label)}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


# ---------------------------------------------------------------- figure 3 --
# From ch3_numbers.md: Table 3-2 (perfect-foresight best start time) and the
# method comparison (what each practical rule captured), percent MOER reduction
# for a 2-hour job inside a 06:00-18:00 day shift.
SCHED = [  # region label, oracle, forecast, traffic light
    ("SPP Kansas (wind)", 39.2, 23.8, 20.0),
    ("CAISO North (solar)", 31.6, 18.1, 17.9),
    ("ERCOT North Central (wind and gas)", 31.5, 19.6, -3.7),
    ("BPA (hydro)", 9.7, 2.8, 3.4),
    ("ISO-NE Connecticut (gas and nuclear)", 6.7, 2.8, 0.4),
    ("MISO Indianapolis (coal)", 4.4, 2.4, 2.7),
]
SERIES = [("Best possible start time", "#2e7d32"), ("Using the grid forecast", "#81c784"),
          ("Simple threshold rule", "#bdbdbd")]


def scheduling_svg():
    W, L, R, T = 900, 300, 60, 56
    row, bar = 66, 16
    H = T + row * len(SCHED) + 44
    lo, hi = -5, 40
    x = lambda v: L + (W - L - R) * (v - lo) / (hi - lo)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" {FONT} font-size="13" role="img" '
             f'aria-labelledby="t3 d3"><title id="t3">Emissions cut by shifting a 2-hour job within the day shift</title>'
             f'<desc id="d3">Percent reduction in marginal emissions for six US grid regions, comparing the best possible '
             f'start time with a forecast-based schedule and a simple threshold rule.</desc>'
             f'<rect width="{W}" height="{H}" fill="#fff"/>']
    lx = L
    for label, colour in SERIES:
        parts.append(f'<rect x="{lx}" y="14" width="14" height="14" fill="{colour}"/>'
                     f'<text x="{lx + 20}" y="26" fill="#333">{label}</text>')
        lx += 20 + 7.3 * len(label) + 26
    for v in range(0, 41, 10):
        parts.append(f'<line x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{T - 6}" y2="{H - 40}" stroke="#e3e3e3"/>'
                     f'<text x="{x(v):.1f}" y="{H - 22}" text-anchor="middle" fill="#555">{v}%</text>')
    parts.append(f'<line x1="{x(0):.1f}" x2="{x(0):.1f}" y1="{T - 6}" y2="{H - 40}" stroke="#888"/>')
    for i, (name, *vals) in enumerate(SCHED):
        y0 = T + i * row
        parts.append(f'<text x="{L - 12}" y="{y0 + 1.5 * bar + 6}" text-anchor="end" fill="#333">{escape(name)}</text>')
        for j, (v, (_, colour)) in enumerate(zip(vals, SERIES)):
            yb = y0 + j * (bar + 2)
            a, b = sorted((x(0), x(v)))
            if v < 0:  # keep the negative bar clear of the region label
                colour = "#e57373"
            parts.append(f'<rect x="{a:.1f}" y="{yb}" width="{max(b - a, 1):.1f}" height="{bar}" fill="{colour}"/>')
            tx = max(x(v), x(0)) + 6   # negative bars get their label right of the zero line
            parts.append(f'<text x="{tx:.1f}" y="{yb + 12.5}" font-size="12" fill="#333">{v:.1f}%</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def main(repo):
    os.makedirs(OUT, exist_ok=True)
    s = read_trace(repo)
    with open(os.path.join(OUT, "fig-power-trace.svg"), "w") as f:
        f.write(power_trace_svg(s))
    with open(os.path.join(OUT, "fig-scheduling.svg"), "w") as f:
        f.write(scheduling_svg())
    e = (s["kwh"].iloc[-1] - s["kwh"].iloc[0]) * 1000
    print(f"trace: {len(s)} samples, {s['t'].max():.1f} min, metered {e:.0f} Wh, "
          f"peak {s['P'].max():.2f} kW, 10th pct {s['P'].quantile(0.1):.2f} kW, ops {s['op'].nunique()}")


if __name__ == "__main__":
    main(sys.argv[1])

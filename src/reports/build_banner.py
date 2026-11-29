"""Project banners in the Stephany Alves Design System (dark, "Strategic Systems" direction).

Usage:
    python -m src.reports.build_banner

Writes docs/media/banner-github-1280x640.png (GitHub social preview) and
docs/media/banner-linkedin-1200x627.png (LinkedIn link/post image). The chart on the right is
the real machine B X-bar chart from the simulated crimp data; the logo is the concept A
monogram, redrawn from its SVG paths, with the serif wordmark.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import PathPatch, Rectangle  # noqa: E402
from matplotlib.path import Path as MplPath  # noqa: E402

from src.spc import chart_table  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "media"
DATA = ROOT / "data" / "simulated" / "crimp_height.csv"

FOREST_900 = "#0B302B"
FOREST_700 = "#1E5246"
IVORY = "#F5F4EC"
SAGE_300 = "#B8C9C0"
SAGE_500 = "#8FA99D"
SIGNAL_500 = "#35D58A"
APRICOT_200 = "#F6D7A7"
NEAR_BLACK = "#101714"
SANS = ["IBM Plex Sans", "Segoe UI", "Arial", "DejaVu Sans"]
MONO = ["IBM Plex Mono", "Consolas", "DejaVu Sans Mono"]
SERIF = ["Newsreader", "Georgia", "DejaVu Serif"]

# Concept A monogram, viewBox 0 0 58 48 (from the design system's sa-monogram SVG).
STROKES = [
    "M22 8.5H10.5a4 4 0 0 0-4 4V20a4 4 0 0 0 4 4h5a4 4 0 0 1 4 4v7.5a4 4 0 0 1-4 4H4",
    "M15.5 24H44",
]
FILL = "M25.4 42 37.6 6h4.8l12.2 36h-5.3L40 14.5 30.7 42z"
KAPPA = 4 * (math.sqrt(2) - 1) / 3  # cubic Bezier constant for a quarter circle


def _quarter_arc(p0, p1, r, sweep):
    """Cubic Bezier control points for a 90-degree SVG arc (y-down coordinates)."""
    for c in ((p0[0], p1[1]), (p1[0], p0[1])):
        v0 = (p0[0] - c[0], p0[1] - c[1])
        v1 = (p1[0] - c[0], p1[1] - c[1])
        cross = v0[0] * v1[1] - v0[1] * v1[0]
        if (cross > 0) == bool(sweep):
            sign = 1 if sweep else -1
            t0 = (-v0[1] * sign / r, v0[0] * sign / r)
            t1 = (-v1[1] * sign / r, v1[0] * sign / r)
            k = KAPPA * r
            return (p0[0] + k * t0[0], p0[1] + k * t0[1]), (p1[0] - k * t1[0], p1[1] - k * t1[1])
    raise ValueError("not a quarter arc")


def svg_path(d: str, height: float = 48) -> MplPath:
    """Parse the small SVG path subset used by the monogram (M L H V A Z, abs and rel)."""
    tokens = re.findall(r"[MLHVAZmlhvaz]|-?\d*\.?\d+", d)
    verts, codes = [], []
    x = y = 0.0
    start = (0.0, 0.0)
    cmd = None
    i = 0

    def read(pos, n):
        return [float(t) for t in tokens[pos : pos + n]]

    def add(point, code):
        verts.append((point[0], height - point[1]))
        codes.append(code)

    while i < len(tokens):
        if re.match(r"[A-Za-z]", tokens[i]):
            cmd = tokens[i]
            i += 1
            if cmd in "Zz":
                add(start, MplPath.CLOSEPOLY)
                x, y = start
                continue
        rel = cmd.islower()
        c = cmd.upper()
        if c in "ML":
            dx, dy = read(i, 2)
            i += 2
            x, y = (x + dx, y + dy) if rel else (dx, dy)
            if c == "M" and (not codes or codes[-1] == MplPath.CLOSEPOLY or cmd == "M"):
                add((x, y), MplPath.MOVETO)
                start = (x, y)
                cmd = "l" if rel else "L"  # implicit lineto after moveto
            else:
                add((x, y), MplPath.LINETO)
        elif c == "H":
            (v,) = read(i, 1)
            i += 1
            x = x + v if rel else v
            add((x, y), MplPath.LINETO)
        elif c == "V":
            (v,) = read(i, 1)
            i += 1
            y = y + v if rel else v
            add((x, y), MplPath.LINETO)
        elif c == "A":
            r, _, _, _, sweep, ex, ey = read(i, 7)
            i += 7
            end = (x + ex, y + ey) if rel else (ex, ey)
            c1, c2 = _quarter_arc((x, y), end, r, sweep)
            for p in (c1, c2, end):
                add(p, MplPath.CURVE4)
            x, y = end
        else:
            raise ValueError(f"unsupported command {cmd}")
    return MplPath(verts, codes)


def draw_logo(fig, left_px, top_px, mono_h_px, color, rule_color, word_size_pt):
    """Horizontal logo: monogram | hairline | Stephany Alves (serif)."""
    w_px, h_px = fig.get_size_inches() * fig.dpi
    mono_w_px = mono_h_px * 58 / 48
    ax = fig.add_axes(
        (left_px / w_px, 1 - (top_px + mono_h_px) / h_px, mono_w_px / w_px, mono_h_px / h_px)
    )
    ax.set_xlim(0, 58)
    ax.set_ylim(0, 48)
    ax.axis("off")
    px_per_unit = mono_h_px / 48
    lw_pt = 5 * px_per_unit * 72 / fig.dpi
    for d in STROKES:
        stroke = PathPatch(svg_path(d), fill=False, edgecolor=color, lw=lw_pt)
        stroke.set_joinstyle("miter")
        stroke.set_capstyle("butt")
        ax.add_patch(stroke)
    ax.add_patch(PathPatch(svg_path(FILL), facecolor=color, edgecolor="none"))
    gap = mono_h_px * 0.4
    rule_x = left_px + mono_w_px + gap
    rule = Rectangle(
        (rule_x / w_px, 1 - (top_px + mono_h_px) / h_px),
        1 / w_px,
        mono_h_px / h_px,
        transform=fig.transFigure,
        color=rule_color,
        lw=0,
    )
    fig.add_artist(rule)
    fig.text(
        (rule_x + gap) / w_px,
        1 - (top_px + mono_h_px / 2) / h_px,
        "Stephany Alves",
        fontfamily=SERIF,
        fontsize=word_size_pt,
        color=color,
        va="center",
    )


def machine_b_chart() -> tuple[pd.DataFrame, dict]:
    data = pd.read_csv(DATA, dtype={"shift": str})
    b = data[data["machine"] == "B"]
    days = b.drop_duplicates("subgroup").sort_values("subgroup")["day"].reset_index(drop=True)
    return chart_table(b, baseline=days <= 5)


def banner(width: int, height: int, path: Path) -> Path:
    dpi = 100
    fig = plt.figure(figsize=(width / dpi, height / dpi), dpi=dpi, facecolor=FOREST_900)
    s = height / 640  # scale against the 1280 x 640 layout

    def px(x, y):  # top-left pixel coordinates -> figure fraction
        return x / width, 1 - y / height

    def text(x, y, value, **kw):  # one line of text, top-left anchored by default
        kw.setdefault("va", "top")
        fig.text(*px(x * s, y * s), value, **kw)

    def box(x, y, w, h, **kw):  # rectangle in top-left pixel coordinates
        corner = px(x * s, (y + h) * s)
        fig.add_artist(
            Rectangle(corner, w * s / width, h * s / height, transform=fig.transFigure, lw=0, **kw)
        )

    # Structure device: hairline grid every 64 px at about 6% ivory
    step = max(1, round(64 * s))
    for gx in range(0, width + 1, step):
        fig.add_artist(Rectangle((gx / width, 0), 1 / width, 1, transform=fig.transFigure,
                                 color=IVORY, alpha=0.06, lw=0))  # fmt: skip
    for gy in range(0, height + 1, step):
        fig.add_artist(Rectangle((0, gy / height), 1, 1 / height, transform=fig.transFigure,
                                 color=IVORY, alpha=0.06, lw=0))  # fmt: skip

    margin = 72
    draw_logo(fig, margin * s, 64 * s, 38 * s, IVORY, "#7A8A84", 26 * s)

    text(margin, 200, "SIGNAL & STRUCTURE · QUALITY ENGINEERING", fontfamily=MONO,
         fontsize=11.5 * s, fontweight="medium", color=SAGE_300)  # fmt: skip
    for k, line in enumerate(["Field failure intelligence", "and crimping SPC"]):
        text(margin, 232 + 50 * k, line, fontfamily=SANS, fontsize=34 * s,
             fontweight="medium", color=IVORY)  # fmt: skip
    subtitle = [
        "From NHTSA and FAA field data to a crimping",
        "process that can be released: SPC, capability,",
        "Gage R&R, 8D and AIAG-VDA PFMEA.",
    ]
    for k, line in enumerate(subtitle):
        text(margin, 352 + 25 * k, line, fontfamily=SANS, fontsize=14 * s, color=SAGE_300)

    # Focal module (apricot, one per view): the headline result
    box(margin, 470, 360, 72, color=APRICOT_200)
    text(margin + 18, 488, "CPK, CRIMP HEIGHT", fontfamily=MONO, fontsize=9.5 * s,
         fontweight="medium", color=NEAR_BLACK)  # fmt: skip
    text(margin + 18, 506, "1.30 → 1.61 after special causes", fontfamily=SANS,
         fontsize=15 * s, fontweight="medium", color=NEAR_BLACK)  # fmt: skip

    # Real X-bar chart of machine B (simulated data), drawn in ivory on the dark ground
    table, lim = machine_b_chart()
    ax = fig.add_axes((740 / 1280, 170 / 640, 468 / 1280, 300 / 640))
    ax.set_facecolor("none")
    ax.axis("off")
    x, y = table["subgroup"], table["mean"]
    ax.axhline(lim["xbar_center"], color=SAGE_500, lw=1 * s)
    for k in ("xbar_ucl", "xbar_lcl"):
        ax.axhline(lim[k], color=SAGE_500, lw=1 * s, ls=(0, (4, 3)))
    ax.plot(x, y, color=IVORY, lw=1.1 * s, alpha=0.9)
    hit = table["xbar_rules"] != ""
    ax.scatter(x[hit], y[hit], marker="s", s=14 * s * s, color=SIGNAL_500, lw=0, zorder=3)
    ax.text(0, 1.06, "MACHINE B · X-BAR CHART · SIMULATED DATA", transform=ax.transAxes,
            fontfamily=MONO, fontsize=9 * s, color=SAGE_300)  # fmt: skip
    ax.text(1, -0.1, "tool change → every later subgroup flagged", transform=ax.transAxes,
            ha="right", fontfamily=MONO, fontsize=9 * s, color=SIGNAL_500)  # fmt: skip

    links = "github.com/stephanyalves-eng/p2-field-failure-spc  ·  field-failure-spc.streamlit.app"
    fig.text(*px(width - margin * s, height - 36 * s), links, fontfamily=MONO,
             fontsize=9.5 * s, color=SAGE_500, ha="right", va="bottom")  # fmt: skip

    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=dpi, facecolor=FOREST_900)
    plt.close(fig)
    return path


def main() -> None:
    for w, h, name in ((1280, 640, "banner-github-1280x640.png"),
                       (1200, 627, "banner-linkedin-1200x627.png")):  # fmt: skip
        print("wrote", banner(w, h, OUT / name).relative_to(ROOT))


if __name__ == "__main__":
    main()

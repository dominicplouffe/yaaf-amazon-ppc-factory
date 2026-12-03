"""The audit's story as one page and as a presentation, from `deck` alone.

The crew writes the deck in the report: what the owner told us and what we did
with it, our read, then three chapters (business, media, opportunities) of
slides, each one claim, one exhibit and its takeaways, naming the claims its
numbers come from, then the plan and the questions for the owner. A report
written before the deck carries `story` instead, and still renders from it.
This module only lays them out, so neither page can say what the report does
not:

* **The one page** (`ppc-story.html`): an infographic read top to bottom in a
  minute.
* **The presentation** (`ppc-presentation.html`): one idea a slide, 16:9,
  printed one slide a page (print to PDF from any browser).

Both are one self-contained HTML file: no script, no font, image or style
fetched from anywhere. Every size is in container units, so the layout scales
to the window without a script. Until a review passes, both say draft.
"""

from __future__ import annotations

import base64
import html
import re
from pathlib import Path

from amazon_ppc.contract import CHAPTER_TITLES, CHAPTERS, SLOTS, owner_worry


# ── tokens ──────────────────────────────────────────────────────────────────────

TOKENS = """
:root{--ink:#17121F;--ink-2:#4F4860;--ink-3:#8B8498;--paper:#FCF9F4;--card:#FFFFFF;
--line:#EAE3DA;--axis:#CFC6BA;--navy:#22103A;--navy-3:#3A1D5E;--blue:#6D3A9C;
--blue-l:#C9B4E0;--pink:#C8256F;--pink-l:#F4B6D2;--wash:#F1EAF8;--bad:#D4432F;
--bad-ink:#A32E1E;--bad-bg:#FBE7E2;--good:#17935B;--good-ink:#0B6B40;--good-bg:#E2F4EA;
--warn-ink:#8a5d00;--warn-bg:#FEF4DC;--sand:#E7A8CB;
--serif:"Instrument Serif","Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif;
--sans:"Manrope",system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:var(--sans);color:var(--ink);-webkit-font-smoothing:antialiased}
svg text{font-family:var(--sans)}
em{font-style:normal;color:#F59AC4}
"""
TONE = {"bad": "var(--bad)", "good": "var(--good)", "base": "var(--blue)",
        "muted": "var(--blue-l)", "dark": "var(--navy-3)"}


def _fonts() -> str:
    """The two typefaces, inside the page: nothing is fetched. Both are under
    the SIL Open Font License (their licences sit beside them)."""
    here = Path(__file__).parent / "fonts"
    out = []
    for family, name, weight, style in (
            ("Instrument Serif", "instrument-serif-latin-400-normal", "400", "normal"),
            ("Instrument Serif", "instrument-serif-latin-400-italic", "400", "italic"),
            ("Manrope", "manrope-latin-wght-normal", "200 800", "normal")):
        try:
            data = base64.b64encode((here / f"{name}.woff2").read_bytes()).decode("ascii")
        except OSError:
            continue  # the page falls back to the system's serif and sans
        out.append(f'@font-face{{font-family:"{family}";font-style:{style};'
                   f'font-weight:{weight};font-display:block;'
                   f'src:url(data:font/woff2;base64,{data}) format("woff2")}}')
    return "".join(out)


#: A second style block, so nothing that rewrites the page's sizes ever reads
#: the font's bytes.
FONTS = f"<style>{_fonts()}</style>"
ICONS = {
    "lamp": '<path d="M8 3h8l3.5 8h-15z"/><path d="M12 11v7"/><path d="M8 21h8"/><path d="M12 18v3"/>',
    "swap": '<path d="M7 4 3 8l4 4"/><path d="M3 8h14"/><path d="m17 20 4-4-4-4"/><path d="M21 16H7"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.2" fill="currentColor"/>',
    "check": '<path d="m5 12.5 4.5 4.5L19.5 7"/>',
    "cut": '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M20 4 8.1 15.9"/><path d="M14.5 14.5 20 20"/><path d="M8.1 8.1 12 12"/>',
    "flask": '<path d="M9 3h6"/><path d="M10 3v6L4.6 18.4A2 2 0 0 0 6.3 21.5h11.4a2 2 0 0 0 1.7-3.1L14 9V3"/><path d="M7.5 15h9"/>',
    "flag": '<path d="M5 21V4"/><path d="M5 4h11l-2.5 4L16 12H5"/>',
    "question": '<circle cx="12" cy="12" r="9"/><path d="M9.2 9.2a2.9 2.9 0 0 1 5.6 1c0 1.9-2.8 2.6-2.8 2.6"/><path d="M12 17h.01"/>',
    "box": '<path d="M3 7.5 12 3l9 4.5-9 4.5z"/><path d="M3 7.5v9L12 21l9-4.5v-9"/><path d="M12 12v9"/>',
    "down": '<path d="m3 7 6 6 4-4 8 8"/><path d="M21 11v6h-6"/>',
    "up": '<path d="m3 17 6-6 4 4 8-8"/><path d="M21 13V7h-6"/>',
    "coin": '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6"/><path d="M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
    "shield": '<path d="M12 3 4 6v6c0 4.5 3.4 8 8 9 4.6-1 8-4.5 8-9V6z"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
    "tag": '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8" r="1.3" fill="currentColor"/>',
    "star": '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',
    "doc": '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/><path d="M9 12h6M9 16h6"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "alert": '<path d="M12 3 2 20h20z"/><path d="M12 9v5"/><path d="M12 17h.01"/>',
    "arrow": '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
}
STEP_ICONS = ("cut", "flask", "flag")


def _e(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _px(css: str) -> str:
    """Write sizes as `48u` and get a multiple of `--k`, one design pixel: the
    page sets it from its own width, and enlarges it when it is narrow."""
    return re.sub(r"(?<![\w#.-])(-?\d+(?:\.\d+)?)u\b",
                  lambda m: f"calc({m.group(1)}*var(--k))", css)


def _units(css: str, base: float) -> str:
    """Write sizes as `48u` (pixels at the design width) and get container
    units, so the page scales with its frame and needs no script. `base` is
    the design width over 100: one cqw is that many pixels."""
    return re.sub(r"(?<![\w#.-])(-?\d+(?:\.\d+)?)u\b",
                  lambda m: f"{float(m.group(1)) / base:.4g}cqw", css)


def icon(name: str | None, cls: str = "ic") -> str:
    path = ICONS.get(name or "", ICONS["check"])
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" '
            f'aria-hidden="true">{path}</svg>')


def _pattern(pid: str) -> str:
    """Soft light on the dark panels."""
    return (f'<svg class="bg" aria-hidden="true" preserveAspectRatio="none" viewBox="0 0 100 100">'
            f'<defs><radialGradient id="{pid}a"><stop offset="0" stop-color="#C8256F" '
            f'stop-opacity=".55"/><stop offset="1" stop-color="#C8256F" stop-opacity="0"/>'
            f'</radialGradient><radialGradient id="{pid}b"><stop offset="0" stop-color="#8E63C7" '
            f'stop-opacity=".6"/><stop offset="1" stop-color="#8E63C7" stop-opacity="0"/>'
            f'</radialGradient></defs><ellipse cx="88" cy="8" rx="46" ry="60" fill="url(#{pid}b)"/>'
            f'<ellipse cx="6" cy="100" rx="40" ry="55" fill="url(#{pid}a)"/></svg>')


# ── charts: static SVG, direct labels, thin marks ───────────────────────────────


def _bar(x, y, w, h, fill, title, up=False):
    """A bar square at its baseline and rounded at its data end."""
    w, h = max(w, 0.5), max(h, 0.5)
    if up:
        r = min(4, w / 2, h)
        d = (f"M{x:.1f},{y + h:.1f}v-{h - r:.1f}a{r},{r} 0 0 1 {r},-{r}h{w - 2 * r:.1f}"
             f"a{r},{r} 0 0 1 {r},{r}v{h - r:.1f}z")
    else:
        r = min(4, w, h / 2)
        d = (f"M{x:.1f},{y:.1f}h{w - r:.1f}a{r},{r} 0 0 1 {r},{r}v{h - 2 * r:.1f}"
             f"a{r},{r} 0 0 1 -{r},{r}h-{w - r:.1f}z")
    return f'<path d="{d}" fill="{fill}"><title>{_e(title)}</title></path>'


def _shown(row, unit: str = "") -> str:
    if row.get("shown"):
        return row["shown"]
    v = f"{row['value']:,.0f}" if abs(row["value"]) >= 1000 else f"{row['value']:g}"
    return f"${v}" if unit == "$" else f"{v}{unit}"


def bars(chart: dict, width: int = 740) -> str:
    rows, unit = chart["rows"], chart.get("unit") or ""
    longest = max(len(r["label"]) for r in rows)
    label_w = min(360, max(150, 30 + longest * 12.5))
    bar_h, gap, pad_r = (30, 40, 130) if len(rows) > 3 else (40, 48, 130)
    vmax = max(r["value"] for r in rows) or 1
    has_note = any(r.get("note") for r in rows)
    row_h = bar_h + gap + (14 if has_note else 0)
    h = row_h * len(rows) - gap + 16
    out = [f'<svg viewBox="0 0 {width} {h}" width="100%" role="img" aria-label="{_e(chart["title"])}">',
           f'<line x1="{label_w}" y1="0" x2="{label_w}" y2="{h}" stroke="var(--axis)"/>']
    for i, r in enumerate(rows):
        y = i * row_h + 8
        bw = (width - label_w - pad_r) * r["value"] / vmax
        ty = y + bar_h / 2 + (0 if r.get("note") else 8)
        out.append(f'<text x="{label_w - 20}" y="{ty}" text-anchor="end" '
                   f'font-size="23" font-weight="600" fill="var(--ink)">{_e(r["label"])}</text>')
        if r.get("note"):
            out.append(f'<text x="{label_w - 20}" y="{ty + 24}" text-anchor="end" '
                       f'font-size="17" fill="var(--ink-3)">{_e(r["note"])}</text>')
        out.append(_bar(label_w + 1, y, bw, bar_h, TONE[r.get("tone", "base")],
                        f"{r['label']}: {_shown(r, unit)}"))
        out.append(f'<text x="{label_w + bw + 14}" y="{y + bar_h / 2 + 10}" font-size="28" '
                   f'font-weight="700" fill="var(--ink)">{_e(_shown(r, unit))}</text>')
    return "".join(out) + "</svg>"


def split(chart: dict, width: int = 740) -> str:
    parts, unit = chart["rows"], chart.get("unit") or ""
    total = sum(p["value"] for p in parts) or 1
    bar_h, big, small = 44, 40, 20
    h = bar_h + big + small + 52
    out = [f'<svg viewBox="0 0 {width} {h}" width="100%" role="img" aria-label="{_e(chart["title"])}">']
    x, n = 0.0, len(parts)
    for i, p in enumerate(parts):
        w = max(width * p["value"] / total - (3 if i < n - 1 else 0), 1)
        fill = TONE[p.get("tone", "base" if i == 0 else "muted")]
        out.append(f'<rect x="{x:.1f}" y="0" width="{w:.1f}" height="{bar_h}" rx="5" '
                   f'fill="{fill}"><title>{_e(p["label"])}: '
                   f'{_e(_shown(p, unit))}</title></rect>')
        anchor, tx = ("start", x) if i == 0 else ("end", x + w) if i == n - 1 \
            else ("middle", x + w / 2)
        dot = tx + (7 if anchor == "start" else -7 if anchor == "end" else 0)
        out.append(f'<text x="{tx:.1f}" y="{bar_h + big + 12}" text-anchor="{anchor}" '
                   f'font-size="{big}" font-weight="700" fill="var(--ink)">'
                   f'{_e(_shown(p, unit))}</text>')
        lx = tx + (22 if anchor == "start" else -22 if anchor == "end" else 0)
        out.append(f'<text x="{lx:.1f}" y="{bar_h + big + small + 26}" text-anchor="{anchor}" '
                   f'font-size="{small}" font-weight="500" fill="var(--ink-2)">'
                   f'{_e(p["label"])}</text>')
        if anchor != "middle":
            out.append(f'<circle cx="{dot:.1f}" cy="{bar_h + big + small + 19}" r="7" '
                       f'fill="{fill}"/>')
        x += w + 3
    return "".join(out) + "</svg>"


def scale(chart: dict, width: int = 820) -> str:
    """Percent on one line: the zone under the line pays, the zone over it does
    not; each point sits where it lands."""
    rows, line = chart["rows"], chart["line"]
    top = max([line["value"], *(r["value"] for r in rows)])
    vmax = max(10, int(-(-top * 1.15 // 10) * 10))
    pad, ty, h = 24, 130, 276
    pw = width - 2 * pad
    X = lambda v: pad + pw * min(v, vmax) / vmax  # noqa: E731
    be = line["value"]
    out = [f'<svg viewBox="0 0 {width} {h}" width="100%" role="img" aria-label="{_e(chart["title"])}">',
           f'<rect x="{pad}" y="{ty - 9}" width="{X(be) - pad - 1.5:.1f}" height="18" rx="9" fill="var(--good-bg)"/>',
           f'<rect x="{X(be) + 1.5:.1f}" y="{ty - 9}" width="{X(vmax) - X(be) - 1.5:.1f}" height="18" rx="9" fill="var(--bad-bg)"/>']
    below = [r["value"] for i, r in enumerate(rows) if i % 2 == 0]
    for v in range(0, vmax + 1, 10 if vmax <= 100 else 20):
        if any(abs(v - b) < vmax * 0.045 for b in below):
            continue
        out.append(f'<text x="{X(v):.1f}" y="{ty + 38}" text-anchor="middle" font-size="16" '
                   f'fill="var(--ink-3)">{v}%</text>')
    out.append(f'<line x1="{X(be):.1f}" y1="{ty - 44}" x2="{X(be):.1f}" y2="{ty + 20}" '
               f'stroke="var(--ink)" stroke-width="2"/>')
    right = X(be) < width * 0.72
    out.append(f'<text x="{X(be) + (10 if right else -10):.1f}" y="{ty - 28}" font-size="17" '
               f'font-weight="700" text-anchor="{"start" if right else "end"}" '
               f'fill="var(--ink)">{_e(line["label"])}</text>')
    # The first point and every other one below the line, the rest above, so
    # neighbours never print over each other.
    for i, r in enumerate(rows):
        x = X(r["value"])
        fill = TONE[r["tone"]] if r.get("tone") in TONE else \
            "var(--good)" if r["value"] <= be else "var(--bad)"
        shown = _shown(r, "%")
        anchor = "start" if x < 110 else "end" if x > width - 110 else "middle"
        out.append(f'<circle cx="{x:.1f}" cy="{ty}" r="12" fill="{fill}" stroke="#fff" '
                   f'stroke-width="3"><title>{_e(r["label"])}: {_e(shown)}</title></circle>')
        if i % 2 == 0:
            out.append(f'<line x1="{x:.1f}" y1="{ty + 16}" x2="{x:.1f}" y2="{ty + 60}" stroke="var(--axis)" stroke-width="1.5"/>'
                       f'<text x="{x:.1f}" y="{ty + 94}" text-anchor="{anchor}" font-size="30" font-weight="700" fill="var(--ink)">{_e(shown)}</text>'
                       f'<text x="{x:.1f}" y="{ty + 120}" text-anchor="{anchor}" font-size="18" font-weight="500" fill="var(--ink-2)">{_e(r["label"])}</text>')
        else:
            out.append(f'<text x="{x:.1f}" y="32" text-anchor="{anchor}" font-size="30" font-weight="700" fill="var(--ink)">{_e(shown)}</text>'
                       f'<text x="{x:.1f}" y="58" text-anchor="{anchor}" font-size="18" font-weight="500" fill="var(--ink-2)">{_e(r["label"])}</text>'
                       f'<line x1="{x:.1f}" y1="68" x2="{x:.1f}" y2="{ty - 16}" stroke="var(--axis)" stroke-width="1.5"/>')
    return "".join(out) + "</svg>"


def trend(chart: dict, width: int = 1000) -> str:
    """A run of values over time as columns, oldest first, the first and last
    and the highest labelled; nothing interpolated."""
    pts = chart["points"]
    unit = chart.get("unit", "")
    vmax = max(p["value"] for p in pts) or 1
    pad_l, pad_t, h_plot, h = 10, 46, 230, 316
    n = len(pts)
    slot = (width - 2 * pad_l) / n
    bw = min(max(slot * 0.6, 2), 44)

    def fmt(v):
        if unit == "%":
            return f"{v:.0f}%"
        if unit == "$":
            return f"${v / 1e6:.2f}M" if v >= 1e6 else f"${v / 1e3:.0f}k" if v >= 1e4 \
                else f"${v:,.0f}"
        return f"{v:,.0f}" if v >= 100 else f"{v:g}"

    top_i = max(range(n), key=lambda i: pts[i]["value"])
    show = {0, n - 1, top_i}
    step = max(1, -(-n // 9))
    out = [f'<svg viewBox="0 0 {width} {h}" width="100%" role="img" aria-label="{_e(chart["title"])}">']
    for frac in (0.5, 1.0):
        gy = pad_t + h_plot * (1 - frac)
        out.append(f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{width - pad_l}" y2="{gy:.1f}" '
                   'stroke="var(--line)"/>')
    out.append(f'<line x1="{pad_l}" y1="{pad_t + h_plot}" x2="{width - pad_l}" '
               f'y2="{pad_t + h_plot}" stroke="var(--axis)"/>')
    for i, p in enumerate(pts):
        x = pad_l + i * slot + (slot - bw) / 2
        bh = h_plot * p["value"] / vmax
        tone = TONE[p["tone"]] if p.get("tone") in TONE else \
            TONE["base"] if i in show else TONE["muted"]
        out.append(_bar(x, pad_t + h_plot - bh, bw, max(bh, 0.5), tone,
                        f"{p['label']}: {fmt(p['value'])}", up=True))
        if i in show:
            anchor = "start" if i == 0 and slot < 90 else \
                "end" if i == n - 1 and slot < 90 else "middle"
            lx = x if anchor == "start" else x + bw if anchor == "end" else x + bw / 2
            out.append(f'<text x="{lx:.1f}" y="{pad_t + h_plot - bh - 12:.1f}" '
                       f'text-anchor="{anchor}" font-size="22" font-weight="700" '
                       f'fill="var(--ink)">{_e(fmt(p["value"]))}</text>')
        if i % step == 0 or i == n - 1:
            if i == n - 1 and (n - 1) % step and (n - 1) % step < 2 and n > 9:
                continue
            out.append(f'<text x="{x + bw / 2:.1f}" y="{pad_t + h_plot + 30}" text-anchor="middle" '
                       f'font-size="17" fill="var(--ink-2)">{_e(p["label"])}</text>')
    return "".join(out) + "</svg>"


def table(spec: dict) -> str:
    hl = spec.get("highlight")
    head = "".join(f"<th>{_e(c)}</th>" for c in spec["columns"])
    rows = "".join(
        f'<tr{" class=hl" if i == hl else ""}>' + "".join(f"<td>{_e(c)}</td>" for c in r)
        + "</tr>" for i, r in enumerate(spec["rows"]))
    return f'<table class="tbl"><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>'


def kpis(spec: dict) -> str:
    items = spec["items"]
    return (f'<div class="kgrid" style="--n:{len(items)}">'
            + "".join(_number(n) for n in items) + "</div>")


def chart(spec: dict | None) -> str:
    if not isinstance(spec, dict):
        return ""
    draw = {"bars": bars, "split": split, "scale": scale, "trend": trend, "table": table,
            "kpis": kpis}[spec["kind"]]
    return (f'<div class="chart k-{spec["kind"]}"><h3>{_e(spec["title"])}</h3>{draw(spec)}'
            '</div>')


# ── shared pieces ───────────────────────────────────────────────────────────────


def _headline(story: dict) -> str:
    text, accent = _e(story["headline"]), story.get("accent")
    if accent:
        a = _e(accent)
        text = text.replace(a, f"<em>{a}</em>", 1)
    return text


def _when(report: dict) -> str:
    w = report.get("window") or {}
    return f"{_e(w.get('start'))} to {_e(w.get('end'))}"


def _delta(n: dict) -> str:
    kind = {True: "good", False: "bad"}.get(n.get("better"), "flat")
    return f'<span class="delta {kind}">{_e(n.get("change") or "")}</span>' if n.get("change") else ""


def _number(n: dict) -> str:
    was = f'<span class="was">was {_e(n["was"])}</span>' if n.get("was") else ""
    note = f'<div class="knote">{_e(n["note"])}</div>' if n.get("note") else ""
    foot = f'<div class="kf">{_delta(n)}{was}</div>' if (n.get("change") or was) else ""
    return (f'<div class="kpi"><div class="l">{_e(n["label"])}</div>'
            f'<div class="v">{_e(n["now"])}</div>{foot}{note}</div>')


def _big(part: dict, tone: str = "bad") -> str:
    if not part.get("big"):
        return ""
    text = f'<div class="t">{_e(part.get("big_text") or "")}</div>' if part.get("big_text") else ""
    return f'<div class="callout"><div class="big {tone}">{_e(part["big"])}</div>{text}</div>'


DRAFT = "Draft — not yet reviewed. Every number here is provisional."


# ── the one page ────────────────────────────────────────────────────────────────

PAGE_CSS = TOKENS + """
body{background:var(--paper)}
.ig{width:min(100%,1200px);margin:0 auto;container-type:inline-size;background:var(--paper)}
.ig *{--k:calc(100cqw/1200)}
.stripe{height:10u;background:repeating-linear-gradient(90deg,var(--sand) 0 22u,#8C6B44 22u 30u,var(--bad) 30u 40u,var(--sand) 40u 62u,#F1E6D3 62u 70u)}
.draft{background:var(--warn-bg);color:var(--warn-ink);font-weight:700;font-size:16u;padding:14u 72u}
.hero{position:relative;background:var(--navy);color:#fff;padding:60u 72u 150u;overflow:hidden}
svg.bg{position:absolute;inset:0;width:100%;height:100%}
.hero .in{position:relative}
.row{display:flex;justify-content:space-between;align-items:baseline;gap:20u}
.eyebrow{font-size:14u;letter-spacing:.16em;text-transform:uppercase;font-weight:700;color:var(--sand)}
.when{font-size:15u;color:#9FB0C8}
.hero h1{font-size:72u;line-height:1.03;font-weight:800;letter-spacing:-.025em;margin:24u 0 20u;max-width:960u}
.hero p{font-size:25u;line-height:1.4;color:#C9D3E2;max-width:860u}
.kpis{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:16u;margin:-104u 72u 0;position:relative}
.kpi{background:var(--card);border-radius:18u;padding:24u;box-shadow:0 12u 32u -12u rgba(14,26,43,.25)}
.kpi .l{font-size:14u;font-weight:700;color:var(--ink-2);text-transform:uppercase;letter-spacing:.08em}
.kpi .v{font-size:42u;font-weight:800;letter-spacing:-.02em;margin:10u 0 8u}
.delta{display:inline-block;font-size:15u;font-weight:700;padding:5u 11u;border-radius:999u}
.delta.bad{background:var(--bad-bg);color:var(--bad-ink)}.delta.good{background:var(--good-bg);color:var(--good-ink)}
.delta.flat{background:#EEF2F7;color:var(--ink-2)}
.was{font-size:14u;color:var(--ink-3);margin-top:10u}
.kf{display:flex;align-items:center;gap:10u;flex-wrap:wrap}.kf .was{margin-top:0}
section{padding:72u 72u 0}
.sh{display:flex;align-items:center;gap:18u}
.sh .n{flex:none;width:36u;height:36u;border-radius:50%;background:var(--ink);color:#fff;font-size:15u;font-weight:800;display:flex;align-items:center;justify-content:center}
h2{font-size:42u;line-height:1.1;font-weight:800;letter-spacing:-.02em}
.sub{font-size:20u;line-height:1.45;color:var(--ink-2);margin:10u 0 28u 54u;max-width:900u}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:20u}
.card{background:var(--card);border:1px solid var(--line);border-radius:20u;padding:30u 32u}
.chart h3{font-size:14u;text-transform:uppercase;letter-spacing:.1em;color:var(--ink-2);font-weight:700;margin-bottom:22u}
.note{display:inline-flex;gap:10u;align-items:center;background:var(--paper);border-radius:12u;padding:12u 16u;font-size:17u;margin-top:20u}
.callout{display:flex;gap:26u;align-items:center;margin-top:22u}
.callout .big{font-size:60u;font-weight:800;letter-spacing:-.03em;line-height:1}
.callout .t{font-size:19u;line-height:1.45;color:var(--ink-2)}
.big.bad{color:var(--bad)}.big.good{color:var(--good-ink)}.big.warn{color:var(--warn-ink)}
.ic{width:24u;height:24u;flex:none}
.leaks{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:18u}
.leak{background:var(--card);border:1px solid var(--line);border-top:6u solid var(--bad);border-radius:20u;padding:28u}
.leak .iw{width:52u;height:52u;border-radius:14u;background:var(--bad-bg);color:var(--bad);display:flex;align-items:center;justify-content:center}
.leak .iw .ic{width:28u;height:28u}
.leak .k{font-size:14u;font-weight:700;text-transform:uppercase;letter-spacing:.1em;color:var(--ink-2);margin:20u 0 6u}
.leak .big{font-size:50u;font-weight:800;letter-spacing:-.03em;line-height:1.05}
.leak .big small{font-size:21u;color:var(--ink-2);letter-spacing:0}
.leak p{font-size:18u;line-height:1.45;color:var(--ink-2);margin-top:12u}
.leak .cost{margin-top:18u;padding-top:14u;border-top:1px solid var(--line);font-size:16u;color:var(--bad-ink);font-weight:700}
.qa{display:grid;grid-template-columns:400u 1fr;gap:20u}
.q{position:relative;overflow:hidden;background:var(--navy);color:#fff;border-radius:20u;padding:32u}
.q .in{position:relative}
.q .k{font-size:14u;letter-spacing:.14em;text-transform:uppercase;color:var(--sand);font-weight:700}
.q .said{font-size:24u;line-height:1.3;margin:14u 0 24u;color:#C9D3E2}
.q .ans{font-size:42u;font-weight:800;line-height:1.08;letter-spacing:-.02em}
.q .why{font-size:18u;line-height:1.5;color:#C9D3E2;margin-top:16u}
.keep{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:16u}
.k1{background:var(--card);border:1px solid var(--line);border-radius:18u;padding:24u}
.k1 .iw{width:44u;height:44u;border-radius:50%;background:var(--good-bg);color:var(--good-ink);display:flex;align-items:center;justify-content:center}
.k1 .v{font-size:32u;font-weight:800;letter-spacing:-.02em;margin:16u 0 6u}
.k1 p{font-size:16u;line-height:1.45;color:var(--ink-2)}
.plan{display:grid;grid-template-columns:repeat(3,1fr)}
.step{position:relative;padding-right:22u}
.step .dot{position:relative;z-index:1;width:64u;height:64u;border-radius:50%;background:var(--ink);color:#fff;display:flex;align-items:center;justify-content:center}
.step .dot .ic{width:28u;height:28u}
.step .line{position:absolute;top:31u;left:64u;right:0;height:2u;background:var(--axis)}
.step .w{font-size:14u;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:var(--blue);margin:22u 0 6u}
.step h4{font-size:25u;font-weight:800;margin-bottom:10u}
.step p{font-size:18u;line-height:1.5;color:var(--ink-2)}
.step ul{list-style:none;margin-top:12u}
.step li{font-size:16u;padding:5u 0;display:flex;gap:10u;align-items:center}
.step li .ic{width:18u;height:18u;color:var(--good-ink)}
.calls{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:20u;margin-top:32u}
.calls .s{border-radius:20u;padding:26u 28u;display:flex;gap:20u;align-items:center}
.calls .s.good{background:var(--good-bg)}.calls .s.warn{background:var(--warn-bg)}
.calls .iw{width:54u;height:54u;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center;flex:none}
.calls .good .iw{color:var(--good-ink)}.calls .warn .iw{color:var(--warn-ink)}
.calls .big{font-size:44u;font-weight:800;letter-spacing:-.03em;line-height:1}
.calls .t{font-size:17u;line-height:1.45;margin-top:6u}
.asks{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:16u}
.ask{background:var(--card);border:1.5u dashed var(--axis);border-radius:18u;padding:24u}
.ask .n{font-size:13u;font-weight:800;color:var(--blue);letter-spacing:.12em}
.ask h5{font-size:20u;line-height:1.3;font-weight:800;margin:8u 0 10u}
.ask p{font-size:16u;line-height:1.5;color:var(--ink-2)}
footer{margin-top:72u;padding:28u 72u 40u;border-top:1px solid var(--line);display:flex;justify-content:space-between;gap:30u;font-size:14u;color:var(--ink-3);line-height:1.6}
@media print{.ig{width:100%}}
@container (max-width:760px){
  .ig *{--k:calc(100cqw/560)}
  .hero{padding-bottom:40u}
  .kpis{grid-template-columns:1fr 1fr;margin-top:-20u}
  .leaks,.keep,.asks,.calls,.grid2,.plan{grid-template-columns:1fr}
  .qa{grid-template-columns:1fr!important}
  .row{flex-direction:column;gap:6u}
  .step{padding:0 0 28u}.step .line{display:none}
  footer{flex-direction:column}footer div{text-align:left!important}
}
"""


def _section(n, title, sub, body) -> str:
    sub = f'<p class="sub">{_e(sub)}</p>' if sub else '<div style="height:24px"></div>'
    return (f'<section><div class="sh"><span class="n">{_e(n)}</span><h2>{_e(title)}</h2></div>'
            f'{sub}{body}</section>')


def _point_body(p: dict) -> str:
    charts = [c for c in (p.get("chart"), p.get("chart2")) if c]
    note = f'<div class="note">{icon("alert")}<span>{_e(p["note"])}</span></div>' if p.get("note") else ""
    big = _big(p)
    if len(charts) == 2:
        return (f'<div class="grid2"><div class="card">{chart(charts[0])}{note}</div>'
                f'<div class="card">{chart(charts[1])}{big}</div></div>')
    inner = f'{chart(charts[0]) if charts else ""}{big}{note}'
    # A point with nothing to draw says its piece in its title and sub: an
    # empty card is a bug the owner sees.
    return f'<div class="card">{inner}</div>' if inner else ""


def _plan(steps: list[dict], cls: str = "plan") -> str:
    out = []
    for i, s in enumerate(steps):
        items = "".join(f"<li>{icon('check')}{_e(x)}</li>" for x in s.get("items") or [])
        line = '<div class="line"></div>' if i < len(steps) - 1 else ""
        out.append(f'<div class="step">{line}<div class="dot">{icon(STEP_ICONS[i % 3])}</div>'
                   f'<div class="w">{_e(s["when"])}</div><h4>{_e(s["title"])}</h4>'
                   f'<p>{_e(s["text"])}</p>{"<ul>" + items + "</ul>" if items else ""}</div>')
    return f'<div class="{cls}">{"".join(out)}</div>'


def _callouts(calls: list[dict]) -> str:
    if not calls:
        return ""
    return (f'<div class="calls" style="--n:{len(calls)}">' + "".join(
        f'<div class="s {_e(c.get("tone", "good"))}"><div class="iw">'
        f'{icon("coin" if c.get("tone", "good") == "good" else "alert")}</div><div>'
        f'<div class="big {_e(c.get("tone", "good"))}">{_e(c["big"])}</div>'
        f'<div class="t">{_e(c["text"])}</div></div></div>' for c in calls) + "</div>")


def _fallback(report: dict, reviewed: bool, what: str) -> str:
    headline = (report.get("answer") or {}).get("headline") or "Amazon advertising audit"
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1"><title>{_e(report.get("account"))} '
            f'{what}</title><style>{TOKENS}body{{background:var(--paper);padding:48px;'
            f'font-size:20px;line-height:1.5}}h1{{font-size:40px;margin-bottom:16px}}</style>'
            f'</head><body>{"" if reviewed else "<p><b>" + _e(DRAFT) + "</b></p>"}'
            f'<h1>{_e(headline)}</h1><p>This audit was written before the one-page story '
            'existed. The full report is in ppc-audit.md.</p></body></html>')


def _story_page(report: dict, reviewed: bool = False) -> str:
    story = report.get("story")
    if not isinstance(story, dict):
        return _fallback(report, reviewed, "story")
    acct = _e(report.get("account"))
    nums = story.get("numbers") or []
    body = [f'<div class="ig"><div class="stripe"></div>',
            "" if reviewed else f'<div class="draft">{_e(DRAFT)}</div>',
            f'<header class="hero">{_pattern("rug")}<div class="in"><div class="row">'
            f'<div class="eyebrow">Amazon ad audit · {acct}</div><div class="when">'
            f'{_when(report)} · {_e(report.get("marketplace"))}</div></div>'
            f'<h1>{_headline(story)}</h1><p>{_e(story["lede"])}</p></div></header>',
            f'<div class="kpis" style="--n:{len(nums)}">{"".join(map(_number, nums))}</div>']
    n = 0
    for p in story.get("points") or []:
        n += 1
        body.append(_section(n, p["title"], p["sub"], _point_body(p)))
    leaks = story.get("leaks") or []
    if leaks:
        n += 1
        cards = "".join(
            f'<div class="leak"><div class="iw">{icon(x.get("icon") or "alert")}</div>'
            f'<div class="k">{_e(x["name"])}</div><div class="big">{_e(x["big"])} '
            f'<small>{_e(x.get("unit") or "")}</small></div><p>{_e(x["text"])}</p>'
            + (f'<div class="cost">{_e(x["cost"])}</div>' if x.get("cost") else "") + "</div>"
            for x in leaks)
        body.append(_section(n, "Fix these first.", "Each one costs money every month.",
                             f'<div class="leaks" style="--n:{len(leaks)}">{cards}</div>'))
    worry, said = story.get("worry"), owner_worry(report)
    if isinstance(worry, dict) and said:
        n += 1
        right = f'<div class="card">{chart(worry.get("chart"))}</div>' if worry.get("chart") else ""
        body.append(_section(n, "Your question, answered.", None,
                             f'<div class="qa" style="{"" if right else "grid-template-columns:1fr"}">'
                             f'<div class="q">{_pattern("rug2")}<div class="in"><div class="k">You asked'
                             f'</div><div class="said">“{_e(said["said"])}”</div><div class="ans">'
                             f'{_e(worry["answer"])}</div><div class="why">{_e(worry["why"])}</div>'
                             f'</div></div>{right}</div>'))
    keep = story.get("keep") or []
    if keep:
        n += 1
        body.append(_section(n, "Keep doing this.", "Not everything needs a fix. Leave these alone.",
                             f'<div class="keep" style="--n:{len(keep)}">' + "".join(
                                 f'<div class="k1"><div class="iw">{icon(k.get("icon") or "check")}'
                                 f'</div><div class="v">{_e(k["big"])}</div><p>{_e(k["text"])}</p></div>'
                                 for k in keep) + "</div>"))
    n += 1
    body.append(_section(n, "The plan.", "Small, safe steps. Every change has a check date "
                         "and a rule to undo it.", _plan(story["plan"])
                         + _callouts(story.get("callouts") or [])))
    asks = story.get("asks") or []
    if asks:
        body.append(_section("?", f"We need {len(asks)} answer{'s' if len(asks) > 1 else ''} "
                             "from you.", "Each one turns a range into a firm number.",
                             f'<div class="asks" style="--n:{len(asks)}">' + "".join(
                                 f'<div class="ask"><div class="n">ANSWER {i}</div>'
                                 f'<h5>{_e(a["question"])}</h5><p>{_e(a["why"])}</p></div>'
                                 for i, a in enumerate(asks, 1)) + "</div>"))
    body.append(f'<footer><div>{_when(report)} · {_e(report.get("marketplace"))} · '
                f'{_e(report.get("account_type"))} account</div><div style="text-align:right">'
                f'Proof for every number is in the full report.<br>'
                f'{"Reviewed" if reviewed else "Draft · not yet reviewed"}</div></footer></div>')
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1"><title>{acct} ad audit</title>'
            f'<style>{_px(PAGE_CSS)}</style>{FONTS}</head><body>{"".join(body)}</body></html>')


# ── the presentation ────────────────────────────────────────────────────────────

DECK_CSS = TOKENS + """
html{scroll-snap-type:y mandatory;background:#0A1220}
body{padding:2vh 0}
.slide{position:relative;width:min(100vw,177.78vh);aspect-ratio:16/9;margin:0 auto 2vh;container-type:inline-size;background:var(--paper);overflow:hidden;scroll-snap-align:center}
.in{position:absolute;inset:0;padding:96u 120u 90u;display:flex;flex-direction:column}
.top,.foot{position:absolute;left:120u;right:120u;display:flex;justify-content:space-between;color:var(--ink-3)}
.top{top:44u;font-size:17u;font-weight:700;letter-spacing:.14em;text-transform:uppercase}
.top .sec{color:var(--blue)}
.foot{bottom:36u;font-size:16u}
.foot .d{color:var(--warn-ink);font-weight:700}
h1{font-size:80u;line-height:1.03;font-weight:800;letter-spacing:-.03em;margin-top:24u;max-width:1560u}
h1.m{font-size:64u}
.lede{font-size:30u;line-height:1.4;color:var(--ink-2);margin-top:20u;max-width:1400u}
.body{flex:1;display:flex;gap:44u;align-items:center;margin-top:26u;min-height:0}
.card{background:var(--card);border:1px solid var(--line);border-radius:28u;padding:44u 48u;flex:1}
.chart h3{font-size:18u;text-transform:uppercase;letter-spacing:.12em;color:var(--ink-2);font-weight:700;margin-bottom:26u}
.side{flex:.8}
.hero-n{font-size:150u;font-weight:800;letter-spacing:-.05em;line-height:.95}
.hero-n.bad{color:var(--bad)}.hero-n.good{color:var(--good-ink)}.hero-n.warn{color:var(--warn-ink)}
.side p{font-size:30u;line-height:1.4;color:var(--ink-2);margin-top:20u}
.side .s2{font-size:24u;color:var(--ink-3)}
.cover{background:var(--navy);color:#fff}
.cover svg.bg{position:absolute;inset:0;width:100%;height:100%}
.cover .in{justify-content:center}
.cover .eb{font-size:22u;letter-spacing:.18em;text-transform:uppercase;font-weight:700;color:var(--sand)}
.cover h1{font-size:136u;line-height:.98;margin-top:34u}
.cover .lede{color:#C9D3E2;font-size:34u;margin-top:36u}
.cover .meta{margin-top:64u;display:flex;gap:56u;font-size:22u;color:#9FB0C8}
.cover .meta b{display:block;color:#fff;font-size:28u;margin-top:6u}
.stripe{position:absolute;left:0;right:0;bottom:0;height:16u;background:repeating-linear-gradient(90deg,var(--sand) 0 34u,#8C6B44 34u 46u,var(--bad) 46u 60u,var(--sand) 60u 94u,#F1E6D3 94u 106u)}
.grid{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:28u;width:100%}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:28u;padding:44u 40u}
.kpi .l{font-size:20u;font-weight:700;color:var(--ink-2);text-transform:uppercase;letter-spacing:.1em}
.kpi .v{font-size:84u;font-weight:800;letter-spacing:-.03em;margin:18u 0;line-height:1}
.delta{display:inline-block;font-size:24u;font-weight:800;padding:8u 16u;border-radius:999u}
.delta.bad{background:var(--bad-bg);color:var(--bad-ink)}.delta.good{background:var(--good-bg);color:var(--good-ink)}
.delta.flat{background:#EEF2F7;color:var(--ink-2)}
.was{font-size:22u;color:var(--ink-3)}
.kf{display:flex;align-items:center;gap:14u;flex-wrap:wrap}
.callout{display:flex;gap:30u;align-items:center;margin-top:26u}
.callout .big{font-size:84u;font-weight:800;letter-spacing:-.03em;line-height:1}
.callout .t{font-size:26u;line-height:1.4;color:var(--ink-2)}
.big.bad{color:var(--bad)}.big.good{color:var(--good-ink)}.big.warn{color:var(--warn-ink)}
.ic{width:36u;height:36u;flex:none}
.leakcard{flex:1;display:flex;flex-direction:column;justify-content:center}
.leakcard .k{font-size:22u;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--ink-2)}
.leakcard .big{font-size:170u;font-weight:800;letter-spacing:-.05em;line-height:1;color:var(--bad);margin-top:12u}
.leakcard .big small{font-size:44u;color:var(--ink-2);letter-spacing:0}
.cost{display:inline-flex;gap:14u;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:16u;padding:18u 24u;font-size:26u;font-weight:700;color:var(--bad-ink);margin-top:30u;align-self:flex-start}
.k1{background:var(--card);border:1px solid var(--line);border-radius:28u;padding:44u 40u}
.k1 .iw{width:72u;height:72u;border-radius:50%;background:var(--good-bg);color:var(--good-ink);display:flex;align-items:center;justify-content:center}
.k1 .v{font-size:56u;font-weight:800;letter-spacing:-.03em;margin:28u 0 12u}
.k1 p{font-size:26u;line-height:1.4;color:var(--ink-2)}
.said{font-size:40u;line-height:1.3;font-weight:700}
.ask-k{font-size:20u;letter-spacing:.14em;text-transform:uppercase;color:var(--sand);font-weight:700;margin-bottom:14u}
.plan{display:grid;grid-template-columns:repeat(3,1fr);width:100%}
.step{position:relative;padding-right:40u}
.step .dot{position:relative;z-index:1;width:96u;height:96u;border-radius:50%;background:var(--ink);color:#fff;display:flex;align-items:center;justify-content:center}
.step .dot .ic{width:44u;height:44u}
.step .line{position:absolute;top:47u;left:96u;right:0;height:3u;background:var(--axis)}
.step .w{font-size:20u;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:var(--blue);margin:30u 0 8u}
.step h4{font-size:42u;font-weight:800;letter-spacing:-.02em}
.step p{font-size:25u;line-height:1.45;color:var(--ink-2);margin-top:10u}
.step ul{list-style:none;margin-top:14u}
.step li{font-size:24u;padding:6u 0;display:flex;gap:14u;align-items:center}
.step li .ic{width:24u;height:24u;color:var(--good-ink)}
.asks{display:flex;gap:20u;flex-wrap:wrap;margin-top:44u}
.chip{display:inline-flex;gap:14u;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:16u;padding:16u 22u;font-size:23u}
.chip .ic{width:28u;height:28u;color:var(--blue)}
.calls{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:28u;width:100%}
.calls .s{border-radius:28u;padding:48u 44u}
.calls .s.good{background:var(--good-bg)}.calls .s.warn{background:var(--warn-bg)}
.calls .big{font-size:96u;font-weight:800;letter-spacing:-.04em;line-height:1}
.calls .t{font-size:30u;line-height:1.4;margin-top:20u}
@media print{
  @page{size:1920px 1080px;margin:0}
  html,body{background:none;padding:0}
  .slide{width:100vw;margin:0;break-after:page;page-break-after:always}
}
"""


def _slide(n, total, sec, title, body, report, reviewed, lede="", cls="", h1="") -> str:
    foot = (f'<div class="foot"><span>{_when(report)}</span>'
            + ('<span class="d">Draft · not yet reviewed</span>' if not reviewed else "<span></span>")
            + "</div>")
    led = f'<p class="lede">{_e(lede)}</p>' if lede else ""
    return (f'<section class="slide {cls}"><div class="in"><div class="top"><span>Amazon ad audit · '
            f'{_e(report.get("account"))}</span><span><span class="sec">{_e(sec)}</span>'
            f'&nbsp;·&nbsp;{n:02d} / {total:02d}</span></div><h1 class="{h1}">{_e(title)}</h1>'
            f'{led}<div class="body">{body}</div>{foot}</div></section>')


def _story_presentation(report: dict, reviewed: bool = False) -> str:
    story = report.get("story")
    if not isinstance(story, dict):
        return _fallback(report, reviewed, "presentation")
    acct = _e(report.get("account"))
    w = report.get("window") or {}
    slides: list = []  # (section, title, body, lede, h1 class)
    nums = story.get("numbers") or []
    slides.append(("The numbers", story["lede"],
                   f'<div class="grid" style="--n:{len(nums)}">{"".join(map(_number, nums))}</div>',
                   "", "m"))
    for p in story.get("points") or []:
        charts = [c for c in (p.get("chart"), p.get("chart2")) if c]
        side = ""
        if p.get("big"):
            side = (f'<div class="side"><div class="hero-n bad">{_e(p["big"])}</div>'
                    + (f'<p>{_e(p["big_text"])}</p>' if p.get("big_text") else "")
                    + (f'<p class="s2">{_e(p["note"])}</p>' if p.get("note") else "") + "</div>")
        body = "".join(f'<div class="card">{chart(c)}</div>' for c in charts) + side
        if not body:
            body = f'<div class="side"><p>{_e(p["sub"])}</p></div>'
        slides.append(("What happened", p["title"], body, p["sub"] if charts or side else "", ""))
    leaks = story.get("leaks") or []
    for i, x in enumerate(leaks, 1):
        left = f'<div class="card">{chart(x["chart"])}</div>' if x.get("chart") else ""
        right = (f'<div class="leakcard"><div class="k">{_e(x["name"])}</div><div class="big">'
                 f'{_e(x["big"])} <small>{_e(x.get("unit") or "")}</small></div>'
                 + (f'<div class="cost">{icon("coin")}{_e(x["cost"])}</div>' if x.get("cost") else "")
                 + "</div>")
        slides.append((f"Leak {i} of {len(leaks)}", x["text"], left + right, "", "m"))
    worry, said = story.get("worry"), owner_worry(report)
    if isinstance(worry, dict) and said:
        right = f'<div class="card">{chart(worry.get("chart"))}</div>' if worry.get("chart") else ""
        slides.append(("Your question", worry["answer"],
                       f'<div class="side"><div class="ask-k">You asked</div><div class="said">'
                       f'“{_e(said["said"])}”</div><p>{_e(worry["why"])}</p></div>{right}', "", ""))
    calls = story.get("callouts") or []
    if calls:
        # The callouts carry their own words; the title must not repeat them.
        slides.append(("Before you spend more", "Before you spend more.",
                       f'<div class="calls" style="--n:{len(calls)}">' + "".join(
                           f'<div class="s {_e(c.get("tone", "good"))}"><div class="big '
                           f'{_e(c.get("tone", "good"))}">{_e(c["big"])}</div><div class="t">'
                           f'{_e(c["text"])}</div></div>' for c in calls) + "</div>", "", "m"))
    keep = story.get("keep") or []
    if keep:
        slides.append(("Leave alone", "Keep doing this.",
                       f'<div class="grid" style="--n:{len(keep)}">' + "".join(
                           f'<div class="k1"><div class="iw">{icon(k.get("icon") or "check")}</div>'
                           f'<div class="v">{_e(k["big"])}</div><p>{_e(k["text"])}</p></div>'
                           for k in keep) + "</div>", "", ""))
    asks = story.get("asks") or []
    chips = ("<div class='asks'>" + "".join(
        f'<span class="chip">{icon("question")}<span><b>{i}.</b> {_e(a["question"])}</span></span>'
        for i, a in enumerate(asks, 1)) + "</div>") if asks else ""
    slides.append(("Next steps", "The plan." if not asks else "The plan, and what we need from you.",
                   f'<div style="width:100%">{_plan(story["plan"])}{chips}</div>', "", ""))
    total = len(slides) + 1
    cover = (f'<section class="slide cover">{_pattern("c1")}<div class="in"><div class="eb">'
             f'Amazon ad audit · {acct}</div><h1>{_headline(story)}</h1><p class="lede">'
             f'{_e(story["lede"])}</p><div class="meta"><div>Period<b>{_e(w.get("start"))} to '
             f'{_e(w.get("end"))}</b></div><div>Marketplace<b>{_e(report.get("marketplace"))}</b>'
             f'</div><div>Status<b>{"Reviewed" if reviewed else "Draft, not yet reviewed"}</b>'
             f'</div></div></div><div class="stripe"></div></section>')
    rendered = [cover] + [_slide(i, total, sec, title, body, report, reviewed, lede, h1=h1)
                          for i, (sec, title, body, lede, h1) in enumerate(slides, 2)]
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1"><title>{acct} ad audit</title>'
            f'<style>{_units(DECK_CSS, 19.2)}</style>{FONTS}</head><body>{"".join(rendered)}</body></html>')


# ── the deck: chapters of slides fitted to the seller ───────────────────────────
#
# A report written since the deck existed carries `deck`: the owner's words read
# back, "our read", what acting on it is worth, then the three chapters
# (business, media, opportunities), one claim and one exhibit a slide, then the
# plan and the asks. Both pages are drawn from it, so they cannot disagree with
# each other or with the claims.

MARK = ('<svg class="mark" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 1 23 12 12 23 1 12z" '
        'fill="var(--navy)"/><path d="M12 6.5 17.5 12 12 17.5 6.5 12z" fill="var(--pink)"/></svg>')
UPSIDE_TAGS = {"waste": "Stop paying for", "growth": "Grow", "share": "Win"}
UPSIDE_ICONS = {"waste": "cut", "growth": "up", "share": "target"}

DECK2_CSS = TOKENS + """
html{scroll-snap-type:y mandatory;background:#15101C}
body{padding:2vh 0}
.slide{position:relative;width:min(100vw,177.78vh);aspect-ratio:16/9;margin:0 auto 2vh;container-type:inline-size;background:var(--paper);overflow:hidden;scroll-snap-align:center}
.in{position:absolute;inset:0;padding:112u 104u 84u;display:flex;flex-direction:column}
.top{position:absolute;top:44u;left:104u;right:104u;display:flex;align-items:center;gap:22u;font-size:17u;font-weight:600;letter-spacing:.16em;text-transform:uppercase;color:var(--ink-3)}
.top .mark{width:30u;height:30u;flex:none}
.top .sec{color:var(--ink)}
.top .pg{margin-left:auto;font-variant-numeric:tabular-nums;letter-spacing:.1em}
.foot{position:absolute;bottom:34u;left:104u;right:104u;display:flex;justify-content:space-between;font-size:16u;color:var(--ink-3)}
.foot .d{color:var(--warn-ink);font-weight:700}
h1{font-family:var(--serif);font-weight:400;font-size:84u;line-height:1.02;letter-spacing:-.012em;max-width:1560u}
h1.m{font-size:70u}
.lede{font-size:19u;line-height:1.4;letter-spacing:.14em;text-transform:uppercase;font-weight:600;color:var(--ink-2);margin-top:18u;max-width:1500u}
.body{flex:1;display:flex;gap:56u;align-items:center;margin-top:34u;min-height:0}
.body.stack{flex-direction:column;align-items:stretch;justify-content:center;gap:34u}
.card{background:var(--card);border-radius:36u;padding:44u 52u;box-shadow:0 1u 0 var(--line),0 24u 60u -30u rgba(46,15,79,.22);flex:1.5;min-width:0}
.stack .card{flex:none}
.chart h3{font-size:16u;text-transform:uppercase;letter-spacing:.16em;color:var(--ink-3);font-weight:700;margin-bottom:28u}
.chart svg{display:block}
.k-kpis h3{display:none}
.side>.card:has(.k-kpis),.stack>.card:has(.k-kpis){background:none;box-shadow:none;padding:0}
.kgrid{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:26u;width:100%}
.kpi{background:var(--card);border-radius:32u;padding:46u 44u 44u;box-shadow:0 1u 0 var(--line),0 24u 60u -30u rgba(46,15,79,.22)}
.kpi .l{font-size:17u;font-weight:700;color:var(--ink-3);text-transform:uppercase;letter-spacing:.14em}
.kpi .v{font-family:var(--serif);font-size:128u;line-height:1;margin:26u 0 22u;letter-spacing:-.02em}
.kf{display:flex;align-items:center;gap:14u;flex-wrap:wrap}
.delta{display:inline-block;font-size:21u;font-weight:700;padding:6u 15u;border-radius:999u}
.delta.bad{background:var(--bad-bg);color:var(--bad-ink)}.delta.good{background:var(--good-bg);color:var(--good-ink)}
.delta.flat{background:var(--wash);color:var(--ink-2)}
.was{font-size:22u;color:var(--ink-3)}
.knote{font-size:23u;color:var(--ink-2);margin-top:6u}
.tbl{width:100%;border-collapse:collapse;font-size:27u}
.tbl th{text-align:left;font-size:16u;text-transform:uppercase;letter-spacing:.14em;color:var(--ink-3);font-weight:700;padding:0 18u 16u;border-bottom:2u solid var(--ink)}
.tbl td{padding:19u 18u;border-bottom:1u dotted var(--axis);font-variant-numeric:tabular-nums}
.tbl td:first-child{font-weight:600}
.tbl tr:last-child td{border-bottom:none}
.tbl tr.hl td{background:var(--wash)}
.tbl tr.hl td:first-child{box-shadow:inset 6u 0 0 var(--blue)}
.tk{flex:1;list-style:none;display:flex;flex-direction:column;gap:30u;counter-reset:t;min-width:0}
.tk:before{content:"What it means";font-size:16u;text-transform:uppercase;letter-spacing:.16em;font-weight:700;color:var(--ink-3)}
.tk li{counter-increment:t;position:relative;font-size:34u;line-height:1.3;padding-left:64u}
.tk li:before{content:counter(t);position:absolute;left:0;top:3u;width:40u;height:40u;border-radius:50%;background:var(--navy);color:#fff;font-size:18u;font-weight:700;display:flex;align-items:center;justify-content:center}
.stack .tk{flex:none;flex-direction:row;gap:48u}
.stack .tk:before{display:none}
.stack .tk li{flex:1;font-size:29u;padding:22u 0 0 0;border-top:2u solid var(--ink)}
.stack .tk li:before{display:none}
.aside{flex:1;display:flex;flex-direction:column;gap:36u;min-width:0}
.aside .tk{flex:none}
.stack .aside{flex:none;display:grid;grid-template-columns:1fr 1fr;gap:48u;align-items:start}
.stack .aside .tk{flex-direction:column;gap:20u}
.stack .aside .tk li{padding-top:18u}
.has-x.stack{gap:24u;justify-content:flex-end}
.has-x.stack .card{padding:28u 44u 22u}
.has-x.stack .chart h3{margin-bottom:16u}
.has-x.stack .tbl{font-size:23u}
.has-x.stack .tbl td{padding:11u 18u}
.has-x.stack .kpi{padding:28u 36u}.has-x.stack .kpi .v{font-size:92u;margin:12u 0}
.has-x.stack .chart svg{max-height:300u}
.stack .xm{padding:20u 28u 22u}
.stack .xo{font-size:30u;margin:4u 0 8u}
.stack .xr{font-size:21u;padding:6u 0}
.stack .xs{font-size:21u;margin-top:8u;padding-top:10u}
.xm{background:var(--wash);border-radius:28u;padding:30u 34u 32u}
.xk{font-size:15u;letter-spacing:.16em;text-transform:uppercase;font-weight:700;color:var(--pink)}
.xo{font-family:var(--serif);font-size:38u;line-height:1.1;margin:8u 0 16u;color:var(--navy)}
.xr{display:flex;justify-content:space-between;align-items:baseline;gap:20u;font-size:24u;padding:10u 0;border-top:1u solid rgba(46,15,79,.14)}
.xr b{font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap}
.xs{font-size:23u;line-height:1.35;font-weight:600;color:var(--navy);margin-top:14u;padding-top:14u;border-top:2u solid var(--navy)}
.xa{display:grid;grid-template-columns:1fr 1fr;gap:28u}
.xa>div{border-top:3u solid var(--pink);padding-top:14u}
.xa p{font-size:24u;line-height:1.3;font-weight:600;color:var(--navy);margin-top:8u}
.stack .xa{grid-column:1/-1}
.stack .xa p{font-size:21u}
.has-act .tk{gap:18u}.has-act .tk li{font-size:28u}
.rcard p.g{margin-top:16u;padding-top:0;border-top:none;color:var(--navy);font-weight:600}
.rcard p.g b{display:block;font-size:15u;letter-spacing:.16em;text-transform:uppercase;color:var(--pink);margin-bottom:6u}
.cover .in,.up .in,.end .in{padding-top:120u}
.glow{position:absolute;inset:0;width:100%;height:100%}
.cover .in{justify-content:flex-end;padding-bottom:150u}
.cover .eb{display:flex;align-items:center;gap:18u;font-size:20u;letter-spacing:.2em;text-transform:uppercase;font-weight:700;color:var(--ink-2)}
.cover .eb .mark{width:40u;height:40u}
.cover .who{position:absolute;top:96u;right:104u;font-family:var(--serif);font-size:54u;color:var(--pink)}
.cover h1{font-size:136u;line-height:.97;margin-top:30u;max-width:1640u}
.cover h1 em{font-style:italic;color:var(--pink)}
.cover .sum{font-size:32u;line-height:1.4;color:var(--ink-2);margin-top:36u;max-width:1180u}
.cover .meta{position:absolute;left:104u;right:104u;bottom:60u;display:flex;gap:64u;font-size:16u;letter-spacing:.14em;text-transform:uppercase;font-weight:600;color:var(--ink-3)}
.cover .meta b{color:var(--ink);font-weight:700;margin-left:10u}
.told{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:26u;width:100%}
.tcard{background:var(--card);border-radius:30u;padding:34u 38u 36u;box-shadow:0 1u 0 var(--line),0 24u 60u -30u rgba(46,15,79,.2)}
.tcard .tq{font-family:var(--serif);font-style:italic;font-size:46u;line-height:1.12;color:var(--navy)}
.tcard .k{font-size:15u;letter-spacing:.16em;text-transform:uppercase;color:var(--pink);font-weight:700;margin:22u 0 8u}
.tcard p{font-size:26u;line-height:1.38;color:var(--ink-2)}
.reads{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:30u;width:100%}
.rcard{background:var(--card);border-radius:36u;padding:48u 48u 52u;display:flex;flex-direction:column;box-shadow:0 1u 0 var(--line),0 24u 60u -30u rgba(46,15,79,.22)}
.rcard .n{width:64u;height:64u;border-radius:50%;background:var(--navy);color:#fff;font-size:26u;font-weight:700;display:flex;align-items:center;justify-content:center}
.rcard h3{font-family:var(--serif);font-weight:400;font-size:64u;line-height:1.04;margin:44u 0 40u;letter-spacing:-.01em}
.rcard p{font-size:27u;line-height:1.4;color:var(--ink-2);margin-top:auto;padding-top:26u;border-top:1u solid var(--line)}
.up{background:var(--navy);color:#fff}
.up .top,.up .foot{color:#B9A9CF}.up .top .sec{color:#fff}
.up h1{color:#fff}
.ups{display:grid;grid-template-columns:repeat(var(--n),1fr);width:100%;align-self:stretch}
.upi{padding:8u 56u 0;border-left:1u solid rgba(255,255,255,.22);display:flex;flex-direction:column}
.upi:first-child{padding-left:0;border-left:none}
.upi .tag{display:flex;align-items:center;gap:14u;font-size:17u;letter-spacing:.18em;text-transform:uppercase;font-weight:700;color:var(--pink-l)}
.upi .tag .ic{width:30u;height:30u}
.upi .v{font-family:var(--serif);font-size:190u;line-height:.95;letter-spacing:-.02em;margin:34u 0 6u}
.upi .v small{font-family:var(--sans);font-size:22u;letter-spacing:.14em;text-transform:uppercase;font-weight:600;color:#B9A9CF;margin-left:12u}
.upi .l{font-size:34u;line-height:1.2;font-weight:600;margin-top:10u}
.upi p{font-size:25u;line-height:1.4;color:#CFC3E0;margin-top:16u}
.up .unote{font-size:20u;color:#B9A9CF;margin-top:44u}
.ic{width:36u;height:36u;flex:none}
.plan{display:grid;grid-template-columns:repeat(3,1fr);width:100%}
.step{position:relative;padding-right:48u}
.step .dot{position:relative;z-index:1;width:76u;height:76u;border-radius:50%;background:var(--navy);color:#fff;font-size:30u;font-weight:700;display:flex;align-items:center;justify-content:center}
.step .line{position:absolute;top:37u;left:76u;right:0;height:2u;background:var(--axis)}
.step .w{font-size:17u;font-weight:700;letter-spacing:.16em;text-transform:uppercase;color:var(--pink);margin:30u 0 8u}
.step h4{font-family:var(--serif);font-weight:400;font-size:54u;line-height:1.05}
.step p{font-size:25u;line-height:1.4;color:var(--ink-2);margin-top:12u}
.step ul{list-style:none;margin-top:14u}
.step li{font-size:22u;padding:5u 0;display:flex;gap:12u;align-items:center}
.step li .ic{width:22u;height:22u;color:var(--good-ink)}
.asks{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:24u;margin-top:52u;width:100%}
.ask{background:var(--wash);border-radius:26u;padding:28u 32u}
.ask .k{font-size:15u;letter-spacing:.16em;text-transform:uppercase;font-weight:700;color:var(--blue)}
.ask .q{font-size:27u;line-height:1.25;font-weight:600;margin-top:8u}
.ask p{font-size:20u;line-height:1.35;color:var(--ink-2);margin-top:8u}
@media print{
  @page{size:1920px 1080px;margin:0}
  html,body{background:none;padding:0}
  .slide{width:100vw;margin:0;break-after:page;page-break-after:always}
}
"""

PAGE_EXTRA_CSS = """
body{background:var(--paper)}
.stripe{background:linear-gradient(90deg,var(--navy),var(--blue) 45%,var(--pink))}
.hero h1{font-family:var(--serif);font-weight:400;font-size:88u;line-height:1;letter-spacing:-.012em}
.hero h1 em{font-style:italic}
h2{font-family:var(--serif);font-weight:400;font-size:52u;line-height:1.05;letter-spacing:-.01em}
.sh .n{background:var(--navy)}
.card{border:none;border-radius:26u;box-shadow:0 1u 0 var(--line),0 18u 44u -26u rgba(46,15,79,.22)}
.chart h3{letter-spacing:.16em;color:var(--ink-3)}
.k-kpis h3{display:none}
.kgrid{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:14u}
.kgrid .kpi{box-shadow:none;border:1px solid var(--line);border-radius:20u}
.kpi .l{color:var(--ink-3);letter-spacing:.12em;font-size:12u}
.kpi .v{font-family:var(--serif);font-weight:400;font-size:52u;line-height:1;margin:10u 0}
.kf{display:flex;align-items:center;gap:10u;flex-wrap:wrap}
.was{margin-top:0}
.knote{font-size:14u;color:var(--ink-2);margin-top:8u}
.tbl{width:100%;border-collapse:collapse;font-size:17u}
.tbl th{text-align:left;font-size:12u;text-transform:uppercase;letter-spacing:.12em;color:var(--ink-3);border-bottom:2u solid var(--ink);padding:0 10u 10u}
.tbl td{padding:12u 10u;border-bottom:1u dotted var(--axis);font-variant-numeric:tabular-nums}
.tbl td:first-child{font-weight:600}
.tbl tr.hl td{background:var(--wash)}
.slidecard{display:grid;grid-template-columns:1.4fr 1fr;gap:36u;align-items:center}
.tk{list-style:none;display:flex;flex-direction:column;gap:14u}
.tk li{font-size:19u;line-height:1.42;padding-left:16u;border-left:3u solid var(--blue)}
.aside{display:flex;flex-direction:column;gap:20u}
.xm{background:var(--wash);border-radius:18u;padding:20u 22u}
.xk{font-size:12u;letter-spacing:.16em;text-transform:uppercase;font-weight:700;color:var(--pink)}
.xo{font-family:var(--serif);font-size:24u;line-height:1.1;margin:6u 0 10u;color:var(--navy)}
.xr{display:flex;justify-content:space-between;gap:14u;font-size:16u;padding:7u 0;border-top:1u solid rgba(46,15,79,.14)}
.xr b{white-space:nowrap}
.xs{font-size:16u;line-height:1.4;font-weight:600;color:var(--navy);margin-top:8u;padding-top:10u;border-top:2u solid var(--navy)}
.xa{display:grid;grid-template-columns:1fr 1fr;gap:16u}
.xa>div{border-top:2u solid var(--pink);padding-top:10u}
.xa p{font-size:16u;line-height:1.4;font-weight:600;color:var(--navy);margin-top:6u}
.rcard p.g{margin-top:10u;color:var(--navy);font-weight:600}
.rcard p.g b{display:block;font-size:12u;letter-spacing:.16em;text-transform:uppercase;color:var(--pink)}
.src{font-size:13u;color:var(--ink-3);margin-top:18u}
.told{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:16u}
.tcard{background:var(--card);border-radius:22u;padding:24u 26u;box-shadow:0 1u 0 var(--line),0 18u 44u -26u rgba(46,15,79,.2)}
.tcard .tq{font-family:var(--serif);font-style:italic;font-size:27u;line-height:1.15;color:var(--navy)}
.tcard .k{font-size:12u;letter-spacing:.16em;text-transform:uppercase;color:var(--pink);font-weight:700;margin:16u 0 6u}
.tcard p{font-size:16u;line-height:1.45;color:var(--ink-2)}
.reads{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:16u}
.rcard{background:var(--card);border-radius:22u;padding:28u;box-shadow:0 1u 0 var(--line),0 18u 44u -26u rgba(46,15,79,.2)}
.rcard .n{font-size:13u;font-weight:700;color:var(--pink);letter-spacing:.16em}
.rcard h3{font-family:var(--serif);font-weight:400;font-size:34u;line-height:1.08;margin:12u 0 12u}
.rcard p{font-size:16u;line-height:1.45;color:var(--ink-2)}
.upband{position:relative;overflow:hidden;background:var(--navy);color:#fff;border-radius:28u;padding:44u 48u}
.upband .in{position:relative}
.upband h2{color:#fff}
.ups{display:grid;grid-template-columns:repeat(var(--n),1fr);margin-top:30u}
.upi{padding:0 32u;border-left:1u solid rgba(255,255,255,.22)}
.upi:first-child{padding-left:0;border-left:none}
.upi .tag{display:flex;align-items:center;gap:10u;font-size:12u;letter-spacing:.18em;text-transform:uppercase;font-weight:700;color:var(--pink-l)}
.upi .tag .ic{width:18u;height:18u}
.upi .v{font-family:var(--serif);font-size:84u;line-height:1;margin:14u 0 4u}
.upi .v small{font-family:var(--sans);font-size:13u;letter-spacing:.14em;text-transform:uppercase;font-weight:600;color:#B9A9CF;margin-left:8u}
.upi .l{font-size:20u;font-weight:600}
.upi p{font-size:16u;line-height:1.45;color:#CFC3E0;margin-top:8u}
.unote{font-size:14u;color:#B9A9CF;margin-top:26u}
.ch{font-size:13u;letter-spacing:.2em;text-transform:uppercase;font-weight:700;color:var(--pink);padding:84u 72u 0}
.step h4{font-family:var(--serif);font-weight:400;font-size:32u}
.step .w{color:var(--pink)}.step .dot{background:var(--navy)}
.ask{border:none;background:var(--wash)}.ask .n{color:var(--blue)}
@container (max-width:760px){.slidecard,.told,.reads,.ups{grid-template-columns:1fr!important}
  .upi{padding:24u 0 0!important;border-left:none!important}}
"""


APPENDIX = "Appendix"


def _deck_slides(deck: dict, appendix: bool = False) -> list[tuple[str, dict]]:
    """The content slides in chapter order, each with its chapter: the main
    deck, or the background that goes after the plan."""
    slides = [s for s in deck.get("slides") or [] if isinstance(s, dict)
              and (s.get("appendix") is True) == appendix]
    return [(ch, s) for ch in CHAPTERS for s in slides if SLOTS.get(s.get("slot"), ("",))[0] == ch]


def _deck_head(deck: dict) -> str:
    text, accent = _e(deck["headline"]), deck.get("accent")
    if accent:
        a = _e(accent)
        text = text.replace(a, f"<em>{a}</em>", 1)
    return text


def _told_cards(deck: dict) -> str:
    told = deck.get("told") or []
    return (f'<div class="told" style="--n:{2 if len(told) in (2, 4) else 3}">' + "".join(
        f'<div class="tcard"><div class="tq">“{_e(t["says"])}”</div><div class="k">What we did'
        f'</div><p>{_e(t["we"])}</p></div>' for t in told) + "</div>") if told else ""


def _read_cards(deck: dict, dots: bool = False) -> str:
    by = {s.get("id"): s for s in deck.get("slides") or [] if isinstance(s, dict)}
    read = [by[r] for r in deck.get("read") or [] if r in by]
    return (f'<div class="reads" style="--n:{len(read)}">' + "".join(
        f'<div class="rcard"><div class="n">{i if dots else f"{i:02d}"}</div>'
        f'<h3>{_e(s["title"])}</h3>'
        f'<p>{_e((s.get("takeaways") or [""])[0])}</p>'
        + (f'<p class="g"><b>What you get</b>{_e(s["act"]["gain"])}</p>'
           if isinstance(s.get("act"), dict) and s["act"].get("gain") else "")
        + '</div>' for i, s in enumerate(read, 1))
        + "</div>")


def _upside(deck: dict) -> str:
    """What acting on the audit is worth: one to three figures, each a claim's."""
    up = deck.get("upside")
    if not isinstance(up, dict) or not up.get("items"):
        return ""
    items = "".join(
        f'<div class="upi"><div class="tag">{icon(UPSIDE_ICONS.get(it.get("kind"), "up"))}'
        f'{_e(UPSIDE_TAGS.get(it.get("kind"), ""))}</div><div class="v">{_e(it["value"])}'
        + ("<small>a month</small>" if it.get("kind") != "share" and "$" in str(it["value"])
           else "")
        + f'</div><div class="l">{_e(it["label"])}</div><p>{_e(it["text"])}</p></div>'
        for it in up["items"])
    note = f'<div class="unote">{_e(up["note"])}</div>' if up.get("note") else ""
    return f'<div style="width:100%"><div class="ups" style="--n:{len(up["items"])}">{items}</div>{note}</div>'


def _example(s: dict) -> str:
    """One real case, worked through: the finding happening once."""
    ex = s.get("example")
    if not isinstance(ex, dict) or not ex.get("rows"):
        return ""
    rows = "".join(f'<div class="xr"><span>{_e(a)}</span><b>{_e(b)}</b></div>'
                   for a, b in ex["rows"])
    return (f'<div class="xm"><div class="xk">One real case</div><div class="xo">{_e(ex["of"])}'
            f'</div>{rows}<div class="xs">{_e(ex["so"])}</div></div>')


def _act(s: dict) -> str:
    """What we do about it, and what he gets: the end of every insight."""
    act = s.get("act")
    if not isinstance(act, dict) or not act.get("do") or not act.get("gain"):
        return ""
    return (f'<div class="xa"><div><div class="xk">What we do</div><p>{_e(act["do"])}</p></div>'
            f'<div><div class="xk">What you get</div><p>{_e(act["gain"])}</p></div></div>')


def _takeaways(s: dict) -> str:
    tk = '<ul class="tk">' + "".join(f"<li>{_e(t)}</li>" for t in s.get("takeaways") or []) \
        + "</ul>"
    ex, act = _example(s), _act(s)
    return f'<div class="aside">{tk}{ex}{act}</div>' if ex or act else tk


def _wide(ex: dict) -> bool:
    """An exhibit that wants the slide's full width, its takeaways under it."""
    kind = ex.get("kind")
    return kind == "trend" or (kind == "table" and len(ex.get("columns") or []) >= 4) \
        or (kind == "kpis" and len(ex.get("items") or []) >= 3)


def _asks(asks: list[dict], cls: str = "k") -> str:
    return (f'<div class="asks" style="--n:{len(asks)}">' + "".join(
        f'<div class="ask"><div class="{cls}">We need from you · {i}</div>'
        f'<div class="q">{_e(a["question"])}</div><p>{_e(a["why"])}</p></div>'
        for i, a in enumerate(asks, 1)) + "</div>") if asks else ""


def deck_page(report: dict, reviewed: bool = False) -> str:
    deck = report["deck"]
    title = _e(deck["title"])
    body = [f'<div class="ig"><div class="stripe"></div>',
            "" if reviewed else f'<div class="draft">{_e(DRAFT)}</div>',
            f'<header class="hero">{_pattern("rug")}<div class="in"><div class="row">'
            f'<div class="eyebrow">Amazon advertising audit · {title}</div><div class="when">'
            f'{_when(report)} · {_e(report.get("marketplace"))}</div></div>'
            f'<h1>{_deck_head(deck)}</h1><p>{_e(deck["lede"])}</p></div></header>']
    n = 0
    if deck.get("told"):
        n += 1
        body.append(_section(n, "What you told us.", "Your answers set the rules for this audit.",
                             _told_cards(deck)))
    n += 1
    body.append(_section(n, "Our read.", "What we found that a dashboard would not show you.",
                         _read_cards(deck)))
    up = _upside(deck)
    if up:
        body.append(f'<section><div class="upband">{_pattern("up")}<div class="in"><h2>'
                    f'{_e(deck["upside"]["title"])}</h2>{up}</div></div></section>')
    def content(slides, n, appendix=False):
        current = None
        for ch, s in slides:
            label = CHAPTER_TITLES[ch] if not appendix else f"{APPENDIX} · {CHAPTER_TITLES[ch]}"
            if label != current:
                current = label
                body.append(f'<div class="ch">{_e(label)}</div>')
            n += 1
            body.append(_section(n, s["title"], s["sub"],
                                 f'<div class="card"><div class="slidecard"><div>'
                                 f'{chart(s["exhibit"])}</div>{_takeaways(s)}</div>'
                                 f'<div class="src">Source: {_e(s["source"])}</div></div>'))
        return n

    n = content(_deck_slides(deck), n)
    n += 1
    body.append(_section(n, "The plan.", "Small, safe steps. Every change has a check date and a "
                         "rule to undo it.", _plan(deck["plan"])))
    asks = deck.get("asks") or []
    if asks:
        body.append(_section("?", f"We need {len(asks)} answer{'s' if len(asks) > 1 else ''} "
                             "from you.", "Only you can make these calls.",
                             f'<div class="asks" style="--n:{len(asks)}">' + "".join(
                                 f'<div class="ask"><div class="n">ANSWER {i}</div>'
                                 f'<h5>{_e(a["question"])}</h5><p>{_e(a["why"])}</p></div>'
                                 for i, a in enumerate(asks, 1)) + "</div>"))
    n = content(_deck_slides(deck, appendix=True), n, appendix=True)
    body.append(f'<footer><div>{_when(report)} · {_e(report.get("marketplace"))}</div>'
                f'<div style="text-align:right">The full report holds the proof for every '
                f'number.<br>{"Reviewed" if reviewed else "Draft · not yet reviewed"}</div>'
                '</footer></div>')
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1"><title>{title} ad audit</title>'
            f'<style>{_px(PAGE_CSS + PAGE_EXTRA_CSS)}</style>{FONTS}</head><body>{"".join(body)}'
            '</body></html>')


def _glow(pid: str, dark: bool = False) -> str:
    """Soft light behind the cover and the closing slides."""
    a, b = ("#C8256F", "#8E63C7") if dark else ("#C9B4E0", "#D9C8F0")
    oa, ob = (".5", ".55") if dark else (".75", ".7")
    return (f'<svg class="glow" aria-hidden="true" preserveAspectRatio="none" viewBox="0 0 160 90">'
            f'<defs><radialGradient id="{pid}a"><stop offset="0" stop-color="{a}" '
            f'stop-opacity="{oa}"/><stop offset="1" stop-color="{a}" stop-opacity="0"/>'
            f'</radialGradient><radialGradient id="{pid}b"><stop offset="0" stop-color="{b}" '
            f'stop-opacity="{ob}"/><stop offset="1" stop-color="{b}" stop-opacity="0"/>'
            f'</radialGradient></defs><ellipse cx="150" cy="6" rx="62" ry="58" fill="url(#{pid}b)"/>'
            f'<ellipse cx="14" cy="84" rx="58" ry="52" fill="url(#{pid}a)"/></svg>')


def _deck_slide(n, total, sec, title, body, report, reviewed, lede="", h1="", source="",
                cls="", layout="") -> str:
    left = f'<span class="src">Source: {_e(source)}</span>' if source else \
        f'<span>{_e(report["deck"]["title"])} · {_when(report)}</span>'
    foot = (f'<div class="foot">{left}'
            + ('<span class="d">Draft · not yet reviewed</span>' if not reviewed else "<span></span>")
            + "</div>")
    led = f'<p class="lede">{_e(lede)}</p>' if lede else ""
    glow = _glow(f"g{n}", dark=True) if cls == "up" else _glow(f"g{n}") if cls == "end" else ""
    return (f'<section class="slide {cls}">{glow}<div class="in"><div class="top">{MARK}'
            f'<span class="sec">{_e(sec)}</span><span class="pg">{n:02d} / {total:02d}</span>'
            f'</div><h1 class="{h1}">{_e(title)}</h1>'
            f'{led}<div class="body {layout}">{body}</div>{foot}</div></section>')


def deck_presentation(report: dict, reviewed: bool = False) -> str:
    deck = report["deck"]
    w = report.get("window") or {}
    slides: list = []  # (section, title, body, lede, h1, source, class, layout)
    if deck.get("told"):
        slides.append(("What you told us", "You told us. Here is what we did with it.",
                       _told_cards(deck), "", "m", "", "", ""))
    count = {2: "Two", 3: "Three"}.get(len(deck.get("read") or []), "The")
    slides.append(("Our read", f"{count} things your dashboard does not show you",
                   _read_cards(deck, dots=True), "", "m", "", "", ""))
    up = _upside(deck)
    if up:
        slides.append(("What it is worth", deck["upside"]["title"], up, "", "", "", "up", ""))
    def content(sec, s):
        wide = _wide(s["exhibit"])
        return (sec, s["title"],
                f'<div class="card">{chart(s["exhibit"])}</div>{_takeaways(s)}',
                s["sub"], "m" if len(s["title"]) > 40 else "", s["source"], "",
                ("stack" if wide else "side") + (" has-x" if s.get("example") else "")
                + (" has-act" if isinstance(s.get("act"), dict) else ""))

    for ch, s in _deck_slides(deck):
        slides.append(content(CHAPTER_TITLES[ch], s))
    asks = deck.get("asks") or []
    steps = "".join(
        f'<div class="step">{"<div class=line></div>" if i < len(deck["plan"]) else ""}'
        f'<div class="dot">{i}</div><div class="w">{_e(p["when"])}</div><h4>{_e(p["title"])}</h4>'
        f'<p>{_e(p["text"])}</p>'
        + ("<ul>" + "".join(f"<li>{icon('check')}{_e(x)}</li>" for x in p["items"]) + "</ul>"
           if p.get("items") else "") + "</div>"
        for i, p in enumerate(deck["plan"], 1))
    slides.append(("Next steps", "The plan." if not asks else "The plan, and what we need from you",
                   f'<div style="width:100%"><div class="plan">{steps}</div>{_asks(asks)}</div>',
                   "", "", "", "end", ""))
    slides += [content(f"{APPENDIX} · {CHAPTER_TITLES[ch]}", s)
               for ch, s in _deck_slides(deck, appendix=True)]
    total = len(slides) + 1
    cover = (f'<section class="slide cover">{_glow("g1")}<div class="who">{_e(deck["title"])}</div>'
             f'<div class="in"><div class="eb">{MARK}Amazon advertising audit</div>'
             f'<h1>{_deck_head(deck)}</h1><p class="sum">{_e(deck["lede"])}</p></div>'
             f'<div class="meta"><span>Period<b>{_e(w.get("start"))} to {_e(w.get("end"))}</b>'
             f'</span><span>Marketplace<b>{_e(report.get("marketplace"))}</b></span><span>Status<b>'
             f'{"Reviewed" if reviewed else "Draft, not yet reviewed"}</b></span></div></section>')
    rendered = [cover] + [
        _deck_slide(i, total, sec, title, body, report, reviewed, lede, h1, src, cls, layout)
        for i, (sec, title, body, lede, h1, src, cls, layout) in enumerate(slides, 2)]
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1"><title>{_e(deck["title"])} ad audit'
            f'</title><style>{_units(DECK2_CSS, 19.2)}</style>{FONTS}</head><body>'
            f'{"".join(rendered)}</body></html>')


def page(report: dict, reviewed: bool = False) -> str:
    """The one page: from the deck, or from a report's older `story`."""
    if isinstance(report.get("deck"), dict):
        return deck_page(report, reviewed)
    return _story_page(report, reviewed)


def presentation(report: dict, reviewed: bool = False) -> str:
    """The presentation: from the deck, or from a report's older `story`."""
    if isinstance(report.get("deck"), dict):
        return deck_presentation(report, reviewed)
    return _story_presentation(report, reviewed)

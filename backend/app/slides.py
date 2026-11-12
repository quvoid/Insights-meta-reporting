"""A workspace brief as a .pptx deck, in the dashboard's look.

Grey canvas, white cards, Sora headings, Inter text, ink charts. Orange marks only the client's brand
(the highlight). Charts are native PowerPoint charts, so they stay sharp and can be edited.

Slides: title, the one-paragraph answer, one per finding, rival profiles, opportunities, method.
"""
from __future__ import annotations

import io
from datetime import date

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

CANVAS, PANEL, LINE = RGBColor(0xF2, 0xF2, 0xF3), RGBColor(0xFF, 0xFF, 0xFF), RGBColor(0xE6, 0xE6, 0xE9)
INK, INK2, MUTED, FAINT = RGBColor(0x11, 0x11, 0x13), RGBColor(0x3A, 0x3A, 0x40), RGBColor(0x6E, 0x6E, 0x76), RGBColor(0xA3, 0xA3, 0xAB)
ORANGE = RGBColor(0xE5, 0x48, 0x2A)
GREYS = [INK, RGBColor(0x55, 0x55, 0x5C), RGBColor(0x8A, 0x8A, 0x92), RGBColor(0xB8, 0xB8, 0xBE), RGBColor(0xD7, 0xD7, 0xDC), RGBColor(0xE9, 0xE9, 0xEC)]
DISPLAY, TEXT = "Sora", "Inter"
W, H = Inches(13.333), Inches(7.5)
M = Inches(0.6)  # outer margin


def _bg(slide):
    f = slide.background.fill
    f.solid()
    f.fore_color.rgb = CANVAS


def _card(slide, x, y, w, h):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    s.adjustments[0] = 0.05
    s.fill.solid()
    s.fill.fore_color.rgb = PANEL
    s.line.fill.background()
    s.shadow.inherit = False
    return s


def _text(slide, x, y, w, h, runs, *, anchor=MSO_ANCHOR.TOP, align=PP_ALIGN.LEFT, fit=True):
    """runs: list of paragraphs; each paragraph is (text, size, font, color, bold) or a list of those."""
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, para in enumerate(runs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(6)
        for text, size, font, color, bold in (para if isinstance(para, list) else [para]):
            r = p.add_run()
            r.text = text
            r.font.size, r.font.name, r.font.color.rgb, r.font.bold = Pt(size), font, color, bold
    if fit:
        tf.auto_size = None
    return tb


def _clip(s, n):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def _header(slide, kicker, title, n=None, total=None):
    _bg(slide)
    _text(slide, M, Inches(0.45), W - 2 * M, Inches(0.3), [(kicker.upper(), 10, TEXT, MUTED, True)])
    _text(slide, M, Inches(0.75), W - 2 * M - Inches(1), Inches(1.0), [(_clip(title, 110), 26, DISPLAY, INK, True)])
    if n:
        _text(slide, W - M - Inches(1), Inches(0.45), Inches(1), Inches(0.3), [(f"{n} / {total}", 10, TEXT, FAINT, False)], align=PP_ALIGN.RIGHT)


def _style_chart(chart, *, legend=False):
    chart.font.name, chart.font.size, chart.font.color.rgb = TEXT, Pt(10), INK2
    chart.has_title = False  # the slide title already says what the chart shows
    chart.has_legend = legend
    if legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False
        chart.legend.font.size = Pt(9)
    try:
        va = chart.value_axis
        va.has_major_gridlines = True
        va.major_gridlines.format.line.color.rgb = LINE
        va.format.line.fill.background()
        va.tick_labels.font.color.rgb = FAINT
        ca = chart.category_axis
        ca.format.line.color.rgb = LINE
        ca.tick_labels.font.color.rgb = INK2
    except (AttributeError, ValueError):
        pass


def _chart(slide, f, names, client, x, y, w, h):
    """The finding's chart as a native chart (or a table), drawn inside the given box."""
    ch = f.get("chart") or {}
    kind, rows = ch.get("type"), ch.get("rows") or []
    name = lambda s: names.get(s, s)  # noqa: E731
    if not rows:
        return
    if kind == "bars":
        rows = rows[:10][::-1]  # top 10; reversed so the biggest sits at the top of a horizontal bar chart
        cd = CategoryChartData()
        cd.categories = [name(r["slug"]) for r in rows]
        cd.add_series(ch.get("unit") or "Value", [r.get("value") or 0 for r in rows])
        gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, x, y, w, h, cd)
        c = gf.chart
        _style_chart(c)
        plot = c.plots[0]
        plot.gap_width = 60
        plot.has_data_labels = True
        plot.data_labels.font.size, plot.data_labels.font.color.rgb = Pt(9), INK2
        s = plot.series[0]
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = INK
        for i, r in enumerate(rows):
            if r["slug"] == client:
                pt = s.points[i].format.fill
                pt.solid()
                pt.fore_color.rgb = ORANGE
    elif kind == "pair":
        rows = rows[:8][::-1]
        cd = CategoryChartData()
        cd.categories = [name(r["slug"]) for r in rows]
        cd.add_series(ch.get("a_label") or "A", [r.get("a") or 0 for r in rows])
        cd.add_series(ch.get("b_label") or "B", [r.get("b") or 0 for r in rows])
        c = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, x, y, w, h, cd).chart
        _style_chart(c, legend=True)
        c.plots[0].gap_width = 50
        for s, col in zip(c.plots[0].series, (GREYS[3], INK)):
            s.format.fill.solid()
            s.format.fill.fore_color.rgb = col
    elif kind == "stack":
        keys = ch.get("keys") or sorted({k for r in rows for k in (r.get("parts") or {})})
        rows = rows[:10][::-1]
        cd = CategoryChartData()
        cd.categories = [name(r["slug"]) for r in rows]
        for k in keys[:6]:
            cd.add_series(k, [(r.get("parts") or {}).get(k, 0) for r in rows])
        c = slide.shapes.add_chart(XL_CHART_TYPE.BAR_STACKED_100, x, y, w, h, cd).chart
        _style_chart(c, legend=True)
        c.plots[0].gap_width = 50
        for i, s in enumerate(c.plots[0].series):
            s.format.fill.solid()
            s.format.fill.fore_color.rgb = GREYS[min(i, len(GREYS) - 1)]
    elif kind == "heat":
        # Weekly values per brand: drawn as lines for the five busiest brands, the client's in orange.
        weeks = ch.get("weeks") or []
        top = sorted(rows, key=lambda r: -max(r.get("values") or [0]))[:5]
        if client and client not in {r["slug"] for r in top}:
            top = top[:4] + [r for r in rows if r["slug"] == client]
        cd = CategoryChartData()
        cd.categories = [str(wk)[5:] if isinstance(wk, str) else str(wk) for wk in weeks] or list(range(len(top[0]["values"])))
        for r in top:
            cd.add_series(name(r["slug"]), r.get("values") or [])
        c = slide.shapes.add_chart(XL_CHART_TYPE.LINE, x, y, w, h, cd).chart
        _style_chart(c, legend=True)
        c.category_axis.tick_labels.font.size = Pt(8)
        for i, (s, r) in enumerate(zip(c.plots[0].series, top)):
            s.smooth = False
            s.format.line.width = Pt(2.25 if r["slug"] == client else 1.5)
            s.format.line.color.rgb = ORANGE if r["slug"] == client else GREYS[min(i, 3)]
            s.marker.style = None
    elif kind == "table":
        cols = (ch.get("cols") or [])[:4]
        body = [list(r)[: len(cols)] for r in rows[:6]]
        if not cols:
            return
        t = slide.shapes.add_table(len(body) + 1, len(cols), x, y, w, Emu(min(h, Inches(0.42) * (len(body) + 1)))).table
        for j, col in enumerate(cols):
            cell = t.cell(0, j)
            cell.text = str(col)
            cell.fill.solid()
            cell.fill.fore_color.rgb = CANVAS
        for i, r in enumerate(body, 1):
            for j, v in enumerate(r):
                cell = t.cell(i, j)
                cell.text = _clip(name(v) if isinstance(v, str) and v in names else ("" if v is None else v), 48)
                cell.fill.solid()
                cell.fill.fore_color.rgb = PANEL
        for row in t.rows:
            for cell in row.cells:
                cell.margin_left = cell.margin_right = Inches(0.08)
                for p in cell.text_frame.paragraphs:
                    for run in p.runs:
                        run.font.size, run.font.name, run.font.color.rgb = Pt(10), TEXT, INK2
        for j in range(len(cols)):  # header row
            for p in t.cell(0, j).text_frame.paragraphs:
                for run in p.runs:
                    run.font.bold, run.font.color.rgb = True, MUTED


def build_deck(ws: dict, brief: dict, brands: list[dict]) -> bytes:
    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H
    blank = prs.slide_layouts[6]
    names = {b["slug"]: b["name"] for b in brief.get("brands", [])}
    client = next((b for b in brief.get("brands", []) if b.get("role") == "client"), None)
    cslug = client and client["slug"]
    findings = brief.get("findings", [])
    total = len(findings)
    as_of = brief.get("as_of") or date.today().isoformat()

    # 1. Title
    s = prs.slides.add_slide(blank)
    _bg(s)
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, M, Inches(2.55), Inches(0.9), Inches(0.08))
    bar.fill.solid()
    bar.fill.fore_color.rgb = ORANGE
    bar.line.fill.background()
    _text(s, M, Inches(2.8), W - 2 * M, Inches(1.6), [(_clip(ws["name"], 70), 40, DISPLAY, INK, True)])
    sub = f"Competitive brief · {len(names) - 1 if client else len(names)} competitors · data to {as_of}"
    _text(s, M, Inches(4.2), W - 2 * M, Inches(0.5), [(sub, 16, TEXT, MUTED, False)])
    _text(s, M, H - Inches(0.9), W - 2 * M, Inches(0.4), [("Schbang × Creator Ads", 11, DISPLAY, INK2, True)])

    # 2. The answer
    s = prs.slides.add_slide(blank)
    _header(s, "The answer", "In one paragraph")
    _card(s, M, Inches(1.9), W - 2 * M, Inches(4.8))
    _text(s, M + Inches(0.5), Inches(2.3), W - 2 * M - Inches(1), Inches(4.1), [(_clip(brief.get("bluf"), 900), 20, DISPLAY, INK, False)])

    # 3. One slide per finding
    for i, f in enumerate(findings, 1):
        s = prs.slides.add_slide(blank)
        _header(s, f.get("kicker") or f.get("source") or "Finding", f.get("title") or "", i, total)
        top, ch_h = Inches(1.95), Inches(4.95)
        _card(s, M, top, Inches(7.4), ch_h)
        _chart(s, f, names, cslug, M + Inches(0.25), top + Inches(0.25), Inches(6.9), ch_h - Inches(0.5))
        side_x, side_w = M + Inches(7.65), W - 2 * M - Inches(7.65)
        _card(s, side_x, top, side_w, ch_h)
        action = (f.get("action") or "").strip()
        paras = [("FINDING", 9, TEXT, MUTED, True), (_clip(f.get("evidence"), 260), 12, TEXT, INK2, False),
                 ("SO WHAT", 9, TEXT, MUTED, True), (_clip(f.get("client_line"), 220) or "–", 13, DISPLAY, INK, True),
                 ("WHAT WE'D DO", 9, TEXT, MUTED, True),
                 (_clip(action, 260) if action else "To be written by the strategist.", 12, TEXT, INK2 if action else FAINT, False)]
        _text(s, side_x + Inches(0.3), top + Inches(0.3), side_w - Inches(0.6), ch_h - Inches(0.9), paras)
        meta = f"{(f.get('confidence') or '').capitalize()} confidence · {f.get('source') or ''}"
        _text(s, side_x + Inches(0.3), top + ch_h - Inches(0.55), side_w - Inches(0.6), Inches(0.3), [(_clip(meta, 80), 9, TEXT, FAINT, False)])

    # 4. Rival profiles, two per slide
    profs = brief.get("profiles") or {}
    rivals = [b for b in brands if b["role"] == "competitor"] + [b for b in brands if b["role"] == "client"]
    for k in range(0, len(rivals), 2):
        s = prs.slides.add_slide(blank)
        _header(s, "Rival profiles", "Where each brand stands and where it is weak")
        for j, b in enumerate(rivals[k:k + 2]):
            x, w = M + j * (W - 2 * M + Inches(0.3)) // 2, (W - 2 * M - Inches(0.3)) // 2
            _card(s, x, Inches(1.95), w, Inches(4.95))
            p, auto = b.get("profile") or {}, profs.get(b["slug"]) or {}
            weak = p.get("weak") or auto.get("auto_weak") or []
            beat = p.get("beat") or []
            label = b["name"] + ("  (client)" if b["role"] == "client" else "")
            paras = [(label, 18, DISPLAY, ORANGE if b["role"] == "client" else INK, True)]
            if p.get("archetype"):
                paras.append((p["archetype"], 10, TEXT, MUTED, True))
            paras.append((_clip(p.get("line") or auto.get("auto_line") or "Not enough data yet.", 160), 13, DISPLAY, INK2, False))
            paras.append(("WHERE THEY'RE WEAK", 9, TEXT, MUTED, True))
            paras += [("•  " + _clip(x_, 110), 11, TEXT, INK2, False) for x_ in weak[:3]] or [("–", 11, TEXT, FAINT, False)]
            if b["role"] == "competitor":
                paras.append(("HOW TO BEAT THEM", 9, TEXT, MUTED, True))
                paras += [("•  " + _clip(x_, 110), 11, TEXT, INK2, False) for x_ in beat[:3]] or [("To be written by the strategist.", 11, TEXT, FAINT, False)]
            _text(s, x + Inches(0.3), Inches(2.25), w - Inches(0.6), Inches(4.4), paras)

    # 5. Opportunities: the strategist's "what we'd do" lines, then each rival's "how to beat them"
    ops = [(f.get("title"), f["action"].strip()) for f in findings if (f.get("action") or "").strip()]
    ops += [(f"Against {b['name']}", x_) for b in brands if b["role"] == "competitor" for x_ in ((b.get("profile") or {}).get("beat") or [])]
    s = prs.slides.add_slide(blank)
    _header(s, "Opportunities", "Where paid media and creators can win")
    _card(s, M, Inches(1.95), W - 2 * M, Inches(4.95))
    if ops:
        paras = []
        for n, (head, body) in enumerate(ops[:7], 1):
            paras.append([(f"{n}.  ", 13, DISPLAY, ORANGE, True), (_clip(body, 150), 13, DISPLAY, INK, True)])
            paras.append((_clip(head, 120), 10, TEXT, MUTED, False))
    else:
        paras = [("None written yet. Add them in the brief’s “What we’d do” boxes or each rival’s “How to beat them”.", 14, TEXT, MUTED, False)]
    _text(s, M + Inches(0.4), Inches(2.3), W - 2 * M - Inches(0.8), Inches(4.3), paras)

    # 6. Method
    s = prs.slides.add_slide(blank)
    _header(s, "Method", "Where the numbers come from")
    _card(s, M, Inches(1.95), W - 2 * M, Inches(4.95))
    notes = list(dict.fromkeys(f["note"] for f in findings if f.get("note")))
    paras = [(f"Data collected to {as_of}" + (f". {brief['origin']}" if brief.get("origin") else "") + ".", 12, TEXT, INK2, False),
             ("Sources: " + ", ".join(sorted({f.get('source') for f in findings if f.get('source')})) + ".", 12, TEXT, INK2, False),
             ("Public ad libraries and public Instagram data only. Neither Meta nor Google publishes spend or impressions for "
              "commercial ads in India, so every number is a count of ads, creatives, views or posts.", 12, TEXT, INK2, False),
             ("NOTES", 9, TEXT, MUTED, True)]
    paras += [("•  " + _clip(n_, 140), 11, TEXT, INK2, False) for n_ in notes[:6]]
    _text(s, M + Inches(0.4), Inches(2.3), W - 2 * M - Inches(0.8), Inches(4.3), paras)

    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()

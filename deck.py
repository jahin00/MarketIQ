#!/usr/bin/env python3
"""MarketIQ deck generator (Phase 3).

Renders brief.deck_slides() — insight-sentence titles, source + tier
footer on every slide, definitions/limitations appendix — from the
bundled observations only. Uploaded files never enter the deck.
Returns PPTX bytes. Slide text lives in brief.py so it is testable
without python-pptx installed.
"""
import io

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import analytics2 as B
import brief as BR

plt.rcParams.update({"font.size": 11, "axes.edgecolor": "#999999",
                     "axes.labelcolor": "#222222", "text.color": "#222222",
                     "xtick.color": "#333333", "ytick.color": "#333333"})


def _save(fig):
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", transparent=True)
    plt.close(fig)
    buf.seek(0)
    return buf


def _chart_share_hhi(obs):
    sh = B.shares(obs)
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(10.6, 4.2), dpi=200,
                                  gridspec_kw={"width_ratios": [1.7, 1]})
    for op in B.OPERATORS:
        d = sh[sh.Operator == op]
        ax.plot(d["as_of"], d["Share % (operator-sum base)"], marker="o",
                ms=5, lw=1.6, color=BR.OKABE_ITO[op], label=op)
        last = d.iloc[-1]
        ax.annotate(f"{op} {last['Share % (operator-sum base)']:.1f}%",
                    (last["as_of"], last["Share % (operator-sum base)"]),
                    textcoords="offset points", xytext=(6, 0),
                    color=BR.OKABE_ITO[op], fontweight="bold", fontsize=10)
    ax.set_ylabel("Subscriber share % (operator-sum base)")
    ax.set_title("Share at observed dates only", fontsize=12)
    ax.grid(axis="y", color="#E7E7E7")
    ax.spines[["top", "right"]].set_visible(False)
    hhi = B.hhi_subscribers(obs)
    ax2.plot(hhi["as_of"], hhi["HHI"], marker="o", ms=5, lw=1.6,
             color="#222222")
    for _, r in hhi.iterrows():
        ax2.annotate(f"{r['HHI (display, nearest 10)']:,}",
                     (r["as_of"], r["HHI"]), textcoords="offset points",
                     xytext=(0, 7), ha="center", fontsize=9)
    ax2.set_ylabel("Subscriber HHI")
    ax2.set_title("HHI (nearest 10)", fontsize=12)
    ax2.grid(axis="y", color="#E7E7E7")
    ax2.spines[["top", "right"]].set_visible(False)
    fig.autofmt_xdate(rotation=30)
    return _save(fig)


def _chart_net_adds(obs):
    na = B.net_adds(obs)
    na = na[na.Operator.isin(B.OPERATORS)].copy()
    periods = B.subscriber_periods(obs)
    as_of = {p: pd.Timestamp(B._sel(obs, "subscribers_btrc", period=p)
                             ["as_of"].iloc[0]) for p in periods}
    fig, axes = plt.subplots(2, 2, figsize=(10.6, 4.6), dpi=200,
                             sharex=True, sharey=True)
    for ax, op in zip(axes.flat, B.OPERATORS):
        d = na[na.Operator == op]
        for _, r in d.iterrows():
            start, end = as_of[r["From"]], as_of[r["To"]]
            mid = start + (end - start) / 2
            width = (end - start).days * 0.82
            val = r["Net adds per month (mn)"]
            ax.bar(mid, val, width=width, color=BR.OKABE_ITO[op],
                   edgecolor="#222222", linewidth=0.5)
            ax.errorbar(mid, val,
                        yerr=[[val - r["Per-month interval lo (mn)"]],
                              [r["Per-month interval hi (mn)"] - val]],
                        color="#222222", capsize=2, lw=0.9)
        ax.axhline(0, color="#666666", lw=0.9)
        ax.set_title(op, fontsize=12, color=BR.OKABE_ITO[op],
                     fontweight="bold")
        ax.grid(axis="y", color="#E7E7E7")
        ax.spines[["top", "right"]].set_visible(False)
    fig.supylabel("Net additions per month (mn); whiskers = bound interval")
    fig.autofmt_xdate(rotation=30)
    return _save(fig)


def _chart_gap(obs):
    fig, ax = plt.subplots(figsize=(10.6, 4.2), dpi=200)
    labels = []
    y = 0
    for fy in ("FY2024", "FY2025"):
        gap = B.revenue_subscriber_gap(obs, fy)
        for _, r in gap.iterrows():
            sub, rev = r["Subscriber share % (3-op)"], r["Revenue share % (3-op)"]
            ax.plot([sub, rev], [y, y], color=BR.OKABE_ITO[r["Operator"]],
                    lw=3, solid_capstyle="round", zorder=1)
            ax.scatter([sub], [y], s=90, facecolor="white",
                       edgecolor=BR.OKABE_ITO[r["Operator"]], lw=2, zorder=2)
            ax.scatter([rev], [y], s=90, color=BR.OKABE_ITO[r["Operator"]],
                       zorder=2)
            ax.annotate(f"{sub:.1f}%", (sub, y), xytext=(0, 9),
                        textcoords="offset points", ha="center", fontsize=9)
            ax.annotate(f"{rev:.1f}% ({r['Gap (pp)']:+.2f} pp)", (rev, y),
                        xytext=(0, -16), textcoords="offset points",
                        ha="center", fontsize=9, fontweight="bold")
            labels.append(f"{r['Operator']} {fy}")
            y += 1
        y += 0.6
    ax.set_yticks(range(len(labels)))
    # rebuild tick positions matching the y sequence above
    ticks, yy = [], 0
    for fy in ("FY2024", "FY2025"):
        for _ in B.BIG3:
            ticks.append(yy); yy += 1
        yy += 0.6
    ax.set_yticks(ticks)
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlabel("Share % — open circle: subscribers, filled circle: revenue (same 3-operator base)")
    ax.grid(axis="x", color="#E7E7E7")
    ax.spines[["top", "right"]].set_visible(False)
    return _save(fig)


def _chart_bridge(obs):
    bridge, t_from, t_to = B.revenue_bridge2(obs)
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(10.6, 4.2), dpi=200,
                                  gridspec_kw={"width_ratios": [1.35, 1]})
    labels = ["FY2024\nBig-3"] + list(bridge["Operator"]) + ["FY2025\nBig-3"]
    values = [t_from] + list(bridge["Change (BDT bn)"]) + [t_to]
    running = t_from
    bottoms, heights, colours = [], [], []
    for i, v in enumerate(values):
        if i == 0 or i == len(values) - 1:
            bottoms.append(0); heights.append(v); colours.append("#222222")
        else:
            bottoms.append(min(running, running + v)); heights.append(abs(v))
            colours.append(BR.OKABE_ITO[labels[i]])
            running += v
    ax.bar(labels, heights, bottom=bottoms, color=colours,
           edgecolor="#222222", linewidth=0.5)
    for i, v in enumerate(values):
        ax.annotate(f"{v:+.2f}" if 0 < i < len(values) - 1 else f"{v:.2f}",
                    (i, bottoms[i] + heights[i]), xytext=(0, 5),
                    textcoords="offset points", ha="center",
                    fontweight="bold", fontsize=10)
    ax.set_ylabel("BDT bn")
    ax.set_title("Big-3 reported revenue bridge", fontsize=12)
    ax.set_ylim(300, 325)
    ax.grid(axis="y", color="#E7E7E7")
    ax.spines[["top", "right"]].set_visible(False)
    gp = bridge[bridge.Operator == "Grameenphone"].iloc[0]
    parts = [("Volume", gp["Volume effect (BDT bn)"]),
             ("Price", gp["Price effect (BDT bn)"]),
             ("Residual", gp["Residual (BDT bn)"])]
    run = 0
    for i, (name, v) in enumerate(parts):
        ax2.bar(name, abs(v), bottom=min(run, run + v),
                color=["#0072B2", "#D55E00", "#999999"][i],
                edgecolor="#222222", linewidth=0.5)
        ax2.annotate(f"{v:+.2f}", (i, max(run, run + v)), xytext=(0, 5),
                     textcoords="offset points", ha="center",
                     fontweight="bold", fontsize=10)
        run += v
    ax2.axhline(0, color="#666666", lw=0.9)
    ax2.set_title("GP split — not explanatory\n(residual shown, BDT bn)",
                  fontsize=12)
    ax2.grid(axis="y", color="#E7E7E7")
    ax2.spines[["top", "right"]].set_visible(False)
    return _save(fig)


def _chart_arpu(obs):
    panel_a, panel_b = B.arpu_panel_a(obs), B.arpu_panel_b(obs)
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(10.6, 4.2), dpi=200)
    svc = panel_a[panel_a.Definition.str.startswith("Service")]
    for op, d in svc.groupby("Operator"):
        ax.plot(d["Period"], d["Reported ARPU (BDT/month)"], marker="o",
                lw=1.8, color=BR.OKABE_ITO[op], label=op)
        for _, r in d.iterrows():
            ax.annotate(f"{r['Reported ARPU (BDT/month)']:.0f}",
                        (r["Period"], r["Reported ARPU (BDT/month)"]),
                        xytext=(0, 7), textcoords="offset points",
                        ha="center", fontsize=9)
    ax.set_title("Panel A: Service ARPU (own definition)", fontsize=12)
    ax.set_ylabel("BDT / month")
    ax.legend(frameon=False, fontsize=9)
    ax.grid(axis="y", color="#E7E7E7")
    ax.spines[["top", "right"]].set_visible(False)
    periods = ["FY2024", "FY2025", "Q3 2026"]
    width = 0.24
    for i, op in enumerate(B.BIG3):
        vals = [panel_b[(panel_b.Operator == op) & (panel_b.Period == p)]
                ["Proxy (BDT/month)"].iloc[0]
                if len(panel_b[(panel_b.Operator == op)
                               & (panel_b.Period == p)]) else float("nan")
                for p in periods]
        x = [j + (i - 1) * width for j in range(len(periods))]
        ax2.bar(x, vals, width=width, color=BR.OKABE_ITO[op], label=op)
        for xi, v in zip(x, vals):
            if pd.notna(v):
                ax2.annotate(f"{v:.0f}", (xi, v), xytext=(0, 4),
                             textcoords="offset points", ha="center",
                             fontsize=9)
    ax2.set_xticks(range(len(periods)))
    ax2.set_xticklabels(periods)
    ax2.set_title("Panel B: total-revenue proxy (not ARPU)", fontsize=12)
    ax2.legend(frameon=False, fontsize=9)
    ax2.grid(axis="y", color="#E7E7E7")
    ax2.spines[["top", "right"]].set_visible(False)
    return _save(fig)


def _chart_reconciliation(obs):
    rec = B.reconciliation(obs)
    fig, ax = plt.subplots(figsize=(10.6, 4.2), dpi=200)
    labels = [f"{r['Operator']} {r['Month']}" for _, r in rec.iterrows()]
    vals = rec["Difference % of BTRC"]
    ax.barh(labels, vals,
           color=[BR.OKABE_ITO[o] for o in rec["Operator"]],
           edgecolor="#222222", linewidth=0.5)
    for i, v in enumerate(vals):
        ax.annotate(f"{v:+.1f}%", (v, i), xytext=(5 if v >= 0 else -5, 0),
                    textcoords="offset points", va="center",
                    ha="left" if v >= 0 else "right", fontweight="bold")
    ax.axvline(0, color="#666666", lw=0.9)
    ax.set_xlabel("Company-reported minus BTRC, % of BTRC (definitions differ)")
    ax.grid(axis="x", color="#E7E7E7")
    ax.spines[["top", "right"]].set_visible(False)
    return _save(fig)


CHARTS = {"share_hhi": _chart_share_hhi, "net_adds": _chart_net_adds,
          "gap_dumbbell": _chart_gap, "bridge": _chart_bridge,
          "arpu_panels": _chart_arpu, "reconciliation": _chart_reconciliation}


def build_deck_bytes(obs=None):
    """PPTX bytes from bundled observations only (never uploads)."""
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.util import Inches, Pt

    obs = B.load_observations() if obs is None else obs
    slides = BR.deck_slides(obs)
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]
    dark = RGBColor(0x1A, 0x1A, 0x1A)
    muted = RGBColor(0x44, 0x44, 0x44)
    accent = RGBColor(0x00, 0x72, 0xB2)

    def textbox(s, x, y, w, h, text, size, bold=False, colour=dark,
                italic=False):
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        run = tf.paragraphs[0].add_run()
        run.text = text
        run.font.size, run.font.bold = Pt(size), bold
        run.font.italic, run.font.color.rgb = italic, colour
        return tb

    def bullets(s, items, top, size=16):
        tb = s.shapes.add_textbox(Inches(0.75), Inches(top),
                                  Inches(11.9), Inches(6.7 - top))
        tf = tb.text_frame
        tf.word_wrap = True
        for i, item in enumerate(items):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_after = Pt(10)
            run = p.add_run()
            run.text = "▪  " + item
            run.font.size, run.font.color.rgb = Pt(size), dark

    for spec in slides:
        s = prs.slides.add_slide(blank)
        if spec["kind"] == "title":
            textbox(s, 0.9, 1.7, 11.5, 1.9, spec["title"], 36, bold=True)
            textbox(s, 0.9, 3.6, 11.5, 0.9, spec["subtitle"], 20,
                    colour=accent)
            bullets(s, spec["bullets"], top=4.8, size=16)
        else:
            textbox(s, 0.6, 0.3, 12.1, 1.0, spec["title"], 24, bold=True)
            bar = s.shapes.add_shape(1, Inches(0.62), Inches(1.22),
                                     Inches(1.5), Inches(0.045))
            bar.fill.solid()
            bar.fill.fore_color.rgb = accent
            bar.line.fill.background()
            top = 1.4
            if spec.get("subtitle"):
                textbox(s, 0.6, top, 12.1, 0.45, spec["subtitle"], 14,
                        colour=muted)
                top += 0.5
            if spec["chart"]:
                s.shapes.add_picture(CHARTS[spec["chart"]](obs),
                                     Inches(1.15), Inches(top),
                                     width=Inches(11.0))
                bullets(s, spec["bullets"], top=top + 4.35, size=13)
            else:
                bullets(s, spec["bullets"], top=top + 0.2,
                        size=15 if spec["kind"] == "appendix" else 17)
        textbox(s, 0.6, 7.05, 12.1, 0.35, spec["footer"], 10.5,
                colour=muted, italic=True)

    out = io.BytesIO()
    prs.save(out)
    out.seek(0)
    return out.getvalue()

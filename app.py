#!/usr/bin/env python3
"""MarketIQ — Bangladesh mobile market intelligence on published data.

Phase 3 structure (sidebar sections):
  Market Brief | Subscribers | Money | Operators | Data & Methods |
  Upload & Check

Bundled charts and the deck are built only from data/observations.csv
(Phase 1 long format with bounds and source tiers; Phase 2 analytics in
analytics2.py). Uploaded files are checked in isolation in Upload &
Check, visibly UNVERIFIED, and never enter bundled charts or the deck.
Port 8503 (see .streamlit/config.toml and the launchers).
"""
import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import analytics as A
import analytics2 as B
import brief as BR
from file_ingest import detect_subscribers_file

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
st.set_page_config(page_title="MarketIQ", page_icon="📡", layout="wide")

# Accessible, theme-aware styling: system colours, no glass/gradients.
# KPI rows are capped at two columns so narrow screens never squeeze.
st.markdown("""<style>
.mq-kpi { border:1px solid rgba(128,128,128,.45); border-radius:10px;
  padding:12px 14px; margin-bottom:10px; }
.mq-kpi-label { font-size:12px; letter-spacing:.05em; text-transform:uppercase;
  opacity:.8; }
.mq-kpi-value { font-size:26px; font-weight:700; line-height:1.15; }
.mq-answer { border-left:4px solid #0072B2; padding:8px 14px; margin:10px 0;
  background:rgba(128,128,128,.08); border-radius:0 10px 10px 0; }
.mq-unverified { border:2px solid #D55E00; border-radius:10px;
  padding:12px 14px; margin:10px 0; font-weight:700; }
@media (max-width: 700px) {
  .mq-kpi-value { font-size:21px; }
  div[data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
  div[data-testid="stHorizontalBlock"] > div { min-width: 46%; }
}
</style>""", unsafe_allow_html=True)


# ------------------------------------------------------------------ data
def _mtime(*parts):
    try:
        return os.path.getmtime(os.path.join(BASE_DIR, *parts))
    except OSError:
        return 0


@st.cache_data
def load_obs(mtime):
    return B.load_observations()


@st.cache_data
def load_csv(name, mtime):
    return pd.read_csv(os.path.join(BASE_DIR, "data", name))


obs = load_obs(_mtime("data", "observations.csv"))


# ---------------------------------------------------------------- helpers
def fig_layout(fig, height=420, title=None):
    fig.update_layout(height=height, title=title, showlegend=False,
                      margin=dict(l=10, r=10, t=50 if title else 20, b=10),
                      font=dict(size=13))
    return fig


def chart_block(fig, caption, table, key, height=420):
    """Every chart: direct labels (in the figure), takeaway caption,
    and a show-data-table toggle. Nothing is hover-only."""
    st.plotly_chart(fig_layout(fig, height), use_container_width=True,
                    key=f"chart_{key}")
    st.caption(caption)
    if st.toggle("Show data table", key=f"table_{key}"):
        st.dataframe(table, use_container_width=True, hide_index=True)


def kpi_row(kpis):
    """Max two KPI columns per row at any width (mobile rule)."""
    for i in range(0, len(kpis), 2):
        cols = st.columns(2)
        for col, kpi in zip(cols, kpis[i:i + 2]):
            col.markdown(
                f'<div class="mq-kpi"><div class="mq-kpi-label">{kpi["label"]}'
                f'</div><div class="mq-kpi-value">{kpi["value"]}</div>'
                f'<div>{kpi["sub"]}</div></div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown("## 📡 MarketIQ")
    section = st.radio("Section", ["Market Brief", "Subscribers", "Money",
                                   "Operators", "Data & Methods",
                                   "Upload & Check"], key="mq_section")
    st.divider()
    st.caption(f"Bundled data as of: {BR.DATA_AS_OF}. Source tiers: "
               "T1 primary archived · T2 exact press/company · "
               "T3 rounded/floor press · T4 derived. No observation is "
               "T1 yet; collection is manual.")
    st.caption("Uploaded files are checked separately as UNVERIFIED and "
               "never change bundled charts or the deck.")

# ================================================================ BRIEF
if section == "Market Brief":
    brief = BR.market_brief(obs)
    st.title("Market Brief — Bangladesh mobile market")
    st.caption("Three questions answered from published BTRC and operator "
               "data, with the worst input tier on every headline number.")
    kpi_row(brief["kpis"])
    for ans in brief["answers"]:
        st.markdown(
            f'<div class="mq-answer"><b>{ans["question"]}</b><br>'
            f'{ans["headline"]}<br><span>{ans["detail"]}</span></div>',
            unsafe_allow_html=True)
    st.subheader(f"What changed since {brief['previous_period']} "
                 f"(→ {brief['latest_period']})")
    for line in brief["what_changed"]:
        st.markdown(f"- {line}")
    st.subheader("Guarded commentary")
    for line in B.commentary(obs):
        st.markdown(f"- {line}")
    st.subheader("Deck")
    try:
        import deck as deck_mod
        st.download_button(
            "⬇ Executive deck (.pptx) — bundled data only",
            deck_mod.build_deck_bytes(obs), "marketiq_deck.pptx",
            "application/vnd.openxmlformats-officedocument.presentationml.presentation")
        st.caption("10 slides: insight titles, source + tier footer on "
                   "every slide, limitations and sources appendix.")
    except ImportError:
        st.warning("Deck generation needs python-pptx: pip install python-pptx")

# =========================================================== SUBSCRIBERS
elif section == "Subscribers":
    st.title("Subscribers")
    sh = B.shares(obs)
    fig = go.Figure()
    for op in B.OPERATORS:
        d = sh[sh.Operator == op]
        fig.add_scatter(x=d["as_of"], y=d["Share % (operator-sum base)"],
                        mode="lines+markers+text", name=op,
                        line=dict(color=BR.OKABE_ITO[op], width=2),
                        marker=dict(size=8, color=BR.OKABE_ITO[op]),
                        text=[f"{op} {v:.1f}%" if i == len(d) - 1 else ""
                              for i, v in enumerate(
                                  d["Share % (operator-sum base)"])],
                        textposition="middle right",
                        textfont=dict(color=BR.OKABE_ITO[op], size=13))
    fig.update_yaxes(title="Subscriber share % (operator-sum base)")
    fig.update_xaxes(title="Observation date (true dates; gaps are real)")
    chart_block(fig, "Takeaway: Grameenphone holds about 45.5% and "
                     "Banglalink about 19.9% in Sep 2026. Markers are the "
                     "8 published snapshots on a true date axis; straight "
                     "segments only connect observations — nothing is "
                     "interpolated between them.",
                sh.drop(columns=["as_of"]), "share")

    st.subheader("Net additions per month (bar width = snapshot gap)")
    op_sel = st.selectbox("Operator", B.OPERATORS, key="mq_na_op")
    na = B.net_adds(obs)
    d = na[na.Operator == op_sel].copy()
    as_of = {p: pd.Timestamp(B._sel(obs, "subscribers_btrc", period=p)
                             ["as_of"].iloc[0])
             for p in B.subscriber_periods(obs)}
    d["mid"] = [as_of[a] + (as_of[b] - as_of[a]) / 2
                for a, b in zip(d["From"], d["To"])]
    d["width_ms"] = [(as_of[b] - as_of[a]).days * 0.82 * 86400000
                     for a, b in zip(d["From"], d["To"])]
    fig = go.Figure(go.Bar(
        x=d["mid"], y=d["Net adds per month (mn)"], width=d["width_ms"],
        marker=dict(color=BR.OKABE_ITO[op_sel],
                    line=dict(color="#222222", width=1)),
        error_y=dict(type="data", symmetric=False,
                     array=d["Per-month interval hi (mn)"]
                     - d["Net adds per month (mn)"],
                     arrayminus=d["Net adds per month (mn)"]
                     - d["Per-month interval lo (mn)"]),
        text=[f"{v:+.3f}" for v in d["Net adds per month (mn)"]],
        textposition="outside"))
    fig.add_hline(y=0, line_color="#666666")
    fig.update_yaxes(title="Net additions per month (mn)")
    fig.update_xaxes(title="Interval midpoint (width ∝ gap months)")
    chart_block(fig, f"Takeaway: {op_sel} momentum is read per month, not "
                     "per snapshot — a 12-month bar and a 1-month bar are "
                     "not comparable raw. Whiskers are the bound-derived "
                     "interval; annualised growth is shown in the table "
                     "only for gaps of 6+ months.",
                na, "net_adds")

    st.subheader("Concentration: HHI and effective competitors")
    hhi = B.hhi_subscribers(obs)
    fig = go.Figure()
    fig.add_scatter(x=hhi["as_of"], y=hhi["HHI"], mode="lines+markers+text",
                    line=dict(color="#222222", width=2),
                    marker=dict(size=8, color="#222222"),
                    text=[f"{v:,}" for v in hhi["HHI (display, nearest 10)"]],
                    textposition="top center")
    fig.update_yaxes(title="Subscriber HHI (4 operators)")
    fig.update_xaxes(title="Observation date")
    chart_block(fig, "Takeaway: HHI stays in a narrow band (exact "
                     "3,332–3,444) — concentration is broadly flat at "
                     "about 2.9 effective competitors. Labels round to "
                     "the nearest 10; exact values are in the table.",
                hhi.drop(columns=["as_of"]), "hhi")
    rev_hhi = B.hhi_revenue(obs)
    fig = go.Figure(go.Bar(
        x=rev_hhi["Period"], y=rev_hhi["HHI"],
        marker=dict(color="#0072B2", line=dict(color="#222222", width=1)),
        text=[f"{v:,}" for v in rev_hhi["HHI (display, nearest 10)"]],
        textposition="outside"))
    fig.update_yaxes(title="Big-3 reported-revenue HHI")
    chart_block(fig, "Takeaway: revenue is more concentrated than "
                     "subscribers (HHI about 3,820–3,870, 2.6 effective "
                     "competitors). Two fiscal years only — bars, not a "
                     "trend. Teletalk publishes no financials.",
                rev_hhi, "rev_hhi", height=340)
    st.subheader("Share movement (percentage points)")
    st.dataframe(B.share_movement(obs), use_container_width=True,
                 hide_index=True)
    st.markdown("**Events log (verified in local evidence only)**")
    st.dataframe(B.load_events(), use_container_width=True, hide_index=True)
    st.caption("Unverified event rows are filtered out and not claimed.")

# ================================================================= MONEY
elif section == "Money":
    st.title("Money")
    st.subheader("Revenue share vs subscriber share (dumbbell)")
    fig = go.Figure()
    labels, ticks, y = [], [], 0
    for fy in ("FY2024", "FY2025"):
        gap = B.revenue_subscriber_gap(obs, fy)
        for _, r in gap.iterrows():
            sub = r["Subscriber share % (3-op)"]
            rev = r["Revenue share % (3-op)"]
            colour = BR.OKABE_ITO[r["Operator"]]
            fig.add_scatter(x=[sub, rev], y=[y, y], mode="lines",
                            line=dict(color=colour, width=5),
                            hoverinfo="skip")
            fig.add_scatter(x=[sub], y=[y], mode="markers+text",
                            marker=dict(size=13, color="white",
                                        line=dict(color=colour, width=3)),
                            text=[f"{sub:.1f}%"], textposition="top center")
            fig.add_scatter(x=[rev], y=[y], mode="markers+text",
                            marker=dict(size=13, color=colour),
                            text=[f"{rev:.1f}% ({r['Gap (pp)']:+.2f} pp)"],
                            textposition="bottom center")
            labels.append(f"{r['Operator']} {fy}")
            ticks.append(y)
            y += 1
        y += 0.6
    fig.update_yaxes(tickvals=ticks, ticktext=labels, autorange="reversed")
    fig.update_xaxes(title="Share % — open: subscribers, filled: revenue "
                           "(same 3-operator base)")
    gap_table = pd.concat([B.revenue_subscriber_gap(obs, "FY2024"),
                           B.revenue_subscriber_gap(obs, "FY2025")])
    chart_block(fig, "Takeaway: Grameenphone captures revenue share above "
                     "its subscriber share in both years (+3.27 pp FY2024, "
                     "+3.36 pp FY2025); Banglalink below (−3.10, −3.14 pp). "
                     "Gaps sum to zero — this is revenue capture, not a "
                     "customer-quality claim.",
                gap_table, "gap", height=460)

    st.subheader("Big-3 reported revenue bridge FY2024 → FY2025")
    bridge, t_from, t_to = B.revenue_bridge2(obs)
    labels = ["FY2024 Big-3"] + list(bridge["Operator"]) + ["FY2025 Big-3"]
    fig = go.Figure(go.Waterfall(
        x=labels, measure=["absolute", "relative", "relative", "relative",
                           "total"],
        y=[t_from] + list(bridge["Change (BDT bn)"]) + [t_to],
        text=[f"{t_from:.2f}"] + [f"{v:+.2f}" for v in
                                  bridge["Change (BDT bn)"]]
        + [f"{t_to:.2f}"],
        textposition="outside",
        increasing=dict(marker=dict(color="#009E73")),
        decreasing=dict(marker=dict(color="#D55E00")),
        totals=dict(marker=dict(color="#222222"))))
    fig.update_yaxes(title="BDT bn", range=[300, 326])
    chart_block(fig, "Takeaway: Big-3 reported revenue fell BDT 3.77 bn "
                     "(317.65 → 313.88 bn); Banglalink −3.80 bn accounts "
                     "for the fall, Robi +0.42 bn offsets part of it. "
                     "Teletalk publishes no financials, so this is not "
                     "revenue including Teletalk.",
                bridge, "bridge")

    gp = bridge[bridge.Operator == "Grameenphone"].iloc[0]
    fig = go.Figure(go.Waterfall(
        x=["Volume effect", "Price effect", "Residual", "GP change"],
        measure=["relative", "relative", "relative", "total"],
        y=[gp["Volume effect (BDT bn)"], gp["Price effect (BDT bn)"],
           gp["Residual (BDT bn)"], gp["Change (BDT bn)"]],
        text=[f"{gp['Volume effect (BDT bn)']:+.2f}",
              f"{gp['Price effect (BDT bn)']:+.2f}",
              f"{gp['Residual (BDT bn)']:+.2f}",
              f"{gp['Change (BDT bn)']:+.2f}"],
        textposition="outside",
        increasing=dict(marker=dict(color="#0072B2")),
        decreasing=dict(marker=dict(color="#D55E00")),
        totals=dict(marker=dict(color="#222222"))))
    fig.update_yaxes(title="BDT bn")
    chart_block(fig, "Takeaway: the Grameenphone midpoint price/volume "
                     "split leaves a +1.84 bn residual against a −0.39 bn "
                     "reported change, so it is marked NOT explanatory. "
                     "Robi and Banglalink are not decomposable on "
                     "published ARPU (see table above).",
                bridge[["Operator", "Volume effect (BDT bn)",
                        "Price effect (BDT bn)", "Residual (BDT bn)",
                        "Decomposition"]], "gp_split", height=380)

    st.subheader("ARPU Panel A — reported, by definition "
                 "(within-operator only)")
    panel_a = B.arpu_panel_a(obs)
    svc = panel_a[panel_a.Definition.str.startswith("Service")]
    fig = go.Figure()
    for op, d in svc.groupby("Operator"):
        fig.add_scatter(x=d["Period"],
                        y=d["Reported ARPU (BDT/month)"],
                        mode="lines+markers+text", name=op,
                        line=dict(color=BR.OKABE_ITO[op], width=2),
                        marker=dict(size=8, color=BR.OKABE_ITO[op]),
                        text=[f"{op} {v:.0f}" if i == len(d) - 1 else f"{v:.0f}"
                              for i, v in enumerate(
                                  d["Reported ARPU (BDT/month)"])],
                        textposition="top center")
    fig.update_yaxes(title="Service ARPU (BDT/month, operator definition)")
    chart_block(fig, "Takeaway: Service ARPU is each operator's own "
                     "definition — read the trend within an operator, "
                     "never rank across operators. Annual ARPU is a "
                     "different measure (table).",
                panel_a, "arpu_a", height=380)

    st.subheader("ARPU Panel B — like-for-like total-revenue proxy")
    panel_b = B.arpu_panel_b(obs)
    fig = go.Figure()
    for op in B.BIG3:
        d = panel_b[panel_b.Operator == op]
        fig.add_bar(x=d["Period"], y=d["Proxy (BDT/month)"], name=op,
                    marker=dict(color=BR.OKABE_ITO[op],
                                line=dict(color="#222222", width=1)),
                    text=[f"{op} {v:.0f}" for v in d["Proxy (BDT/month)"]],
                    textposition="outside")
    fig.update_layout(barmode="group")
    fig.update_yaxes(title="Proxy BDT/month (total revenue / mean BTRC "
                           "subscribers / months)")
    chart_block(fig, "Takeaway: the proxy uses one basis for all three "
                     "operators and sits 1.00–1.05× the published figure "
                     "where both exist. It is labelled a proxy, never "
                     "ARPU; Banglalink publishes no ARPU to compare.",
                panel_b, "arpu_b", height=380)

# ============================================================= OPERATORS
elif section == "Operators":
    st.title("Operators")
    st.subheader("Rank matrix (raw values + per-metric ranks)")
    st.dataframe(B.rank_matrix(obs), use_container_width=True,
                 hide_index=True)
    st.caption("No blended single score. Teletalk financials stay blank; "
               "EBITDA margin periods differ across operators, so it "
               "carries no rank. Revenue share is on the 3-operator base "
               "that publishes financials.")
    st.subheader("BTRC vs company-reported subscribers")
    rec = B.reconciliation(obs)
    fig = go.Figure(go.Bar(
        y=[f"{r['Operator']} {r['Month']}" for _, r in rec.iterrows()],
        x=rec["Difference % of BTRC"], orientation="h",
        marker=dict(color=[BR.OKABE_ITO[o] for o in rec["Operator"]],
                    line=dict(color="#222222", width=1)),
        text=[f"{v:+.1f}%" for v in rec["Difference % of BTRC"]],
        textposition="outside"))
    fig.add_vline(x=0, line_color="#666666")
    fig.update_xaxes(title="Company-reported minus BTRC, % of BTRC")
    chart_block(fig, "Takeaway: Banglalink's VEON-reported base sits "
                     "−8.3% below BTRC in Dec 2025 — a definition gap, "
                     "shown and never adjusted. Robi matches BTRC; "
                     "Grameenphone sits slightly below.",
                rec, "reconciliation", height=420)

    st.subheader("Operator detail")
    op_sel = st.selectbox("Operator", B.OPERATORS, key="mq_op_detail")
    sh = B.shares(obs)
    d = sh[sh.Operator == op_sel]
    fig = go.Figure(go.Scatter(
        x=d["as_of"], y=d["Subscribers (mn)"],
        mode="lines+markers+text",
        line=dict(color=BR.OKABE_ITO[op_sel], width=2),
        marker=dict(size=8, color=BR.OKABE_ITO[op_sel]),
        text=[f"{v:.2f}" for v in d["Subscribers (mn)"]],
        textposition="top center"))
    fig.update_yaxes(title=f"{op_sel} subscribers (mn, BTRC)")
    fig.update_xaxes(title="Observation date")
    chart_block(fig, f"Takeaway: {op_sel} at the 8 published snapshots; "
                     "segments connect observations only.",
                d.drop(columns=["as_of"]), "op_detail", height=380)
    fin_rows = obs[(obs.entity == op_sel)
                   & (obs.metric_id != "subscribers_btrc")].copy()
    if len(fin_rows):
        st.markdown(f"**{op_sel} financial observations (bundled)**")
        st.dataframe(fin_rows[["period_label", "metric_id", "value", "unit",
                               "value_type", "tier", "source_id"]],
                     use_container_width=True, hide_index=True)
    else:
        st.info(f"{op_sel} publishes no financials in the collected "
                "sources; subscriber data only.")

# ========================================================= DATA & METHODS
elif section == "Data & Methods":
    st.title("Data & Methods")
    st.subheader("Coverage: source tier by operator × period")
    cov = BR.coverage_matrix(obs)
    tier_num = {"T1": 1, "T2": 2, "T3": 3, "T4": 4, "missing": 0}
    z = [[tier_num[v] for v in row] for row in cov.values]
    fig = go.Figure(go.Heatmap(
        z=z, x=list(cov.columns), y=list(cov.index),
        text=cov.values, texttemplate="%{text}",
        colorscale=[[0, "#BBBBBB"], [0.25, "#56B4E9"], [0.5, "#009E73"],
                    [0.75, "#E69F00"], [1, "#D55E00"]],
        zmin=0, zmax=4, showscale=False))
    chart_block(fig, "Takeaway: most cells are T2 (exact press/company); "
                     "T3 marks rounded/floor press figures, T4 the one "
                     "derived cell (Teletalk Dec 2022), and the Dec 2022 "
                     "market total is missing because it was never "
                     "published as one figure. No cell is T1 yet.",
                cov.reset_index().rename(columns={"index": "Operator"}),
                "coverage", height=340)
    for tier, label in BR.TIER_LABEL.items():
        st.markdown(f"- **{label}**")

    st.subheader("Metric dictionary (data/metrics.csv)")
    st.dataframe(load_csv("metrics.csv", _mtime("data", "metrics.csv")),
                 use_container_width=True, hide_index=True)
    st.subheader("Sources (data/sources.csv)")
    st.dataframe(load_csv("sources.csv", _mtime("data", "sources.csv")),
                 use_container_width=True, hide_index=True)

    st.subheader("Validation report")
    try:
        import validate as V
        data_dir = os.path.join(BASE_DIR, "data")
        raw_obs = V.load_csv(os.path.join(data_dir, "observations.csv"))
        report = V.validate(raw_obs,
                            V.load_csv(os.path.join(data_dir, "sources.csv")),
                            V.load_csv(os.path.join(data_dir, "metrics.csv")))
        st.markdown(f"**{len(raw_obs)} observations · "
                    f"{len(report.errors)} error(s) · "
                    f"{len(report.warnings)} warning(s) · "
                    f"{len(report.infos)} info**")
        for line in report.render().splitlines()[:-1]:
            st.markdown(f"- {line}")
    except Exception as e:
        st.warning(f"Validation summary unavailable: {e}")

    st.subheader("Revision log")
    raw = pd.read_csv(os.path.join(BASE_DIR, "data", "observations.csv"))
    superseded = raw[raw["obs_id"].isin(
        set(raw["supersedes_obs_id"].dropna()))]
    st.markdown(f"Append-only store: {len(raw)} rows, "
                f"{len(raw) - len(superseded)} current chain heads, "
                f"{len(superseded)} superseded revision(s). Corrections "
                "are new rows pointing at the row they replace; nothing "
                "is overwritten.")
    if len(superseded):
        st.dataframe(superseded, use_container_width=True, hide_index=True)
    changelog = os.path.join(BASE_DIR, "data", "CHANGELOG_DATA.md")
    if os.path.exists(changelog):
        with st.expander("Data changelog"):
            st.markdown(open(changelog, encoding="utf-8").read())

    st.subheader("Limitations — what the data cannot support")
    for name, why in A.UNSUPPORTED_METRICS:
        st.markdown(f"- **{name}.** {why}")
    st.markdown("- **Definitions.** BTRC counts biometrically verified "
                "connections active in the preceding 90 days — "
                "subscriptions, not unique people. Company-reported "
                "bases use each operator's own definition.")
    st.markdown("- **Irregular snapshots.** 8 subscriber periods "
                "(Dec 2021–Sep 2026); nothing is interpolated between "
                "them, and annualised growth is shown only for gaps of "
                "6+ months.")
    st.markdown("- **Known discrepancies stay visible.** Dec 2024 "
                "operator sum 187.86 mn vs reported total 187.5 mn "
                "(source rounding); Dec 2022 total missing; Grameenphone "
                "Dec 2022 is a floor.")
    with st.expander("Full methodology (generated)"):
        try:
            subs = pd.read_csv(os.path.join(
                BASE_DIR, "data", "subscribers_by_operator.csv"))
            fin = pd.read_csv(os.path.join(
                BASE_DIR, "data", "operator_financials.csv"))
            st.markdown(A.methodology_markdown(A.prep_subs(subs), fin))
        except Exception as e:
            st.warning(f"Methodology generation unavailable: {e}")

# ========================================================== UPLOAD & CHECK
else:
    st.title("Upload & Check")
    st.markdown('<div class="mq-unverified">UNVERIFIED — uploaded files '
                'are checked here in isolation. They never replace, merge '
                'into, or annotate the bundled data, charts, or deck.'
                '</div>', unsafe_allow_html=True)
    up = st.file_uploader(
        "Upload a subscribers file (CSV or Excel — BTRC format "
        "auto-detected)", type=["csv", "xlsx", "xls"], key="mq_upload")
    if up is None:
        st.info("No file uploaded. Bundled sections are unaffected either "
                "way; use this page to sanity-check a new BTRC extract "
                "before adding it through add_observation.py with a "
                "source and tier.")
        st.json(BR.partition_upload(None))
    else:
        try:
            frame, report = detect_subscribers_file(up.getvalue(), up.name)
        except Exception as e:
            st.error(f"Could not detect that file: {e}")
            frame = None
        if frame is not None:
            part = BR.partition_upload(frame)
            st.warning(f"UNVERIFIED upload: {part['upload_rows']} period(s) "
                       f"detected ({report['periods'][0]} – "
                       f"{report['periods'][-1]}), header row "
                       f"{report['header_row']}. Bundled charts and deck "
                       "remain on data/observations.csv only.")
            with st.expander("Detection report"):
                st.write("Columns mapped:", report["columns_mapped"])
                if report["total_derived"]:
                    st.write("Total was missing/blank — derived as "
                             "operator sum (upload only).")
                if report["counts_converted_to_millions"]:
                    st.write("Raw counts converted to millions:",
                             report["counts_converted_to_millions"])
                if report["rows_dropped_bad_date"]:
                    st.write("Rows dropped (unparseable date):",
                             report["rows_dropped_bad_date"])
            st.dataframe(frame, use_container_width=True, hide_index=True)
            ops = ["grameenphone_mn", "robi_axiata_mn", "banglalink_mn",
                   "teletalk_mn"]
            check = frame.copy()
            check["operator_sum_mn"] = check[ops].sum(axis=1)
            check["gap_vs_total_mn"] = (check["operator_sum_mn"]
                                        - check["total_mn"])
            st.markdown("**Upload-only checks (UNVERIFIED)**")
            st.dataframe(check[["period", "operator_sum_mn", "total_mn",
                                "gap_vs_total_mn"]],
                         use_container_width=True, hide_index=True)
            st.caption("To promote a verified figure into the bundled "
                       "data, add it with add_observation.py together "
                       "with its source, tier and bounds — uploads are "
                       "never promoted automatically.")
            st.download_button("⬇ Normalised upload (.csv, UNVERIFIED)",
                               frame.to_csv(index=False),
                               "marketiq_upload_unverified.csv", "text/csv")

st.caption("MarketIQ — published BTRC and operator data only; gaps are "
           "declared, never filled. Sibling project TowerIQ uses "
           "synthetic tower data and shares no data with MarketIQ.")

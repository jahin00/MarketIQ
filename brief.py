#!/usr/bin/env python3
"""MarketIQ Phase 3 presentation logic — pure, Streamlit-free.

Everything the Market Brief page and the deck say is built here from
analytics2 outputs, so tests can check the words against the numbers
without a browser. Only verified claims (CLAIMS.md) appear; unverified
events never enter this module.
"""
import pandas as pd

import analytics2 as B

# Okabe-Ito colourblind-safe palette, one colour per operator everywhere.
OKABE_ITO = {
    "Grameenphone": "#0072B2",   # blue
    "Robi Axiata": "#D55E00",    # vermillion
    "Banglalink": "#009E73",     # bluish green
    "Teletalk": "#CC79A7",       # reddish purple
}
TIER_LABEL = {
    "T1": "T1 primary document, archived",
    "T2": "T2 press/company quoting exact figures",
    "T3": "T3 press rounded or floor figures",
    "T4": "T4 derived by MarketIQ",
}
DATA_AS_OF = "Subscribers Sep 2026; financials FY2025 + Q3 2026 where published"


def _fmt(x, dec=2):
    return "—" if pd.isna(x) else f"{x:,.{dec}f}"


def market_brief(obs):
    """Front-page answers + KPI strip + what changed, from analytics2."""
    periods = B.subscriber_periods(obs)
    latest, previous = periods[-1], periods[-2]
    sh = B.shares(obs)
    cur = sh[sh.Period == latest].set_index("Operator")
    leader = cur["Subscribers (mn)"].idxmax()
    published_total = cur["Published total (mn)"].iloc[0]
    total = (published_total if pd.notna(published_total)
             else cur["Operator sum (mn)"].iloc[0])
    total_tier = B._worst_tier(cur["Tier"])

    na = B.net_adds(obs)
    seg = na[(na.From == previous) & (na.To == latest)]
    ops_seg = seg[seg.Operator.isin(B.OPERATORS)]
    best = ops_seg.loc[ops_seg["Net additions (mn)"].idxmax()]
    market_row = seg[seg.Operator == "Market total (operator sum)"].iloc[0]
    move = B.share_movement(obs)
    move_seg = move[(move.From == previous) & (move.To == latest)] \
        .set_index("Operator")

    gap25 = B.revenue_subscriber_gap(obs, "FY2025").set_index("Operator")
    gap24 = B.revenue_subscriber_gap(obs, "FY2024").set_index("Operator")
    gp_gap = gap25.loc["Grameenphone", "Gap (pp)"]
    bl_gap = gap25.loc["Banglalink", "Gap (pp)"]
    bridge, rev_from, rev_to = B.revenue_bridge2(obs)

    hhi = B.hhi_subscribers(obs)
    h_first, h_last = hhi.iloc[0], hhi.iloc[-1]
    h_min, h_max = hhi["HHI"].min(), hhi["HHI"].max()

    kpis = [
        {"label": "Market subscribers", "value": f"{_fmt(total)} mn",
         "sub": f"{latest} · worst input tier {total_tier}"},
        {"label": f"Leader — {leader}",
         "value": f"{_fmt(cur.loc[leader, 'Subscribers (mn)'])} mn",
         "sub": (f"{_fmt(cur.loc[leader, 'Share % (operator-sum base)'], 1)}% share · "
                 f"{latest} · tier {cur.loc[leader, 'Tier']}")},
        {"label": "Concentration (HHI)",
         "value": f"{h_last['HHI (display, nearest 10)']:,}",
         "sub": (f"{h_last['Effective competitors']:.1f} effective competitors · "
                 f"{latest} · worst input tier {h_last['Worst input tier']}")},
        {"label": "Big-3 reported revenue",
         "value": f"BDT {_fmt(rev_to)} bn",
         "sub": (f"FY2025 (FY2024: BDT {_fmt(rev_from)} bn) · Teletalk "
                 "publishes none · worst input tier T3")},
    ]

    answers = [
        {"question": "Who is winning subscribers?",
         "headline": (f"{best['Operator']} added the most in the latest "
                      f"interval: {best['Net additions (mn)']:+.2f} mn "
                      f"({previous} → {latest}); {leader} still leads with "
                      f"{_fmt(cur.loc[leader, 'Share % (operator-sum base)'], 1)}% share."),
         "detail": ("Net additions per month, latest interval: " + "; ".join(
             f"{r['Operator']} {r['Net adds per month (mn)']:+.3f} mn/month"
             for _, r in ops_seg.iterrows()) +
             f". Share movement over the same {int(best['Gap (months)'])} months: "
             + "; ".join(f"{op} {move_seg.loc[op, 'Share movement (pp)']:+.2f} pp"
                         for op in B.OPERATORS) + ".")},
        {"question": "Who earns more or less than their subscriber share?",
         "headline": (f"Grameenphone revenue share sat {gp_gap:+.2f} pp above "
                      f"its subscriber share in FY2025 (index "
                      f"{gap25.loc['Grameenphone', 'Index (rev share / sub share)']:.3f}); "
                      f"Banglalink sat {bl_gap:+.2f} pp below (index "
                      f"{gap25.loc['Banglalink', 'Index (rev share / sub share)']:.3f})."),
         "detail": (f"Same 3-operator base on both sides (Teletalk publishes "
                    f"no financials). FY2024 gaps: Grameenphone "
                    f"{gap24.loc['Grameenphone', 'Gap (pp)']:+.2f} pp, Robi Axiata "
                    f"{gap24.loc['Robi Axiata', 'Gap (pp)']:+.2f} pp, Banglalink "
                    f"{gap24.loc['Banglalink', 'Gap (pp)']:+.2f} pp; gaps sum to "
                    f"zero in both years. Big-3 reported revenue moved "
                    f"BDT {_fmt(rev_from)} bn → BDT {_fmt(rev_to)} bn "
                    f"({rev_to - rev_from:+.2f} bn) FY2024 → FY2025.")},
        {"question": "How concentrated is the market, and is that changing?",
         "headline": (f"Concentration is broadly flat: subscriber HHI "
                      f"{h_last['HHI (display, nearest 10)']:,} in {latest} "
                      f"against {h_first['HHI (display, nearest 10)']:,} in "
                      f"{h_first['Period']}, about "
                      f"{h_last['Effective competitors']:.1f} effective competitors."),
         "detail": (f"HHI range across the {len(hhi)} observed periods: "
                    f"{h_min:,.0f}–{h_max:,.0f} (exact values; display rounds "
                    f"to the nearest 10). Big-3 reported-revenue HHI is higher "
                    f"than subscriber HHI; two fiscal years only, shown as "
                    f"bars, not a trend.")},
    ]

    what_changed = [
        f"Market (operator sum) {market_row['Net additions (mn)']:+.2f} mn "
        f"between {previous} and {latest} "
        f"({market_row['Net adds per month (mn)']:+.3f} mn/month over "
        f"{int(market_row['Gap (months)'])} months; worst input tier "
        f"{market_row['Worst input tier']}).",
    ] + [
        f"{r['Operator']}: {r['Net additions (mn)']:+.2f} mn "
        f"({r['Net adds per month (mn)']:+.3f} mn/month), share "
        f"{move_seg.loc[r['Operator'], 'Share movement (pp)']:+.2f} pp"
        + ("" if r['Distinguishable from zero']
           else ", not distinguishable from zero on the stated bounds")
        + f" ({previous} → {latest}, tier {r['Worst input tier']})."
        for _, r in ops_seg.iterrows()
    ]

    return {"latest_period": latest, "previous_period": previous,
            "kpis": kpis, "answers": answers, "what_changed": what_changed,
            "data_as_of": DATA_AS_OF}


def coverage_matrix(obs):
    """Operator x period source-tier matrix for BTRC subscribers."""
    d = obs[(obs.metric_id == "subscribers_btrc")
            & (obs.entity.isin(B.OPERATORS + ["Market total"]))]
    periods = B.subscriber_periods(obs)
    rows = {}
    for entity in B.OPERATORS + ["Market total"]:
        rows[entity] = {}
        for p in periods:
            cell = d[(d.entity == entity) & (d.period_label == p)]
            rows[entity][p] = cell["tier"].iloc[0] if len(cell) else "missing"
    return pd.DataFrame(rows).T.reindex(columns=periods)


def partition_upload(upload_df):
    """Uploads are checked in isolation. Bundled charts and the deck are
    built only from data/observations.csv; an upload never replaces,
    merges into, or annotates bundled data."""
    return {
        "upload_status": "UNVERIFIED",
        "upload_rows": 0 if upload_df is None else len(upload_df),
        "bundled_source": "data/observations.csv",
        "upload_included_in_bundled_charts": False,
        "upload_included_in_deck": False,
    }


def deck_slides(obs):
    """Slide content as data: insight title, bullets, chart key, footer.
    deck.py renders this; tests check the text directly."""
    brief = market_brief(obs)
    a = brief["answers"]
    hhi = B.hhi_subscribers(obs)
    h_last, h_first = hhi.iloc[-1], hhi.iloc[0]
    gap25 = B.revenue_subscriber_gap(obs, "FY2025").set_index("Operator")
    bridge, rev_from, rev_to = B.revenue_bridge2(obs)
    contrib = {r['Operator']: r['Change (BDT bn)'] for _, r in bridge.iterrows()}
    gp = bridge[bridge.Operator == "Grameenphone"].iloc[0]
    na = B.net_adds(obs)
    seg = na[(na.From == brief["previous_period"])
             & (na.To == brief["latest_period"])
             & (na.Operator.isin(B.OPERATORS))]
    best = seg.loc[seg["Net additions (mn)"].idxmax()]

    def foot(source, tier):
        return (f"Source: {source} · worst input tier {tier} · "
                f"data as of: {DATA_AS_OF} · MarketIQ bundled data only")

    slides = [
        {"kind": "title",
         "title": "Bangladesh mobile market: share, revenue capture, concentration",
         "subtitle": ("MarketIQ — published BTRC and operator-disclosure data, "
                      "with provenance and definition caveats on every slide"),
         "bullets": [f"Data as of: {DATA_AS_OF}.",
                     "Prepared by A. M. Jahin Ahnaf Tasin."],
         "chart": None,
         "footer": foot("BTRC via named press reports; GP/Robi/VEON disclosures", "T3")},
        {"kind": "brief",
         "title": "Three questions, answered from published data",
         "subtitle": None,
         "bullets": [f"{x['question']} {x['headline']}" for x in a],
         "chart": None,
         "footer": foot("BTRC subscriber snapshots; Big-3 reported revenue", "T3")},
        {"kind": "chart",
         "title": (f"Concentration is broadly flat: HHI "
                   f"{h_last['HHI (display, nearest 10)']:,} in "
                   f"{h_last['Period']}, about "
                   f"{h_last['Effective competitors']:.1f} effective competitors"),
         "subtitle": "Subscriber share on true observation dates; markers are observations, gaps are real",
         "bullets": [f"HHI {h_first['HHI (display, nearest 10)']:,} in "
                     f"{h_first['Period']} → "
                     f"{h_last['HHI (display, nearest 10)']:,} in "
                     f"{h_last['Period']} (display rounds to nearest 10)."],
         "chart": "share_hhi",
         "footer": foot("BTRC subscribers via named press reports", "T4")},
        {"kind": "chart",
         "title": (f"{best['Operator']} added the most subscribers in the "
                   f"latest interval ({best['Net additions (mn)']:+.2f} mn, "
                   f"{brief['previous_period']} → {brief['latest_period']})"),
         "subtitle": "Net additions per month; bar width is the gap between snapshots",
         "bullets": ["Intervals come from the stated value bounds; a change "
                     "whose interval includes zero is labelled not "
                     "distinguishable from zero in the app."],
         "chart": "net_adds",
         "footer": foot("BTRC subscribers via named press reports", "T4")},
        {"kind": "chart",
         "title": (f"Grameenphone captures revenue share "
                   f"{gap25.loc['Grameenphone', 'Gap (pp)']:+.2f} pp above its "
                   f"subscriber share; Banglalink "
                   f"{gap25.loc['Banglalink', 'Gap (pp)']:+.2f} pp below (FY2025)"),
         "subtitle": "Revenue share vs subscriber share, same 3-operator base; gaps sum to zero",
         "bullets": [f"Index (revenue share / subscriber share): Grameenphone "
                     f"{gap25.loc['Grameenphone', 'Index (rev share / sub share)']:.3f}, "
                     f"Robi Axiata {gap25.loc['Robi Axiata', 'Index (rev share / sub share)']:.3f}, "
                     f"Banglalink {gap25.loc['Banglalink', 'Index (rev share / sub share)']:.3f}."],
         "chart": "gap_dumbbell",
         "footer": foot("Big-3 reported revenue; Dec 2025 BTRC subscribers", "T3")},
        {"kind": "chart",
         "title": (f"Big-3 reported revenue fell BDT {abs(rev_to - rev_from):.2f} bn "
                   f"in FY2025, with Banglalink contributing "
                   f"{contrib['Banglalink']:+.2f} bn"),
         "subtitle": "Operator contributions sum exactly to the reported change",
         "bullets": [f"BDT {rev_from:.2f} bn (FY2024) → BDT {rev_to:.2f} bn "
                     f"(FY2025): Grameenphone {contrib['Grameenphone']:+.2f} bn, "
                     f"Robi Axiata {contrib['Robi Axiata']:+.2f} bn, Banglalink "
                     f"{contrib['Banglalink']:+.2f} bn.",
                     f"Grameenphone price/volume split (volume "
                     f"{gp['Volume effect (BDT bn)']:+.2f} bn, price "
                     f"{gp['Price effect (BDT bn)']:+.2f} bn) leaves a residual "
                     f"of {gp['Residual (BDT bn)']:+.2f} bn and is marked not "
                     "explanatory; Robi and Banglalink are not decomposable "
                     "on published ARPU."],
         "chart": "bridge",
         "footer": foot("GP/Robi/VEON published total revenue", "T3")},
        {"kind": "chart",
         "title": "Reported ARPU definitions differ, so ARPU is read within each operator only",
         "subtitle": "Panel A reported by definition; Panel B like-for-like total-revenue proxy, labelled a proxy",
         "bullets": ["Grameenphone published annual ARPU: BDT 155 (FY2024) → "
                     "BDT 151 (FY2025), on its own definition.",
                     "Robi FY2025 annual ARPU and Banglalink ARPU are not "
                     "published in the collected sources; blanks stay blank."],
         "chart": "arpu_panels",
         "footer": foot("Operator-published ARPU/Service ARPU; total revenue and BTRC bases for the proxy", "T2")},
        {"kind": "table",
         "title": "Company-reported bases differ from BTRC; the gaps are shown, never adjusted",
         "subtitle": "Same month-end comparison where both exist",
         "bullets": ["Largest gap: Banglalink Dec 2025, VEON-reported 34.4 mn "
                     "vs BTRC 37.52 mn (−3.12 mn, −8.3%); definitions differ.",
                     "Rank matrix in the app shows raw values with per-metric "
                     "ranks only."],
         "chart": "reconciliation",
         "footer": foot("BTRC subscribers; company-reported bases", "T2")},
        {"kind": "appendix",
         "title": "Limitations: what this data cannot support",
         "subtitle": "Appendix — definitions and caveats",
         "bullets": [
             "Definitions: BTRC counts biometrically verified connections "
             "active in the preceding 90 days — subscriptions, not unique people.",
             "Subscriber snapshots are irregular (8 periods, Dec 2021–Sep "
             "2026); no monthly series is interpolated between them.",
             "Dec 2022 market total was never published as one figure and "
             "stays missing; Grameenphone Dec 2022 is a floor, Teletalk "
             "Dec 2022 is derived (tier T4).",
             "Dec 2024 operator figures sum to 187.86 mn against a reported "
             "total of 187.5 mn — known source rounding, flagged, not adjusted.",
             "Revenue covers the three operators that publish financials; "
             "Teletalk publishes none, so no revenue share including Teletalk is shown.",
             "Annual ARPU and Service ARPU are different measures and are "
             "never mixed or ranked across operators.",
             "No churn, gross additions, porting flows, regional split or "
             "unique-subscriber series is published in the collected sources.",
             "Source tiers: T1 primary archived, T2 exact press/company, "
             "T3 rounded/floor press, T4 derived. No observation is T1 yet; "
             "collection is manual.",
         ],
         "chart": None,
         "footer": foot("data/collected_data.md; CLAIMS.md claim ledger", "T4")},
        {"kind": "appendix",
         "title": "Sources and method: every figure traces to a named publication",
         "subtitle": "Appendix — provenance",
         "bullets": [
             "Subscribers: BTRC statistics as reported by named press "
             "outlets, recorded per observation in data/observations.csv "
             "with source, tier, bounds and retrieval date.",
             "Financials: Grameenphone and Robi published results; "
             "Banglalink via VEON disclosures.",
             "Validation runs on every data change (validate.py): totals "
             "reconciliation, share integrity, bounds, tier and derivation "
             "checks; warnings are displayed in the app, not hidden.",
             "Uploaded files are checked in isolation as UNVERIFIED and "
             "never enter bundled charts or this deck.",
             "Claims in this deck are limited to the verified ledger in "
             "CLAIMS.md.",
         ],
         "chart": None,
         "footer": foot("data/sources.csv; data/metrics.csv; CLAIMS.md", "T4")},
    ]
    return slides

#!/usr/bin/env python3
"""MarketIQ executive analytics — pure functions over the bundled CSVs.

Every number here traces to data/subscribers_by_operator.csv,
data/operator_financials.csv or data/collected_data.md. Metrics the data
cannot support are listed in UNSUPPORTED_METRICS, never estimated.

Key definitions (see METHODOLOGY.md):
- Subscriber share uses the BTRC published total as denominator.
- Revenue share is share of the three operators that publish financials
  (Grameenphone, Robi, Banglalink); Teletalk publishes none, so it is NOT
  whole-market revenue share.
- The revenue-share vs subscriber-share gap therefore compares revenue
  share (3-operator base) with subscriber share on the same 3-operator
  base, so the two sides are like-for-like.
- "Revenue per subscriber per month (proxy)" = total revenue / average
  BTRC subscribers / months. It is NOT service ARPU: total revenue
  includes non-service items and the average is a two-snapshot mean
  (Dec prior year + Dec current year) / 2, or (Jun + Sep) / 2 for Q3.
  Published ARPU / Service ARPU is shown alongside, never mixed.
"""
import numpy as np
import pandas as pd

OPS = {"grameenphone_mn": "Grameenphone", "robi_axiata_mn": "Robi Axiata",
       "banglalink_mn": "Banglalink", "teletalk_mn": "Teletalk"}
FIN_OPS = ["Grameenphone", "Robi Axiata", "Banglalink (VEON)"]
# financials operator name -> subscribers column / display name
FIN_TO_COL = {"Grameenphone": "grameenphone_mn", "Robi Axiata": "robi_axiata_mn",
              "Banglalink (VEON)": "banglalink_mn"}
FIN_TO_NAME = {"Grameenphone": "Grameenphone", "Robi Axiata": "Robi Axiata",
               "Banglalink (VEON)": "Banglalink"}

UNSUPPORTED_METRICS = [
    ("Service revenue (and true service ARPU computed from it)",
     "Only total revenue is in the dataset; operators publish ARPU/Service ARPU "
     "directly, so the published measure is used and the computed figure is "
     "labelled a total-revenue proxy."),
    ("EBITDA margin for Grameenphone (any period) and Robi (full years)",
     "EBITDA is published in the collected sources only for Banglalink "
     "FY2024/FY2025 and Robi Q3 2026."),
    ("Data-subscriber penetration for Banglalink and Teletalk; market-wide data penetration",
     "Data/internet subscribers are published only for Grameenphone (Q3 2026) "
     "and Robi (FY2024, FY2025, Q3 2026) in the collected sources."),
    ("Whole-market revenue share including Teletalk",
     "Teletalk is unlisted and publishes no financials in the collected sources."),
    ("Quarter-on-quarter bridges for Grameenphone and Banglalink",
     "Only one quarter each is in the dataset (GP Q3 2026; Banglalink Q4 2025, "
     "approximate). Robi has a five-quarter series, so its QoQ bridge is shown."),
    ("Monthly ARPU / monthly revenue",
     "Financials are quarterly/annual; subscribers are snapshot months. No "
     "monthly financial series exists in the sources."),
    ("Churn, gross additions, porting (MNP) flows",
     "BTRC snapshots give net base only; net additions are computed, gross "
     "flows are not published in the collected sources."),
    ("Capex, capex/revenue, network coverage/quality KPIs",
     "Not collected; would need operator annual-report capex lines."),
    ("Unique subscribers / multi-SIM adjustment",
     "BTRC counts 90-day-active verified connections, not unique people; no "
     "unique-subscriber series is in the sources."),
]


def prep_subs(df):
    df = df.copy()
    df["date"] = pd.to_datetime(df["period"], format="%b %Y")
    df = df.sort_values("date").reset_index(drop=True)
    for c in OPS:
        df[c.replace("_mn", "_share")] = df[c] / df["total_mn"] * 100
    return df


def _row(subs, period):
    r = subs[subs.period == period]
    return r.iloc[0] if len(r) else None


# ---------------------------------------------------------------- subscribers
def net_additions(subs):
    """Period-over-period net additions (mn) and share change (bps)."""
    rows = []
    for i in range(1, len(subs)):
        a, b = subs.iloc[i - 1], subs.iloc[i]
        months = (b["date"].year - a["date"].year) * 12 + (b["date"].month - a["date"].month)
        for c, name in OPS.items():
            rows.append({
                "From": a["period"], "To": b["period"], "Months": months,
                "Operator": name,
                "Net additions (mn)": round(b[c] - a[c], 2),
                "Growth %": round((b[c] / a[c] - 1) * 100, 2) if a[c] else np.nan,
                "Share change (bps)": (round((b[c.replace("_mn", "_share")]
                                                - a[c.replace("_mn", "_share")]) * 100)
                                       if pd.notna(b["total_mn"]) and pd.notna(a["total_mn"]) else np.nan),
            })
        rows.append({
            "From": a["period"], "To": b["period"], "Months": months,
            "Operator": "Market total",
            "Net additions (mn)": round(b["total_mn"] - a["total_mn"], 2)
            if pd.notna(b["total_mn"]) and pd.notna(a["total_mn"]) else np.nan,
            "Growth %": round((b["total_mn"] / a["total_mn"] - 1) * 100, 2)
            if pd.notna(b["total_mn"]) and pd.notna(a["total_mn"]) else np.nan,
            "Share change (bps)": np.nan,
        })
    return pd.DataFrame(rows)


def subscriber_bridge(subs, p_from, p_to):
    """Waterfall components: each operator's contribution to market change."""
    a, b = _row(subs, p_from), _row(subs, p_to)
    rows = [{"Operator": name, "Change (mn)": round(b[c] - a[c], 2)}
            for c, name in OPS.items()]
    total = round(b["total_mn"] - a["total_mn"], 2)
    return pd.DataFrame(rows), total


# ---------------------------------------------------------------- financials
def _fin(fin, op, period):
    r = fin[(fin.operator == op) & (fin.period == period)]
    return r.iloc[0] if len(r) else None


def revenue_share_gap(subs, fin, fy="FY2025"):
    """Revenue share (3 publishing operators) vs subscriber share on the
    same 3-operator base, at the December of the fiscal year."""
    dec = "Dec " + fy.replace("FY", "")
    srow = _row(subs, dec)
    rev = {op: float(_fin(fin, op, fy)["total_revenue_bdt_mn"]) for op in FIN_OPS}
    rev_total = sum(rev.values())
    sub3 = {op: float(srow[FIN_TO_COL[op]]) for op in FIN_OPS}
    sub3_total = sum(sub3.values())
    rows = []
    for op in FIN_OPS:
        rshare = rev[op] / rev_total * 100
        sshare3 = sub3[op] / sub3_total * 100
        rows.append({
            "Operator": FIN_TO_NAME[op],
            f"Revenue {fy} (BDT bn)": round(rev[op] / 1000, 2),
            "Revenue share % (3-op)": round(rshare, 2),
            f"Subscribers {dec} (mn)": sub3[op],
            "Subscriber share % (3-op)": round(sshare3, 2),
            "Subscriber share % (whole market)": round(
                sub3[op] / float(srow["total_mn"]) * 100, 2),
            "Gap: revenue − subscriber share (pp)": round(rshare - sshare3, 2),
        })
    return pd.DataFrame(rows)


def arpu_proxy(subs, fin):
    """Total-revenue-per-subscriber proxy vs published ARPU, per fin row
    where an average BTRC base can be formed from snapshots."""
    # period -> (snapshot periods to average, months in period)
    windows = {"FY2024": (["Dec 2023", "Dec 2024"], 12),
               "FY2025": (["Dec 2024", "Dec 2025"], 12),
               "Q3 2026": (["Jun 2026", "Sep 2026"], 3)}
    rows = []
    for _, r in fin.iterrows():
        if r["operator"] not in FIN_TO_COL or r["period"] not in windows:
            continue
        snaps, months = windows[r["period"]]
        col = FIN_TO_COL[r["operator"]]
        bases = [float(_row(subs, p)[col]) for p in snaps]
        avg_base = sum(bases) / len(bases)
        proxy = float(r["total_revenue_bdt_mn"]) / avg_base / months  # BDT mn / mn subs
        rows.append({
            "Operator": FIN_TO_NAME[r["operator"]], "Period": r["period"],
            "Avg BTRC subscribers (mn)": round(avg_base, 2),
            "Revenue/subscriber/month proxy (BDT)": round(proxy, 1),
            "Published ARPU (BDT)": r["arpu_bdt_per_month"],
            "Published measure": r["arpu_measure"] if pd.notna(r["arpu_measure"]) else "not published",
        })
    return pd.DataFrame(rows)


def margins(fin):
    rows = []
    for _, r in fin.iterrows():
        rev = float(r["total_revenue_bdt_mn"])
        ebitda = r.get("ebitda_bdt_mn"); npat = r.get("npat_bdt_mn")
        if pd.isna(ebitda) and pd.isna(npat):
            continue
        rows.append({
            "Operator": FIN_TO_NAME.get(r["operator"], r["operator"]),
            "Period": r["period"],
            "Revenue (BDT bn)": round(rev / 1000, 2),
            "EBITDA (BDT bn)": round(float(ebitda) / 1000, 2) if pd.notna(ebitda) else np.nan,
            "EBITDA margin %": round(float(ebitda) / rev * 100, 1) if pd.notna(ebitda) else np.nan,
            "NPAT (BDT bn)": round(float(npat) / 1000, 2) if pd.notna(npat) else np.nan,
            "NPAT margin %": round(float(npat) / rev * 100, 1) if pd.notna(npat) else np.nan,
        })
    return pd.DataFrame(rows)


def data_penetration(fin):
    rows = []
    for _, r in fin.iterrows():
        d, s = r.get("data_subscribers_mn"), r.get("subscribers_mn_company_reported")
        if pd.isna(d) or pd.isna(s):
            continue
        rows.append({
            "Operator": FIN_TO_NAME.get(r["operator"], r["operator"]),
            "Period": r["period"],
            "Data/internet subscribers (mn)": float(d),
            "Company-reported base (mn)": float(s),
            "Data penetration %": round(float(d) / float(s) * 100, 1),
        })
    return pd.DataFrame(rows)


def revenue_bridge(fin, fy_from="FY2024", fy_to="FY2025"):
    """YoY revenue bridge: each operator's contribution to the change in
    combined 3-operator revenue."""
    rows, total_from, total_to = [], 0.0, 0.0
    for op in FIN_OPS:
        a = float(_fin(fin, op, fy_from)["total_revenue_bdt_mn"])
        b = float(_fin(fin, op, fy_to)["total_revenue_bdt_mn"])
        total_from += a; total_to += b
        rows.append({"Operator": FIN_TO_NAME[op],
                     f"{fy_from} (BDT bn)": round(a / 1000, 2),
                     f"{fy_to} (BDT bn)": round(b / 1000, 2),
                     "Change (BDT bn)": round((b - a) / 1000, 2),
                     "YoY %": round((b / a - 1) * 100, 2)})
    df = pd.DataFrame(rows)
    return df, round(total_from / 1000, 2), round(total_to / 1000, 2)


def robi_qoq(fin):
    """Robi five-quarter series with QoQ changes (presentation data)."""
    order = ["Q3 2025", "Q4 2025", "Q1 2026", "Q2 2026", "Q3 2026"]
    rows = []
    prev = None
    for p in order:
        r = _fin(fin, "Robi Axiata", p)
        if r is None:
            continue
        rev = float(r["total_revenue_bdt_mn"])
        rows.append({"Period": p, "Revenue (BDT bn)": round(rev / 1000, 2),
                     "QoQ %": round((rev / prev - 1) * 100, 2) if prev else np.nan,
                     "Service ARPU (BDT)": r["arpu_bdt_per_month"],
                     "Subscribers, company-reported (mn)": r["subscribers_mn_company_reported"]})
        prev = rev
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- scorecard
def scorecard(subs, fin):
    latest, prev_dec = subs.iloc[-1], _row(subs, "Dec 2025")
    gap = revenue_share_gap(subs, fin, "FY2025").set_index("Operator")
    proxy = arpu_proxy(subs, fin)
    marg = margins(fin)
    pen = data_penetration(fin)
    rows = []
    for c, name in OPS.items():
        fin_name = [k for k, v in FIN_TO_NAME.items() if v == name]
        r = {"Operator": name,
             f"Subscribers {latest['period']} (mn)": round(float(latest[c]), 2),
             "Share %": round(float(latest[c.replace('_mn', '_share')]), 2),
             "Share Δ Dec 2025→latest (bps)": round(
                 (float(latest[c.replace('_mn', '_share')])
                  - float(prev_dec[c.replace('_mn', '_share')])) * 100),
             "Net additions Dec 2025→latest (mn)": round(float(latest[c]) - float(prev_dec[c]), 2)}
        if fin_name:
            op = fin_name[0]
            rev25 = float(_fin(fin, op, "FY2025")["total_revenue_bdt_mn"])
            rev24 = float(_fin(fin, op, "FY2024")["total_revenue_bdt_mn"])
            r["FY2025 revenue (BDT bn)"] = round(rev25 / 1000, 1)
            r["Revenue YoY %"] = round((rev25 / rev24 - 1) * 100, 2)
            r["Revenue share % (3-op)"] = gap.loc[name, "Revenue share % (3-op)"]
            r["Rev−sub share gap (pp)"] = gap.loc[name, "Gap: revenue − subscriber share (pp)"]
            p = proxy[(proxy.Operator == name) & (proxy.Period == "FY2025")]
            r["Rev/sub/month proxy FY2025 (BDT)"] = p.iloc[0]["Revenue/subscriber/month proxy (BDT)"] if len(p) else np.nan
            m = marg[marg.Operator == name]
            e = m.dropna(subset=["EBITDA margin %"])
            r["Latest EBITDA margin %"] = (f"{e.iloc[-1]['EBITDA margin %']} ({e.iloc[-1]['Period']})"
                                           if len(e) else "not published")
            n = m.dropna(subset=["NPAT margin %"])
            r["Latest NPAT margin %"] = (f"{n.iloc[-1]['NPAT margin %']} ({n.iloc[-1]['Period']})"
                                         if len(n) else "not published")
            d = pen[pen.Operator == name]
            r["Latest data penetration %"] = (f"{d.iloc[-1]['Data penetration %']} ({d.iloc[-1]['Period']})"
                                              if len(d) else "not published")
        rows.append(r)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- commentary
def variance_commentary(subs, fin):
    """Deterministic plain-language callouts from computed numbers only.
    No causes are asserted beyond what the sourced notes state."""
    out = []
    na = net_additions(subs)
    latest_period = subs.iloc[-1]["period"]
    # latest interval
    last_from = subs.iloc[-2]["period"]
    seg = na[(na.From == last_from) & (na.To == latest_period) & (na.Operator != "Market total")]
    mkt = na[(na.From == last_from) & (na.To == latest_period) & (na.Operator == "Market total")].iloc[0]
    best = seg.loc[seg["Net additions (mn)"].idxmax()]
    worst = seg.loc[seg["Net additions (mn)"].idxmin()]
    out.append(f"Market {last_from} → {latest_period}: {mkt['Net additions (mn)']:+.2f} mn "
               f"({mkt['Growth %']:+.2f}%). Largest net additions: {best['Operator']} "
               f"({best['Net additions (mn)']:+.2f} mn, share {best['Share change (bps)']:+.0f} bps); "
               f"weakest: {worst['Operator']} ({worst['Net additions (mn)']:+.2f} mn, "
               f"share {worst['Share change (bps)']:+.0f} bps).")
    # Dec-to-Dec year (computed directly: Nov 2025 snapshot sits between)
    a, b = _row(subs, "Dec 2024"), _row(subs, "Dec 2025")
    chg = {name: float(b[c]) - float(a[c]) for c, name in OPS.items()}
    losers = sorted(((n, v) for n, v in chg.items() if v < 0), key=lambda x: x[1])
    out.append(f"Calendar 2025 (Dec 2024 → Dec 2025): market "
               f"{float(b['total_mn']) - float(a['total_mn']):+.2f} mn "
               f"({(float(b['total_mn']) / float(a['total_mn']) - 1) * 100:+.2f}%), including the "
               f"December 2025 SIM-per-person limit effect recorded in the sources. Net losers: "
               + ", ".join(f"{n} {v:+.2f} mn" for n, v in losers)
               + f"; Teletalk {chg['Teletalk']:+.2f} mn.")
    # revenue vs subscriber share gap
    gap = revenue_share_gap(subs, fin, "FY2025")
    for _, r in gap.iterrows():
        direction = "monetises above" if r["Gap: revenue − subscriber share (pp)"] > 0 else "monetises below"
        out.append(f"{r['Operator']} {direction} its subscriber weight in FY2025: revenue share "
                   f"{r['Revenue share % (3-op)']:.1f}% vs subscriber share "
                   f"{r['Subscriber share % (3-op)']:.1f}% on the same 3-operator base "
                   f"(gap {r['Gap: revenue − subscriber share (pp)']:+.1f} pp).")
    # revenue bridge
    bridge, t_from, t_to = revenue_bridge(fin)
    parts = ", ".join(f"{r.Operator} {r._4:+.2f} bn ({r._5:+.2f}%)" for r in bridge.itertuples())
    out.append(f"Combined 3-operator revenue FY2024 → FY2025: BDT {t_from:.1f} bn → {t_to:.1f} bn "
               f"({t_to - t_from:+.2f} bn). Contributions: {parts}.")
    # ARPU direction (published measures only, like-for-like)
    gp = fin[fin.operator == "Grameenphone"].set_index("period")["arpu_bdt_per_month"]
    out.append(f"Grameenphone published annual ARPU: BDT {gp['FY2024']:.0f} (FY2024) → "
               f"BDT {gp['FY2025']:.0f} (FY2025); Q3 2026 Service ARPU BDT {gp['Q3 2026']:.0f} "
               f"(different measure, not a continuation of the annual series).")
    rq = robi_qoq(fin)
    out.append(f"Robi Service ARPU over five quarters: "
               + " → ".join(f"{v:.0f}" for v in rq["Service ARPU (BDT)"])
               + f" BDT ({rq.iloc[0]['Period']} → {rq.iloc[-1]['Period']}); revenue QoQ latest "
               f"{rq.iloc[-1]['QoQ %']:+.2f}%. Robi annual ARPU FY2025 and Banglalink ARPU are "
               f"not published, so no like-for-like annual ARPU ranking is possible.")
    # margins / penetration where published
    marg = margins(fin)
    e = marg.dropna(subset=["EBITDA margin %"])
    out.append("EBITDA margin is published only for: "
               + "; ".join(f"{r.Operator} {r.Period} {r._5:.1f}%" for r in e.itertuples())
               + ". No cross-operator EBITDA ranking is possible on current data.")
    pen = data_penetration(fin)
    out.append("Data penetration (company-reported base): "
               + "; ".join(f"{r.Operator} {r.Period} {r._5:.1f}%" for r in pen.itertuples()) + ".")
    return out


# ---------------------------------------------------------------- docs
def data_dictionary():
    rows = [
        ("subscribers_by_operator.csv", "period", "Snapshot month (e.g. Dec 2025)", "BTRC via named press reports"),
        ("subscribers_by_operator.csv", "grameenphone_mn / robi_axiata_mn / banglalink_mn / teletalk_mn",
         "90-day-active verified connections, millions (subscriptions, not unique people)", "BTRC"),
        ("subscribers_by_operator.csv", "total_mn", "Published market total, millions; blank Dec 2022 (never published as one figure)", "BTRC"),
        ("subscribers_by_operator.csv", "source", "Publisher + report for that row; caveats (floor/derived/rounding)", "—"),
        ("operator_financials.csv", "operator / period", "Operator; FY = calendar year, Q = calendar quarter", "Operator results"),
        ("operator_financials.csv", "total_revenue_bdt_mn", "Total revenue, BDT million (not service revenue)", "Annual reports / press releases / VEON"),
        ("operator_financials.csv", "arpu_bdt_per_month + arpu_measure",
         "Published ARPU or Service ARPU, BDT/month; measure label must travel with the value; blank = not published", "Operator"),
        ("operator_financials.csv", "subscribers_mn_company_reported",
         "Operator's own base definition; differs from BTRC (largest gap: Banglalink VEON 34.4 vs BTRC 37.52, Dec 2025)", "Operator / VEON"),
        ("operator_financials.csv", "ebitda_bdt_mn / npat_bdt_mn",
         "EBITDA / net profit after tax, BDT million; blank = not in collected sources", "Operator / VEON"),
        ("operator_financials.csv", "data_subscribers_mn",
         "Data/internet subscribers, millions, company-reported; blank = not published", "Operator"),
        ("operator_financials.csv", "source", "Publisher + document for that row", "—"),
        ("computed", "Share %", "Operator subscribers / BTRC published total × 100", "MarketIQ"),
        ("computed", "Net additions / share change (bps)", "Snapshot-to-snapshot change; bps = percentage points × 100", "MarketIQ"),
        ("computed", "Revenue share % (3-op)", "Operator revenue / combined GP+Robi+Banglalink revenue × 100 (Teletalk excluded, no financials)", "MarketIQ"),
        ("computed", "Rev−sub share gap (pp)", "Revenue share (3-op) − subscriber share on same 3-op base, Dec of FY", "MarketIQ"),
        ("computed", "Revenue/subscriber/month proxy (BDT)",
         "Total revenue / average BTRC subscribers (two-snapshot mean) / months. NOT service ARPU", "MarketIQ"),
        ("computed", "EBITDA / NPAT margin %", "EBITDA or NPAT / total revenue × 100, only where published", "MarketIQ"),
        ("computed", "Data penetration %", "Data subscribers / company-reported base × 100, only where published", "MarketIQ"),
    ]
    return pd.DataFrame(rows, columns=["File", "Field", "Definition", "Source"])


def methodology_markdown(subs, fin):
    first, last = subs.iloc[0]["period"], subs.iloc[-1]["period"]
    lines = [
        "# MarketIQ — Sources, Definitions & Methodology",
        "",
        f"Dataset window: {first} – {last} (subscriber snapshots); financials FY2024–FY2025 "
        "plus latest published quarters. Every figure traces to a named public source in "
        "`data/collected_data.md`; row-level sources ride in the CSV `source` columns.",
        "",
        "## Sources",
        "- **Subscribers:** BTRC monthly statistics as quoted by named secondary sources "
        "(The Daily Star, The Financial Express, DigiBangla Tech parliamentary briefing, "
        "MediaBangladesh compilation). BTRC's own site table was not opened during collection; "
        "re-verify against btrc.gov.bd for citation-grade use.",
        "- **Grameenphone:** Annual Reports 2024/2025, Q3 2026 press release; FY2025 revenue/NPAT "
        "via StockAnalysis (DSE: GP) and EBL Securities note.",
        "- **Robi Axiata:** Integrated Annual Report 2024, FY2025 press release, Q3 2026 press "
        "release and performance presentation (five-quarter series).",
        "- **Banglalink:** VEON Integrated Annual Report 2025, Bangladesh section (BDT); "
        "Q4 2025 revenue ≈BDT 14.0 bn via Telecompaper (approximate). Banglalink publishes no "
        "standalone annual report or ARPU in the sources found.",
        "- **Teletalk:** subscriber counts only; unlisted, no financials collected.",
        "",
        "## Definitions & comparability caveats",
        "- **BTRC subscriber** = biometrically verified connection active at least once in the "
        "preceding 90 days. Subscriptions, not unique people; multi-SIM inflates the base.",
        "- **Company-reported base** uses each operator's own definition. Gaps vs BTRC: Robi "
        "end-2024 56.7 vs BTRC 57.1 mn; Banglalink VEON 'mobile customers' 34.4 vs BTRC 37.52 mn "
        "(Dec 2025) — VEON's measure is not comparable to BTRC and is never used as a share base.",
        "- **ARPU vs Service ARPU** are different published measures (GP annual 'ARPU' 151 FY2025 "
        "vs EBL-reported 'Service ARPU' 152; Robi defines Service ARPU as service revenue over "
        "90-day average active base). They are labelled and never mixed in one series.",
        "- **Revenue** is total revenue, not service revenue. The computed "
        "'revenue/subscriber/month proxy' therefore sits above published service ARPU and is "
        "labelled a proxy wherever shown.",
        "- **Dec 2022 caveats:** GP published only as 'more than 79.3 mn' (floor); Teletalk 6.69 mn "
        "derived from its reported 2023 loss; market total never published as one figure, so "
        "Dec 2022 shares are not computed.",
        "- **Dec 2024 rounding:** operator figures rounded to 0.1 crore in the source report; "
        "they sum to ≈187.9 mn vs the published 187.5 mn total.",
        "- **Rounded financials:** Banglalink revenue/EBITDA published to BDT 0.1 bn; GP Q3 2026 "
        "NPAT to BDT 0.1 bn; Robi quarterly revenue to BDT 0.1 bn except Q4 2025/Q3 2026 exact. "
        "Margins from rounded inputs carry ±~0.1–0.3 pp tolerance.",
        "",
        "## Period alignment",
        "- Subscriber snapshots are month-end stocks; financials are flows over a year/quarter. "
        "Averages for the ARPU proxy use the two bracketing snapshots ((Dec prior + Dec current)/2 "
        "for a fiscal year; (Jun + Sep)/2 for Q3) — an approximation of the true daily average, "
        "stated wherever the proxy appears. Period-end bases are never divided into flow revenue.",
        "- Revenue-share vs subscriber-share gap uses December subscribers of the fiscal year on "
        "the same 3-operator base as revenue, so both shares share a denominator population.",
        "- Net additions and share change (bps) are snapshot-to-snapshot; intervals are labelled "
        "with their month counts because snapshots are not evenly spaced.",
        "",
        "## Restatements",
        "- Figures are as first published in the collected sources. Where a later report restates "
        "a comparative (e.g. VEON FY2024 revenue printed alongside FY2025), the comparative as "
        "printed in the later document is used and the source column says so. No silent revisions: "
        "to update, append/replace rows with their new source string and re-run; the Data Quality "
        "tab re-checks totals reconciliation and share integrity on the loaded file.",
        "",
        "## Metrics the current data cannot support",
    ]
    for name, why in UNSUPPORTED_METRICS:
        lines.append(f"- **{name}.** {why}")
    dd = data_dictionary()
    lines += ["", "## Data dictionary", "",
              "| " + " | ".join(dd.columns) + " |",
              "|" + "---|" * len(dd.columns)]
    for _, r in dd.iterrows():
        lines.append("| " + " | ".join(str(v).replace("|", "/") for v in r) + " |")
    lines.append("")
    return "\n".join(lines)

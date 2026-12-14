#!/usr/bin/env python3
"""MarketIQ Phase 2 analytics — correctness layer over Phase 1 observations.

Consumes data/observations.csv (value + value_lo/value_hi bounds + tier)
rather than the legacy wide CSVs. Legacy analytics.py functions keep
working unchanged; this module adds:

- HHI / effective competitors / normalised H* (subscriber 4-operator and
  Big-3 revenue), shares on a declared operator-sum denominator
- net additions per month with gap months and bound-derived uncertainty
  intervals; annualised growth only for gaps >= 6 months
- revenue-vs-subscriber share gap + index, same 3-operator base
- ARPU two panels: reported by definition (within-operator only) and a
  like-for-like total-revenue proxy, labelled by basis
- revenue bridge: operator contributions, midpoint price/volume where a
  published ARPU exists for both years, explicit residual
- rank matrix (raw values + per-metric ranks; no single blended score)
- guarded template commentary (no causal or forward-looking language;
  direction words only outside the uncertainty interval)
- BTRC vs company-reported subscriber reconciliation, events log

Nothing here invents data: missing published values stay missing.
"""
import os

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OPERATORS = ["Grameenphone", "Robi Axiata", "Banglalink", "Teletalk"]
BIG3 = ["Grameenphone", "Robi Axiata", "Banglalink"]  # publish financials

BANNED_COMMENTARY = ["because", "driven by", "due to", "will", "expected"]


# ---------------------------------------------------------------- loading
def load_observations(path=None):
    """Chain-head observations only (superseded rows excluded)."""
    path = path or os.path.join(BASE_DIR, "data", "observations.csv")
    obs = pd.read_csv(path)
    superseded = set(obs["supersedes_obs_id"].dropna())
    obs = obs[~obs["obs_id"].isin(superseded)].copy()
    obs["as_of"] = pd.to_datetime(obs["as_of"])
    return obs.reset_index(drop=True)


def _sel(obs, metric, entity=None, period=None):
    d = obs[obs.metric_id == metric]
    if entity is not None:
        d = d[d.entity == entity]
    if period is not None:
        d = d[d.period_label == period]
    return d


def _one(obs, metric, entity, period):
    d = _sel(obs, metric, entity, period)
    return d.iloc[0] if len(d) else None


def _worst_tier(tiers):
    """Worst (largest T number) tier among inputs, e.g. T3."""
    nums = [int(str(t)[1:]) for t in tiers if pd.notna(t)]
    return f"T{max(nums)}" if nums else "T?"


def subscriber_periods(obs):
    d = _sel(obs, "subscribers_btrc")
    d = d[d.entity.isin(OPERATORS)]
    return (d[["period_label", "as_of"]].drop_duplicates()
             .sort_values("as_of")["period_label"].tolist())


# ---------------------------------------------------------------- shares / HHI
def shares(obs):
    """Subscriber share % per operator/period on the operator-sum base.

    Operator-sum denominator is declared and used for every period, so
    Dec 2022 (no published total) is included and shares sum to 100.
    The published total, where it exists, is carried alongside.
    """
    rows = []
    for period in subscriber_periods(obs):
        d = _sel(obs, "subscribers_btrc", period=period)
        ops = d[d.entity.isin(OPERATORS)]
        total_sum = ops["value"].sum()
        pub = d[d.entity == "Market total"]
        for _, r in ops.iterrows():
            rows.append({
                "Period": period, "as_of": r["as_of"], "Operator": r["entity"],
                "Subscribers (mn)": r["value"],
                "Share % (operator-sum base)": r["value"] / total_sum * 100,
                "Operator sum (mn)": total_sum,
                "Published total (mn)": pub["value"].iloc[0] if len(pub) else np.nan,
                "Tier": r["tier"], "Value type": r["value_type"],
            })
    return pd.DataFrame(rows).sort_values(["as_of", "Operator"]).reset_index(drop=True)


def _hhi(share_pcts):
    hhi = float((np.asarray(share_pcts, dtype=float) ** 2).sum())
    n = len(share_pcts)
    h = hhi / 10000.0
    return hhi, 10000.0 / hhi, (h - 1 / n) / (1 - 1 / n)


def hhi_subscribers(obs):
    sh = shares(obs)
    rows = []
    for period, g in sh.groupby("Period", sort=False):
        hhi, neff, hstar = _hhi(g["Share % (operator-sum base)"])
        rows.append({
            "Period": period, "as_of": g["as_of"].iloc[0],
            "Basis": "Subscribers, 4 operators, operator-sum denominator",
            "HHI": hhi, "HHI (display, nearest 10)": int(round(hhi / 10.0) * 10),
            "Effective competitors": neff, "Normalised H*": hstar,
            "Worst input tier": _worst_tier(g["Tier"]),
        })
    return pd.DataFrame(rows).sort_values("as_of").reset_index(drop=True)


def hhi_revenue(obs, fys=("FY2024", "FY2025")):
    """Big-3 reported-revenue HHI. Two points only — bars, not a trend."""
    rows = []
    for fy in fys:
        revs = {op: _one(obs, "total_revenue", op, fy) for op in BIG3}
        total = sum(r["value"] for r in revs.values())
        hhi, neff, hstar = _hhi([r["value"] / total * 100 for r in revs.values()])
        rows.append({
            "Period": fy,
            "Basis": "Big-3 reported revenue (Teletalk publishes none)",
            "HHI": hhi, "HHI (display, nearest 10)": int(round(hhi / 10.0) * 10),
            "Effective competitors": neff, "Normalised H*": hstar,
            "Worst input tier": _worst_tier([r["tier"] for r in revs.values()]),
        })
    return pd.DataFrame(rows)


def share_movement(obs):
    """Adjacent-period share change in percentage points (pp)."""
    sh = shares(obs)
    periods = subscriber_periods(obs)
    rows = []
    for a, b in zip(periods, periods[1:]):
        ga = sh[sh.Period == a].set_index("Operator")
        gb = sh[sh.Period == b].set_index("Operator")
        months = _months_between(ga["as_of"].iloc[0], gb["as_of"].iloc[0])
        for op in OPERATORS:
            rows.append({
                "From": a, "To": b, "Gap (months)": months, "Operator": op,
                "Share from %": ga.loc[op, "Share % (operator-sum base)"],
                "Share to %": gb.loc[op, "Share % (operator-sum base)"],
                "Share movement (pp)": (gb.loc[op, "Share % (operator-sum base)"]
                                        - ga.loc[op, "Share % (operator-sum base)"]),
            })
    return pd.DataFrame(rows)


def _months_between(a, b):
    return (b.year - a.year) * 12 + (b.month - a.month)


# ---------------------------------------------------------------- net adds
def net_adds(obs):
    """Net additions per month between adjacent snapshots, with the
    uncertainty interval implied by the Phase 1 bounds:
    [lo_to - hi_from, hi_to - lo_from]. Annualised growth is shown only
    when the gap is >= 6 months (shorter gaps amplify rounding noise).
    """
    periods = subscriber_periods(obs)
    rows = []
    for a, b in zip(periods, periods[1:]):
        for op in OPERATORS + ["Market total (operator sum)"]:
            if op == "Market total (operator sum)":
                da = _sel(obs, "subscribers_btrc", period=a)
                db = _sel(obs, "subscribers_btrc", period=b)
                da, db = da[da.entity.isin(OPERATORS)], db[db.entity.isin(OPERATORS)]
                va, loa, hia = da["value"].sum(), da["value_lo"].sum(), da["value_hi"].sum()
                vb, lob, hib = db["value"].sum(), db["value_lo"].sum(), db["value_hi"].sum()
                tiers = list(da["tier"]) + list(db["tier"])
                as_a, as_b = da["as_of"].iloc[0], db["as_of"].iloc[0]
            else:
                ra = _one(obs, "subscribers_btrc", op, a)
                rb = _one(obs, "subscribers_btrc", op, b)
                va, loa, hia = ra["value"], ra["value_lo"], ra["value_hi"]
                vb, lob, hib = rb["value"], rb["value_lo"], rb["value_hi"]
                tiers = [ra["tier"], rb["tier"]]
                as_a, as_b = ra["as_of"], rb["as_of"]
            months = _months_between(as_a, as_b)
            change, lo, hi = vb - va, lob - hia, hib - loa
            rows.append({
                "From": a, "To": b, "Gap (months)": months, "Operator": op,
                "Net additions (mn)": change,
                "Net adds per month (mn)": change / months,
                "Interval lo (mn)": lo, "Interval hi (mn)": hi,
                "Per-month interval lo (mn)": lo / months,
                "Per-month interval hi (mn)": hi / months,
                "Distinguishable from zero": bool(lo > 0 or hi < 0),
                "Annualised growth %": ((vb / va) ** (12 / months) - 1) * 100
                                       if months >= 6 and va > 0 else np.nan,
                "Worst input tier": _worst_tier(tiers),
            })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- gap / index
def revenue_subscriber_gap(obs, fy="FY2025"):
    """Revenue share minus subscriber share, same 3-operator base both
    sides, December subscribers of the fiscal year. Gaps sum to zero."""
    dec = "Dec " + fy.replace("FY", "")
    rev = {op: _one(obs, "total_revenue", op, fy) for op in BIG3}
    sub = {op: _one(obs, "subscribers_btrc", op, dec) for op in BIG3}
    rev_total = sum(r["value"] for r in rev.values())
    sub_total = sum(r["value"] for r in sub.values())
    rows = []
    for op in BIG3:
        rshare = rev[op]["value"] / rev_total * 100
        sshare = sub[op]["value"] / sub_total * 100
        rows.append({
            "Fiscal year": fy, "Operator": op,
            "Revenue (BDT bn)": rev[op]["value"] / 1000,
            "Revenue share % (3-op)": rshare,
            f"Subscribers {dec} (mn)": sub[op]["value"],
            "Subscriber share % (3-op)": sshare,
            "Gap (pp)": rshare - sshare,
            "Index (rev share / sub share)": rshare / sshare,
            "Worst input tier": _worst_tier(
                [rev[op]["tier"], sub[op]["tier"]]),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- ARPU panels
# (financial period, bracketing BTRC snapshots averaged, months in period)
_PROXY_WINDOWS = {"FY2024": (["Dec 2023", "Dec 2024"], 12),
                  "FY2025": (["Dec 2024", "Dec 2025"], 12),
                  "Q3 2026": (["Jun 2026", "Sep 2026"], 3)}


def arpu_panel_a(obs):
    """Reported ARPU by definition. Annual ARPU and Service ARPU are
    separate series; each operator's definition is its own, so this
    panel supports within-operator reading only — no ranking column."""
    rows = []
    for metric, label in [("arpu_annual", "Annual ARPU (operator definition)"),
                          ("service_arpu", "Service ARPU (operator definition)")]:
        d = _sel(obs, metric).sort_values(["entity", "as_of"])
        for _, r in d.iterrows():
            rows.append({"Operator": r["entity"], "Definition": label,
                         "Period": r["period_label"],
                         "Reported ARPU (BDT/month)": r["value"],
                         "Tier": r["tier"]})
    return pd.DataFrame(rows)


def arpu_panel_b(obs):
    """Like-for-like proxy: total revenue / average BTRC subscribers /
    months, one basis for all three operators. Labelled a proxy, never
    ARPU. Ratio to the published figure for the same period/definition
    family is flagged outside 0.8-1.2."""
    rows = []
    for period, (snaps, months) in _PROXY_WINDOWS.items():
        for op in BIG3:
            rev = _one(obs, "total_revenue", op, period)
            if rev is None:
                continue
            bases = [_one(obs, "subscribers_btrc", op, s) for s in snaps]
            avg_base = np.mean([b["value"] for b in bases])
            proxy = rev["value"] / avg_base / months
            metric = "arpu_annual" if period.startswith("FY") else "service_arpu"
            pub = _one(obs, metric, op, period)
            ratio = proxy / pub["value"] if pub is not None else np.nan
            rows.append({
                "Operator": op, "Period": period,
                "Proxy (BDT/month)": proxy,
                "Basis": ("total revenue / mean BTRC subscribers "
                          f"({' + '.join(snaps)}) / {months} months"),
                "Avg BTRC subscribers (mn)": avg_base,
                "Published for same period (BDT/month)":
                    pub["value"] if pub is not None else np.nan,
                "Published definition": metric if pub is not None else "not published",
                "Proxy / published": ratio,
                "Flag": ("outside 0.8-1.2" if pd.notna(ratio)
                         and not 0.8 <= ratio <= 1.2 else ""),
                "Worst input tier": _worst_tier(
                    [rev["tier"]] + [b["tier"] for b in bases]),
            })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- bridge
def revenue_bridge2(obs, fy_from="FY2024", fy_to="FY2025"):
    """Level 1: operator contributions to Big-3 reported revenue change.
    Level 2: midpoint price/volume split, only where a published annual
    ARPU exists for both years (Grameenphone). Modelled change uses
    mean BTRC subscribers x published ARPU x 12; the residual against
    the reported change is shown explicitly and the split is marked
    not explanatory when |residual| > 25% of |reported change|.
    """
    rows, totals = [], {fy_from: 0.0, fy_to: 0.0}
    for op in BIG3:
        ra = _one(obs, "total_revenue", op, fy_from)
        rb = _one(obs, "total_revenue", op, fy_to)
        totals[fy_from] += ra["value"]
        totals[fy_to] += rb["value"]
        delta = rb["value"] - ra["value"]
        row = {"Operator": op,
               f"{fy_from} (BDT bn)": ra["value"] / 1000,
               f"{fy_to} (BDT bn)": rb["value"] / 1000,
               "Change (BDT bn)": delta / 1000,
               "YoY %": delta / ra["value"] * 100,
               "Volume effect (BDT bn)": np.nan,
               "Price effect (BDT bn)": np.nan,
               "Residual (BDT bn)": np.nan,
               "Decomposition": "not decomposable: no published annual ARPU "
                                "for both years"}
        aa = _one(obs, "arpu_annual", op, fy_from)
        ab = _one(obs, "arpu_annual", op, fy_to)
        if aa is not None and ab is not None:
            def avg_base(fy):
                snaps, _ = _PROXY_WINDOWS[fy]
                return np.mean([_one(obs, "subscribers_btrc", op, s)["value"]
                                for s in snaps])
            sa, sb = avg_base(fy_from), avg_base(fy_to)
            volume = (sb - sa) * (aa["value"] + ab["value"]) / 2 * 12
            price = (ab["value"] - aa["value"]) * (sa + sb) / 2 * 12
            residual = delta - volume - price
            row.update({
                "Volume effect (BDT bn)": volume / 1000,
                "Price effect (BDT bn)": price / 1000,
                "Residual (BDT bn)": residual / 1000,
                "Decomposition": ("midpoint price/volume on published annual "
                                  "ARPU x mean BTRC subscribers"
                                  + ("; NOT explanatory: residual exceeds 25% "
                                     "of the reported change"
                                     if abs(residual) > 0.25 * abs(delta) else "")),
            })
        rows.append(row)
    df = pd.DataFrame(rows)
    return df, totals[fy_from] / 1000, totals[fy_to] / 1000


# ---------------------------------------------------------------- rank matrix
def rank_matrix(obs):
    """Raw values + per-metric ranks. No blended single score: metrics
    with missing or non-comparable inputs carry no rank."""
    periods = subscriber_periods(obs)
    latest, prev_dec = periods[-1], "Dec 2025"
    sh = shares(obs).set_index(["Period", "Operator"])
    gap_months = _months_between(
        sh.loc[(prev_dec, OPERATORS[0]), "as_of"],
        sh.loc[(latest, OPERATORS[0]), "as_of"])
    gap = revenue_subscriber_gap(obs, "FY2025").set_index("Operator")
    proxy = arpu_panel_b(obs)
    rows = []
    for op in OPERATORS:
        r = {"Operator": op,
             f"Subscribers {latest} (mn)":
                 sh.loc[(latest, op), "Subscribers (mn)"],
             "Share % (operator-sum base)":
                 sh.loc[(latest, op), "Share % (operator-sum base)"],
             f"Share movement {prev_dec} to {latest} (pp)":
                 sh.loc[(latest, op), "Share % (operator-sum base)"]
                 - sh.loc[(prev_dec, op), "Share % (operator-sum base)"],
             f"Net adds/month {prev_dec} to {latest} (mn)":
                 (sh.loc[(latest, op), "Subscribers (mn)"]
                  - sh.loc[(prev_dec, op), "Subscribers (mn)"]) / gap_months}
        if op in BIG3:
            rev25 = _one(obs, "total_revenue", op, "FY2025")["value"]
            rev24 = _one(obs, "total_revenue", op, "FY2024")["value"]
            r["FY2025 revenue (BDT bn)"] = rev25 / 1000
            r["Revenue YoY %"] = (rev25 / rev24 - 1) * 100
            r["Rev-sub share gap FY2025 (pp)"] = gap.loc[op, "Gap (pp)"]
            p = proxy[(proxy.Operator == op) & (proxy.Period == "FY2025")]
            r["Proxy FY2025 (BDT/month)"] = p.iloc[0]["Proxy (BDT/month)"]
            npat = _one(obs, "npat", op, "FY2025")
            r["NPAT margin FY2025 %"] = (npat["value"] / rev25 * 100
                                         if npat is not None else np.nan)
            data = _one(obs, "data_subscribers_company", op, "Q3 2026")
            base = _one(obs, "subscribers_company_reported", op, "Q3 2026")
            r["Data penetration Q3 2026 %"] = (
                data["value"] / base["value"] * 100
                if data is not None and base is not None else np.nan)
            ebitda_rows = _sel(obs, "ebitda", op).sort_values("as_of")
            if len(ebitda_rows):
                e = ebitda_rows.iloc[-1]
                rev_e = _one(obs, "total_revenue", op, e["period_label"])
                r["Latest EBITDA margin %"] = e["value"] / rev_e["value"] * 100
                r["EBITDA margin period"] = e["period_label"]
        rows.append(r)
    df = pd.DataFrame(rows)
    rank_cols = [c for c in df.columns
                 if c not in ("Operator", "EBITDA margin period",
                              "Latest EBITDA margin %")]
    # EBITDA margin periods differ across operators: raw value only, no rank.
    for c in rank_cols:
        df[c + " — rank"] = df[c].rank(ascending=False, method="min")
    return df


# ---------------------------------------------------------------- reconciliation
def reconciliation(obs):
    """BTRC count vs company-reported base where both exist for the same
    month-end. Definitions differ; the gap is shown, never adjusted."""
    rows = []
    comp = _sel(obs, "subscribers_company_reported")
    for _, r in comp.iterrows():
        btrc = _sel(obs, "subscribers_btrc", r["entity"])
        match = btrc[btrc["as_of"] == r["as_of"]]
        if not len(match):
            continue
        b = match.iloc[0]
        rows.append({
            "Operator": r["entity"], "Month": b["period_label"],
            "Company period": r["period_label"],
            "BTRC (mn)": b["value"], "Company-reported (mn)": r["value"],
            "Difference company - BTRC (mn)": r["value"] - b["value"],
            "Difference % of BTRC": (r["value"] - b["value"]) / b["value"] * 100,
            "Worst input tier": _worst_tier([b["tier"], r["tier"]]),
        })
    df = pd.DataFrame(rows)
    # FY2025 and Q4 2025 company bases are the same month-end figure
    # reported under two period labels; keep one row per month-end.
    df = df.sort_values(["Month", "Operator", "Company period"])
    df = df.drop_duplicates(
        subset=["Operator", "Month", "Company-reported (mn)"], keep="first")
    return df.reset_index(drop=True)


def load_events(path=None, verified_only=True):
    path = path or os.path.join(BASE_DIR, "data", "events.csv")
    ev = pd.read_csv(path)
    if verified_only:
        ev = ev[ev.verification_status == "verified_in_local_evidence"]
    return ev.reset_index(drop=True)


# ---------------------------------------------------------------- commentary
def _direction(lo, hi):
    if lo > 0:
        return "rose"
    if hi < 0:
        return "fell"
    return None  # not distinguishable from zero


def commentary(obs):
    """Template sentences from computed cells only. Every sentence with
    a number carries its period and worst input tier. Direction words
    appear only when the uncertainty interval excludes zero."""
    out = []
    periods = subscriber_periods(obs)
    latest, previous = periods[-1], periods[-2]
    na = net_adds(obs)
    seg = na[(na.From == previous) & (na.To == latest)
             & (na.Operator != "Market total (operator sum)")]
    for _, r in seg.iterrows():
        d = _direction(r["Interval lo (mn)"], r["Interval hi (mn)"])
        move = (f"{d} by {abs(r['Net additions (mn)']):.2f} mn" if d else
                f"moved {r['Net additions (mn)']:+.2f} mn, a change not "
                "distinguishable from zero on the stated bounds")
        out.append(
            f"{r['Operator']} subscribers {move} between {previous} and "
            f"{latest} ({r['Net adds per month (mn)']:+.3f} mn per month over "
            f"{r['Gap (months)']} months; {latest}, tier "
            f"{r['Worst input tier']}).")
    hhi = hhi_subscribers(obs)
    first, last = hhi.iloc[0], hhi.iloc[-1]
    out.append(
        f"Subscriber HHI stood at {last['HHI (display, nearest 10)']:,} in "
        f"{last['Period']} with {last['Effective competitors']:.1f} effective "
        f"competitors, against {first['HHI (display, nearest 10)']:,} in "
        f"{first['Period']} ({last['Period']}, tier "
        f"{last['Worst input tier']}).")
    gap = revenue_subscriber_gap(obs, "FY2025")
    for _, r in gap.iterrows():
        side = "above" if r["Gap (pp)"] > 0 else "below"
        out.append(
            f"{r['Operator']} revenue share sat {abs(r['Gap (pp)']):.2f} pp "
            f"{side} its subscriber share on the same 3-operator base "
            f"(index {r['Index (rev share / sub share)']:.3f}; FY2025, tier "
            f"{r['Worst input tier']}).")
    bridge, t_from, t_to = revenue_bridge2(obs)
    parts = ", ".join(f"{r.Operator} {r._4:+.2f} bn" for r in bridge.itertuples())
    bridge_tier = _worst_tier(
        [_one(obs, "total_revenue", op, fy)["tier"]
         for op in BIG3 for fy in ("FY2024", "FY2025")])
    out.append(
        f"Big-3 reported revenue totalled BDT {t_to:.2f} bn in FY2025 "
        f"against BDT {t_from:.2f} bn in FY2024, a change of "
        f"{t_to - t_from:+.2f} bn ({parts}; FY2025, tier {bridge_tier}).")
    gp_a = _one(obs, "arpu_annual", "Grameenphone", "FY2024")
    gp_b = _one(obs, "arpu_annual", "Grameenphone", "FY2025")
    d = _direction(gp_b["value_lo"] - gp_a["value_hi"],
                   gp_b["value_hi"] - gp_a["value_lo"])
    if d:
        out.append(
            f"Grameenphone published annual ARPU {d} from BDT "
            f"{gp_a['value']:.0f} in FY2024 to BDT {gp_b['value']:.0f} in "
            f"FY2025 on its own definition (FY2025, tier T2).")
    out.append(
        "Robi annual ARPU for FY2025 and Banglalink ARPU are not published "
        "in the collected sources, so no cross-operator annual ARPU "
        "comparison is shown (FY2025, tier T2).")
    return out

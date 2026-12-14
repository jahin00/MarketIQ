#!/usr/bin/env python3
"""Migrate legacy wide CSVs to the Phase 1 long-format schema.

Reads data/subscribers_by_operator.csv and data/operator_financials.csv
(untouched, kept as legacy) and writes data/observations.csv,
data/metrics.csv and data/sources.csv. Rerunnable and deterministic:
same legacy input -> byte-identical output, obs_ids OBS-0001.. in
chronological subscriber order then legacy financial order.

Honesty rules encoded here:
- No invented rows. The Dec 2022 BTRC total was never published as one
  figure, so there is no observation for it (validate.py reports it as
  missing). Blank financial cells likewise produce no observation.
- Bounds reflect printed precision: exact 2dp millions +/-0.005 mn;
  Dec 2024 operator figures rounded in source +/-0.5 mn; a floor
  ("more than 7.93 crore") lo=value, hi=value+0.1; the one derived
  value (Teletalk Dec 2022) inherits summed input bounds.
- Tiers: T1 primary document archived by us (none yet -- evidence is
  data/collected_data.md, a compilation, so nothing claims T1);
  T2 press/company figure quoted exactly; T3 press rounded/floor/
  approximate; T4 derived by us.
- retrieved_on is the collection date in data/collected_data.md.
"""
import csv
import os
import sys
from calendar import monthrange
from datetime import date

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
RETRIEVED_ON = "2026-11-30"  # collection date stated in collected_data.md
EVIDENCE = "data/collected_data.md"

OBS_FIELDS = ["obs_id", "entity", "metric_id", "period_label", "as_of",
              "period_start", "value", "value_lo", "value_hi", "unit",
              "value_type", "raw_text", "derivation", "source_id", "tier",
              "retrieved_on", "evidence_file", "supersedes_obs_id", "note"]
METRIC_FIELDS = ["metric_id", "definition", "formula", "unit", "basis"]
SOURCE_FIELDS = ["source_id", "publisher", "citation", "url",
                 "published_on", "tier"]

METRICS = [
    ("subscribers_btrc",
     "Mobile subscriptions per operator as reported by BTRC (biometrically "
     "verified connection active at least once in preceding 90 days); "
     "subscriptions, not unique people. Market total is entity "
     "'Market total' on this same metric.",
     "as published", "mn subscribers", "BTRC_90d_active"),
    ("total_revenue",
     "Operator total revenue for the period (all revenue lines, not "
     "service revenue only).",
     "as published", "BDT mn", "operator_reported_total_revenue"),
    ("arpu_annual",
     "Operator-published annual ARPU. Definition is each operator's own; "
     "never rank across operators or mix with service_arpu.",
     "as published", "BDT/month", "operator_annual_arpu_own_definition"),
    ("service_arpu",
     "Operator-published quarterly Service ARPU. Definition is each "
     "operator's own (e.g. Robi: service revenue over 90-day average "
     "active base); never mix with arpu_annual.",
     "as published", "BDT/month", "operator_service_arpu_own_definition"),
    ("subscribers_company_reported",
     "Subscriber/customer base as reported by the operator itself, on its "
     "own definition. Differs from BTRC count; VEON's Banglalink "
     "'mobile customers' is not comparable to BTRC active subscriptions.",
     "as published", "mn subscribers", "company_own_definition"),
    ("ebitda", "Operator EBITDA for the period, as published.",
     "as published", "BDT mn", "operator_reported"),
    ("npat", "Operator net profit after tax for the period, as published.",
     "as published", "BDT mn", "operator_reported"),
    ("data_subscribers_company",
     "Data/internet subscribers as reported by the operator itself.",
     "as published", "mn subscribers", "company_own_definition"),
]

MONTHS = {m: i + 1 for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
     "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])}

# Subscriber source metadata keyed by legacy period label. URLs are those
# recorded in data/collected_data.md; blank where it recorded none.
SUB_SOURCES = {
    "Dec 2021": ("The Daily Star (quoting BTRC)",
                 "https://www.thedailystar.net/business/telecom/news/mobile-internet-users-grow-2021-2957756", ""),
    "Dec 2022": ("The Daily Star (quoting BTRC)",
                 "https://www.thedailystar.net/business/economy/news/teletalk-falls-further-behind-amid-overall-rise-subscriber-base-3529716",
                 "2024-01-28"),
    "Dec 2023": ("MediaBangladesh.net (compiling BTRC figures)",
                 "https://www.mediabangladesh.net/mobile-operators-in-bangladesh-by-subscribers/", ""),
    "Dec 2024": ("The Daily Star (quoting BTRC)",
                 "https://www.thedailystar.net/business/news/number-mobile-subscribers-drops-3838256",
                 "2025-03-02"),
    "Nov 2025": ("The Financial Express (quoting BTRC)",
                 "https://today.thefinancialexpress.com.bd/stock-corporate/gp-loses-085m-subscribers-in-dec-amid-sim-limits-service-issues-1770401001", ""),
    "Dec 2025": ("The Financial Express (quoting BTRC)",
                 "https://today.thefinancialexpress.com.bd/stock-corporate/gp-loses-085m-subscribers-in-dec-amid-sim-limits-service-issues-1770401001", ""),
    "Jun 2026": ("MediaBangladesh.net (compiling BTRC figures)",
                 "https://www.mediabangladesh.net/mobile-operators-in-bangladesh-by-subscribers/", ""),
    "Sep 2026": ("DigiBangla Tech (BTRC figures presented in Parliament)",
                 "https://digibanglatech.news/195919", ""),
}

SUB_ENTITIES = [("grameenphone_mn", "Grameenphone"),
                ("robi_axiata_mn", "Robi Axiata"),
                ("banglalink_mn", "Banglalink"),
                ("teletalk_mn", "Teletalk"),
                ("total_mn", "Market total")]

# Per-cell overrides where the printed form differs from a plain exact
# 2dp-million figure: (period, entity) -> dict(value_type, tier, half_width
# or (lo_offset, hi_offset), raw_text, derivation, note)
SUB_OVERRIDES = {
    ("Dec 2021", "Grameenphone"): dict(raw_text="8.34 crore", half=0.05),
    ("Dec 2021", "Robi Axiata"): dict(raw_text="5.36 crore", half=0.05),
    ("Dec 2021", "Banglalink"): dict(raw_text="3.72 crore", half=0.05),
    ("Dec 2021", "Teletalk"): dict(
        value_type="rounded", tier="T3", raw_text="about 67 lakh", half=0.05,
        note="Reported as 'about 67 lakh'; bounds are half the printed "
             "lakh unit and do not capture the vagueness of 'about'."),
    ("Dec 2021", "Market total"): dict(raw_text="18.10 crore", half=0.05),
    ("Dec 2022", "Grameenphone"): dict(
        value_type="floor", tier="T3", raw_text="more than 7.93 crore",
        lo_off=0.0, hi_off=0.1,
        note="Floor only: source says 'more than 7.93 crore'; no exact "
             "figure found. hi is value+0.1 by convention, not a "
             "published upper bound."),
    ("Dec 2022", "Robi Axiata"): dict(raw_text="5.44 crore", half=0.05),
    ("Dec 2022", "Banglalink"): dict(raw_text="3.98 crore", half=0.05),
    ("Dec 2022", "Teletalk"): dict(
        value_type="derived", tier="T4", raw_text="",
        derivation="6.46 mn (end-2023, published) + 0.23 mn lost during "
                   "2023 (Daily Star) = 6.69 mn",
        half=0.055,  # summed bounds: 0.005 (6.46) + 0.05 (2.3 lakh)
        note="Derived, not directly published; treat as approximate."),
    # Dec 2024 operator figures rounded in source (see collected_data.md);
    # they sum to 187.86 mn against a reported total of 187.5 mn.
    ("Dec 2024", "Grameenphone"): dict(value_type="rounded", tier="T3",
                                       raw_text="8.45 crore", half=0.5),
    ("Dec 2024", "Robi Axiata"): dict(value_type="rounded", tier="T3",
                                      raw_text="5.71 crore", half=0.5),
    ("Dec 2024", "Banglalink"): dict(value_type="rounded", tier="T3",
                                     raw_text="3.97 crore", half=0.5),
    ("Dec 2024", "Teletalk"): dict(raw_text="65.6 lakh", half=0.005),
    ("Dec 2024", "Market total"): dict(raw_text="18.75 crore", half=0.05,
                                       note="Operator figures sum to "
                                            "187.86 mn; 0.36 mn gap is "
                                            "source rounding (known "
                                            "discrepancy, see validate.py)."),
    ("Sep 2026", "Grameenphone"): dict(raw_text="87,160,924 subscribers"),
    ("Sep 2026", "Robi Axiata"): dict(raw_text="59,233,065 subscribers"),
    ("Sep 2026", "Banglalink"): dict(raw_text="38,072,067 subscribers"),
    ("Sep 2026", "Teletalk"): dict(raw_text="6,925,490 subscribers"),
    ("Sep 2026", "Market total"): dict(raw_text="191,391,546 subscribers"),
}

FIN_ENTITY = {"Grameenphone": "Grameenphone", "Robi Axiata": "Robi Axiata",
              "Banglalink (VEON)": "Banglalink"}

# Financial metric columns: legacy column -> (metric_id, unit, half_width,
# value_type, tier). Rounded-billion figures overridden per row below.
FIN_COLUMNS = [
    ("total_revenue_bdt_mn", "total_revenue", "BDT mn", 0.5, "published", "T2"),
    ("subscribers_mn_company_reported", "subscribers_company_reported",
     "mn subscribers", 0.05, "published", "T2"),
    ("ebitda_bdt_mn", "ebitda", "BDT mn", 0.5, "published", "T2"),
    ("npat_bdt_mn", "npat", "BDT mn", 0.5, "published", "T2"),
    ("data_subscribers_mn", "data_subscribers_company",
     "mn subscribers", 0.05, "published", "T2"),
]

# (operator, period, metric_id) -> overrides for figures published rounded
# to BDT 0.1 bn (+/-50 mn) or coarser.
FIN_OVERRIDES = {
    ("Banglalink (VEON)", "FY2024", "total_revenue"): dict(
        value_type="rounded", tier="T3", half=50.0, raw_text="BDT 59.7 bn"),
    ("Banglalink (VEON)", "FY2025", "total_revenue"): dict(
        value_type="rounded", tier="T3", half=50.0, raw_text="BDT 55.9 bn"),
    ("Banglalink (VEON)", "FY2024", "ebitda"): dict(
        value_type="rounded", tier="T3", half=50.0, raw_text="BDT 20.7 bn"),
    ("Banglalink (VEON)", "FY2025", "ebitda"): dict(
        value_type="rounded", tier="T3", half=50.0, raw_text="BDT 27.5 bn"),
    ("Banglalink (VEON)", "Q4 2025", "total_revenue"): dict(
        value_type="rounded", tier="T3", half=500.0,
        raw_text="BDT 14 billion (approximate)"),
    ("Grameenphone", "Q3 2026", "npat"): dict(
        value_type="rounded", tier="T3", half=50.0, raw_text="BDT 7.5 bn"),
    ("Robi Axiata", "Q3 2025", "total_revenue"): dict(
        value_type="rounded", tier="T3", half=50.0,
        raw_text="BDT 25.1 bn (rounded in presentation)"),
    ("Robi Axiata", "Q1 2026", "total_revenue"): dict(
        value_type="rounded", tier="T3", half=50.0,
        raw_text="BDT 25.3 bn (rounded in presentation)"),
    ("Robi Axiata", "Q2 2026", "total_revenue"): dict(
        value_type="rounded", tier="T3", half=50.0,
        raw_text="BDT 27.1 bn (rounded in presentation)"),
    # Q4 2025 Robi revenue: presentation rounds to 25.8 bn but the FY2025
    # press release gives the exact 25,849 mn recorded in legacy, so it
    # stays published/exact.
}


def _fmt(x):
    """Deterministic compact number formatting."""
    if x is None or x == "":
        return ""
    s = f"{float(x):.6f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def month_end(label):
    mon, year = label.split()
    y, m = int(year), MONTHS[mon]
    return date(y, m, monthrange(y, m)[1]).isoformat()


def fin_period(label):
    """(period_start, as_of) for FY2024 / Q3 2026 style labels."""
    label = label.strip()
    if label.startswith("FY"):
        kind, y = "FY", int(label[2:])
    else:
        kind, year = label.split()
        y = int(year)
    if kind == "FY":
        return f"{y}-01-01", f"{y}-12-31"
    q = int(kind[1])
    start_m = 3 * (q - 1) + 1
    end_m = start_m + 2
    return (f"{y}-{start_m:02d}-01",
            date(y, end_m, monthrange(y, end_m)[1]).isoformat())


class SourceRegistry:
    def __init__(self):
        self.rows = []
        self._by_citation = {}

    def add(self, publisher, citation, url, published_on, tier):
        key = (publisher, citation)
        if key in self._by_citation:
            return self._by_citation[key]
        sid = f"SRC-{len(self.rows) + 1:03d}"
        self.rows.append(dict(source_id=sid, publisher=publisher,
                              citation=citation, url=url,
                              published_on=published_on, tier=tier))
        self._by_citation[key] = sid
        return sid


def migrate(data_dir=DATA):
    """Run migration; returns (observations, metrics, sources) row dicts."""
    with open(os.path.join(data_dir, "subscribers_by_operator.csv"),
              newline="", encoding="utf-8") as f:
        sub_rows = list(csv.DictReader(f))
    with open(os.path.join(data_dir, "operator_financials.csv"),
              newline="", encoding="utf-8") as f:
        fin_rows = list(csv.DictReader(f))

    sources = SourceRegistry()
    obs = []

    def emit(**kw):
        row = {k: "" for k in OBS_FIELDS}
        row.update(kw)
        row["obs_id"] = f"OBS-{len(obs) + 1:04d}"
        row["retrieved_on"] = RETRIEVED_ON
        row["evidence_file"] = EVIDENCE
        obs.append(row)

    # --- subscribers, chronological (legacy file is not sorted) ---
    for r in sorted(sub_rows, key=lambda r: month_end(r["period"])):
        period = r["period"]
        publisher, url, published_on = SUB_SOURCES[period]
        sid = sources.add(publisher, r["source"], url, published_on, "T2")
        for col, entity in SUB_ENTITIES:
            raw = (r[col] or "").strip()
            if raw == "":
                continue  # genuinely missing (Dec 2022 total); no row
            value = float(raw)
            ov = SUB_OVERRIDES.get((period, entity), {})
            half = ov.get("half", 0.005)
            lo = value + ov.get("lo_off", -half)
            hi = value + ov.get("hi_off", half)
            emit(entity=entity, metric_id="subscribers_btrc",
                 period_label=period, as_of=month_end(period),
                 value=_fmt(value), value_lo=_fmt(lo), value_hi=_fmt(hi),
                 unit="mn subscribers",
                 value_type=ov.get("value_type", "published"),
                 raw_text=ov.get("raw_text", f"{raw} mn"),
                 derivation=ov.get("derivation", ""), source_id=sid,
                 tier=ov.get("tier", "T2"), note=ov.get("note", ""))

    # --- financials, legacy order ---
    for r in fin_rows:
        operator, period = r["operator"], r["period"]
        entity = FIN_ENTITY[operator]
        start, as_of = fin_period(period)
        publisher = operator if operator != "Banglalink (VEON)" else "VEON"
        sid = sources.add(publisher, r["source"], "", "", "T2")
        base_note = ("Legacy operator label 'Banglalink (VEON)'."
                     if operator == "Banglalink (VEON)" else "")

        def emit_fin(metric_id, unit, value, half, vtype, tier,
                     raw_text, note=""):
            emit(entity=entity, metric_id=metric_id, period_label=period,
                 as_of=as_of, period_start=start, value=_fmt(value),
                 value_lo=_fmt(value - half), value_hi=_fmt(value + half),
                 unit=unit, value_type=vtype, raw_text=raw_text,
                 source_id=sid, tier=tier,
                 note=" ".join(x for x in [base_note, note] if x))

        for col, metric_id, unit, half, vtype, tier in FIN_COLUMNS:
            raw = (r[col] or "").strip()
            if raw == "":
                continue
            ov = FIN_OVERRIDES.get((operator, period, metric_id), {})
            emit_fin(metric_id, unit, float(raw),
                     ov.get("half", half), ov.get("value_type", vtype),
                     ov.get("tier", tier),
                     ov.get("raw_text", f"{raw} {unit}"))
        # ARPU: metric split by published definition, never one generic field.
        arpu_raw = (r["arpu_bdt_per_month"] or "").strip()
        measure = (r["arpu_measure"] or "").strip()
        if arpu_raw != "":
            metric_id = ("service_arpu" if measure == "Service ARPU"
                         else "arpu_annual")
            emit_fin(metric_id, "BDT/month", float(arpu_raw), 0.5,
                     "published", "T2", f"{arpu_raw} BDT/month",
                     note=f"Published measure: {measure}.")
        # Blank ARPU with an explanatory measure note (e.g. Robi FY2025,
        # Banglalink) stays missing -- no observation invented.

    metrics = [dict(zip(METRIC_FIELDS, m)) for m in METRICS]
    return obs, metrics, sources.rows


def write_all(data_dir=DATA):
    obs, metrics, sources = migrate(data_dir)
    for name, fields, rows in [("observations.csv", OBS_FIELDS, obs),
                               ("metrics.csv", METRIC_FIELDS, metrics),
                               ("sources.csv", SOURCE_FIELDS, sources)]:
        with open(os.path.join(data_dir, name), "w", newline="",
                  encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    return obs, metrics, sources


if __name__ == "__main__":
    obs, metrics, sources = write_all()
    subs = [o for o in obs if o["metric_id"] == "subscribers_btrc"]
    print(f"observations: {len(obs)} "
          f"({len(subs)} subscriber, {len(obs) - len(subs)} financial)")
    print(f"metrics: {len(metrics)}, sources: {len(sources)}")
    sys.exit(0)

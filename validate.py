#!/usr/bin/env python3
"""Validation for the MarketIQ long-format data (Phase 1).

Checks (errors fail, warnings/infos do not):
  E  schema fields, numeric value within [value_lo, value_hi], lo <= hi
  E  uniqueness of (entity, metric_id, period_label) at head of each
     supersedes chain; supersedes target exists; no cycles
  E  every row has source_id (present in sources.csv), tier in T1..T4,
     retrieved_on; value_type in published/floor/rounded/derived
  E  derived rows: tier T4 (never T1) and derivation text present
  E  ARPU observations use a definition-specific metric
     (arpu_annual / service_arpu), never a generic arpu field
  W  operator subscriber sum vs reported Market total: point gap >0.1 mn
     is a warning (Dec 2024: 187.86 vs 187.5, known source rounding);
     gap outside summed bounds is an error
  W  shares of reported total sum to 100 +/- 0.1 (same rounding cause)
  W  adjacent-period subscriber move >5% (irregular gaps; flag, not fail)
  W  financial row with revenue but no ARPU observation (partial
     disclosure, e.g. Banglalink / Robi FY2025)
  W  freshness: latest subscriber as_of older than --max-age-days
  I  period with operator subscribers but no reported total
     (Dec 2022: total never published as one figure)

CLI: python3 validate.py [--data-dir DIR] [--today YYYY-MM-DD]
     [--max-age-days N]
Exit codes: 0 = no errors (warnings allowed), 1 = errors, 2 = IO/usage.
"""
import argparse
import csv
import os
import sys
from collections import defaultdict
from datetime import date

BASE = os.path.dirname(os.path.abspath(__file__))
OPERATORS = ["Grameenphone", "Robi Axiata", "Banglalink", "Teletalk"]
VALUE_TYPES = {"published", "floor", "rounded", "derived"}
TIERS = {"T1", "T2", "T3", "T4"}
ARPU_METRICS = {"arpu_annual", "service_arpu"}


class Report:
    def __init__(self):
        self.errors, self.warnings, self.infos = [], [], []

    @property
    def ok(self):
        return not self.errors

    def render(self):
        lines = []
        for label, items in [("ERROR", self.errors),
                             ("WARNING", self.warnings),
                             ("INFO", self.infos)]:
            lines += [f"{label}: {m}" for m in items]
        lines.append(f"validation: {len(self.errors)} error(s), "
                     f"{len(self.warnings)} warning(s), "
                     f"{len(self.infos)} info")
        return "\n".join(lines)


def load_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def head_observations(obs):
    """Rows not superseded by any other row (current chain heads)."""
    superseded = {o["supersedes_obs_id"] for o in obs
                  if o.get("supersedes_obs_id")}
    return [o for o in obs if o["obs_id"] not in superseded]


def validate(obs, sources, metrics, today=None, max_age_days=62):
    rep = Report()
    today = today or date.today()
    source_ids = {s["source_id"] for s in sources}
    metric_ids = {m["metric_id"] for m in metrics}
    by_id = {}
    for o in obs:
        if o["obs_id"] in by_id:
            rep.errors.append(f"duplicate obs_id {o['obs_id']}")
        by_id[o["obs_id"]] = o

    for o in obs:
        tag = f"{o['obs_id']} ({o['entity']}/{o['metric_id']}/"
        tag += f"{o['period_label']})"
        if o["metric_id"] not in metric_ids:
            rep.errors.append(f"{tag}: unknown metric_id")
        if o["value_type"] not in VALUE_TYPES:
            rep.errors.append(f"{tag}: bad value_type {o['value_type']!r}")
        if o["tier"] not in TIERS:
            rep.errors.append(f"{tag}: bad/missing tier {o['tier']!r}")
        if not o["source_id"] or o["source_id"] not in source_ids:
            rep.errors.append(f"{tag}: missing/unknown source_id "
                              f"{o['source_id']!r}")
        if not o["retrieved_on"]:
            rep.errors.append(f"{tag}: missing retrieved_on")
        try:
            v, lo, hi = (float(o["value"]), float(o["value_lo"]),
                         float(o["value_hi"]))
        except (TypeError, ValueError):
            rep.errors.append(f"{tag}: non-numeric value/bounds")
            continue
        if lo > hi:
            rep.errors.append(f"{tag}: value_lo {lo} > value_hi {hi}")
        if not (lo - 1e-9 <= v <= hi + 1e-9):
            rep.errors.append(f"{tag}: value {v} outside bounds "
                              f"[{lo}, {hi}]")
        if o["value_type"] == "derived":
            if o["tier"] == "T1":
                rep.errors.append(f"{tag}: derived value claimed as T1")
            if o["tier"] != "T4":
                rep.errors.append(f"{tag}: derived value must be tier T4, "
                                  f"got {o['tier']}")
            if not o["derivation"].strip():
                rep.errors.append(f"{tag}: derived value without derivation")
        if "arpu" in o["metric_id"] and o["metric_id"] not in ARPU_METRICS:
            rep.errors.append(f"{tag}: ARPU without definition-specific "
                              f"metric_id")
        sup = o.get("supersedes_obs_id", "")
        if sup:
            if sup not in by_id:
                rep.errors.append(f"{tag}: supersedes unknown {sup}")
            elif (by_id[sup]["entity"], by_id[sup]["metric_id"],
                  by_id[sup]["period_label"]) != \
                    (o["entity"], o["metric_id"], o["period_label"]):
                rep.errors.append(f"{tag}: supersedes {sup} but "
                                  f"entity/metric/period differ")
    # supersedes cycles
    for o in obs:
        seen, cur = set(), o
        while cur.get("supersedes_obs_id"):
            nxt = cur["supersedes_obs_id"]
            if nxt in seen or nxt not in by_id:
                if nxt in seen:
                    rep.errors.append(f"{o['obs_id']}: supersedes cycle")
                break
            seen.add(nxt)
            cur = by_id[nxt]

    heads = head_observations(obs)
    seen_keys = {}
    for o in heads:
        key = (o["entity"], o["metric_id"], o["period_label"])
        if key in seen_keys:
            rep.errors.append(
                f"duplicate head observation for {key}: "
                f"{seen_keys[key]} and {o['obs_id']} "
                f"(use supersedes_obs_id for a revision)")
        seen_keys[key] = o["obs_id"]

    # --- subscriber reconciliation per period ---
    subs = defaultdict(dict)  # period -> entity -> obs
    for o in heads:
        if o["metric_id"] == "subscribers_btrc":
            subs[o["period_label"]][o["entity"]] = o
    for period in sorted(subs, key=lambda p: subs[p][OPERATORS[0]]["as_of"]
                         if OPERATORS[0] in subs[p] else p):
        rows = subs[period]
        ops = [rows[e] for e in OPERATORS if e in rows]
        if len(ops) < len(OPERATORS):
            rep.warnings.append(f"{period}: only {len(ops)} of 4 operators "
                                f"present")
            continue
        op_sum = sum(float(o["value"]) for o in ops)
        total = rows.get("Market total")
        if total is None:
            rep.infos.append(
                f"{period}: no reported Market total (not published as "
                f"one figure); operator sum is {op_sum:.2f} mn -- left "
                f"missing, not invented")
            continue
        tv = float(total["value"])
        gap = op_sum - tv
        lo = sum(float(o["value_lo"]) for o in ops)
        hi = sum(float(o["value_hi"]) for o in ops)
        if not (lo - float(total["value_hi"]) <= 0
                <= hi - float(total["value_lo"])):
            rep.errors.append(
                f"{period}: operator sum {op_sum:.2f} mn cannot reconcile "
                f"with reported total {tv:.2f} mn within bounds "
                f"[{lo:.2f}, {hi:.2f}]")
        elif abs(gap) > 0.1:
            rep.warnings.append(
                f"{period}: operator sum {op_sum:.2f} mn vs reported "
                f"total {tv:.2f} mn (gap {gap:+.2f} mn) -- known source "
                f"rounding discrepancy; within summed bounds "
                f"[{lo:.2f}, {hi:.2f}], not silently adjusted")
        share_sum = sum(float(o["value"]) / tv * 100 for o in ops)
        if abs(share_sum - 100) > 0.1:
            rep.warnings.append(
                f"{period}: operator shares of reported total sum to "
                f"{share_sum:.2f}% (outside 100 +/- 0.1; same rounding "
                f"discrepancy as above)")

    # --- adjacent-period moves >5% ---
    by_entity = defaultdict(list)
    for o in heads:
        if o["metric_id"] == "subscribers_btrc":
            by_entity[o["entity"]].append(o)
    for entity, rows in by_entity.items():
        rows.sort(key=lambda o: o["as_of"])
        for a, b in zip(rows, rows[1:]):
            va, vb = float(a["value"]), float(b["value"])
            if va and abs(vb / va - 1) > 0.05:
                rep.warnings.append(
                    f"{entity}: {a['period_label']} {va:.2f} -> "
                    f"{b['period_label']} {vb:.2f} mn "
                    f"({(vb / va - 1) * 100:+.1f}%, irregular gap; "
                    f"verify against source, not annualised)")

    # --- partial financial disclosure: revenue without any ARPU ---
    fin = defaultdict(set)
    for o in heads:
        if o["metric_id"] in ("total_revenue",) or \
                o["metric_id"] in ARPU_METRICS:
            fin[(o["entity"], o["period_label"])].add(o["metric_id"])
    for (entity, period), mets in sorted(fin.items()):
        if "total_revenue" in mets and not (mets & ARPU_METRICS):
            rep.warnings.append(
                f"{entity} {period}: revenue present but no ARPU "
                f"observation (partial disclosure; ARPU not published "
                f"or not collected -- left missing)")

    # --- freshness ---
    sub_dates = [o["as_of"] for o in heads
                 if o["metric_id"] == "subscribers_btrc"]
    if sub_dates:
        latest = max(sub_dates)
        age = (today - date.fromisoformat(latest)).days
        if age > max_age_days:
            rep.warnings.append(
                f"freshness: latest subscriber period ends {latest}, "
                f"{age} days before {today.isoformat()} "
                f"(threshold {max_age_days}); add the newest published "
                f"BTRC month via add_observation.py")
    return rep


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", default=os.path.join(BASE, "data"))
    ap.add_argument("--today", default=None, help="YYYY-MM-DD")
    ap.add_argument("--max-age-days", type=int, default=62)
    args = ap.parse_args(argv)
    try:
        obs = load_csv(os.path.join(args.data_dir, "observations.csv"))
        sources = load_csv(os.path.join(args.data_dir, "sources.csv"))
        metrics = load_csv(os.path.join(args.data_dir, "metrics.csv"))
    except OSError as e:
        print(f"cannot read data: {e}", file=sys.stderr)
        return 2
    today = date.fromisoformat(args.today) if args.today else None
    rep = validate(obs, sources, metrics, today=today,
                   max_age_days=args.max_age_days)
    print(f"{len(obs)} observations "
          f"({len(head_observations(obs))} chain heads), "
          f"{len(sources)} sources, {len(metrics)} metrics")
    print(rep.render())
    return 0 if rep.ok else 1


if __name__ == "__main__":
    sys.exit(main())

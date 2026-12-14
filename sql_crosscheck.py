#!/usr/bin/env python3
"""SQLite cross-check for MarketIQ analytics (Phase 4).

Loads data/observations.csv into an in-memory SQLite database, computes
subscriber share and net additions in SQL (window SUM and LAG), and
compares them with the pandas implementation in analytics2.py.

This is an independent-implementation check, not a second data source:
both sides read the same observations. Chain heads only (rows that no
other row supersedes), matching analytics2.load_observations().

CLI: python3 sql_crosscheck.py [--tolerance 1e-9]
Exit codes: 0 = match within tolerance, 1 = mismatch, 2 = IO/usage.
"""
import argparse
import csv
import os
import sqlite3
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
OPERATORS = ("Grameenphone", "Robi Axiata", "Banglalink", "Teletalk")

SCHEMA = """
CREATE TABLE observations (
    obs_id TEXT PRIMARY KEY,
    entity TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    period_label TEXT NOT NULL,
    as_of TEXT NOT NULL,
    value REAL NOT NULL,
    value_lo REAL,
    value_hi REAL,
    tier TEXT,
    supersedes_obs_id TEXT
);
-- Chain heads: rows no other row supersedes.
CREATE VIEW heads AS
SELECT * FROM observations
WHERE obs_id NOT IN (SELECT supersedes_obs_id FROM observations
                     WHERE supersedes_obs_id IS NOT NULL
                       AND supersedes_obs_id <> '');
CREATE VIEW subs AS
SELECT entity AS operator, period_label, as_of, value AS subscribers_mn
FROM heads
WHERE metric_id = 'subscribers_btrc'
  AND entity IN ('Grameenphone', 'Robi Axiata', 'Banglalink', 'Teletalk');
-- Share % on the declared operator-sum base (same base as analytics2).
CREATE VIEW share AS
SELECT operator, period_label, as_of, subscribers_mn,
       SUM(subscribers_mn) OVER (PARTITION BY period_label) AS operator_sum_mn,
       100.0 * subscribers_mn
           / SUM(subscribers_mn) OVER (PARTITION BY period_label) AS share_pct
FROM subs;
-- Net additions between adjacent observed periods, per operator.
-- Gap months from as_of year/month, matching analytics2._months_between.
CREATE VIEW net_adds AS
SELECT operator,
       LAG(period_label) OVER w AS from_period,
       period_label AS to_period,
       (CAST(strftime('%Y', as_of) AS INTEGER)
        - CAST(strftime('%Y', LAG(as_of) OVER w) AS INTEGER)) * 12
       + (CAST(strftime('%m', as_of) AS INTEGER)
          - CAST(strftime('%m', LAG(as_of) OVER w) AS INTEGER)) AS gap_months,
       subscribers_mn - LAG(subscribers_mn) OVER w AS net_additions_mn
FROM subs
WINDOW w AS (PARTITION BY operator ORDER BY as_of);
"""


def build_db(path=None):
    path = path or os.path.join(BASE, "data", "observations.csv")
    con = sqlite3.connect(":memory:")
    con.executescript(SCHEMA)
    with open(path, newline="", encoding="utf-8") as fh:
        rows = [(r["obs_id"], r["entity"], r["metric_id"], r["period_label"],
                 r["as_of"], float(r["value"]),
                 float(r["value_lo"]) if r["value_lo"] else None,
                 float(r["value_hi"]) if r["value_hi"] else None,
                 r["tier"], r["supersedes_obs_id"] or None)
                for r in csv.DictReader(fh)]
    con.executemany("INSERT INTO observations VALUES (?,?,?,?,?,?,?,?,?,?)",
                    rows)
    return con


def sql_share(con):
    return {(op, per): (subs, total, share) for op, per, subs, total, share in
            con.execute("SELECT operator, period_label, subscribers_mn,"
                        " operator_sum_mn, share_pct FROM share")}


def sql_net_adds(con):
    return {(op, frm, to): (gap, change)
            for op, frm, to, gap, change in con.execute(
                "SELECT operator, from_period, to_period, gap_months,"
                " net_additions_mn FROM net_adds"
                " WHERE from_period IS NOT NULL")}


def crosscheck(tolerance=1e-9, path=None):
    """Return (ok, report_lines, max_abs_diff)."""
    import analytics2 as B

    con = build_db(path)
    obs = B.load_observations(path)
    lines, max_diff, ok = [], 0.0, True

    # --- share -------------------------------------------------------
    sql = sql_share(con)
    sh = B.shares(obs)
    if len(sql) != len(sh):
        ok = False
        lines.append(f"share row count: SQL {len(sql)} vs pandas {len(sh)}")
    for _, r in sh.iterrows():
        key = (r["Operator"], r["Period"])
        if key not in sql:
            ok = False
            lines.append(f"share missing in SQL: {key}")
            continue
        subs, total, share = sql[key]
        for label, a, b in (("subscribers", subs, r["Subscribers (mn)"]),
                            ("operator sum", total, r["Operator sum (mn)"]),
                            ("share %", share,
                             r["Share % (operator-sum base)"])):
            diff = abs(a - b)
            max_diff = max(max_diff, diff)
            if diff > tolerance:
                ok = False
                lines.append(f"share mismatch {key} {label}: "
                             f"SQL {a!r} vs pandas {b!r}")
    lines.append(f"share: {len(sh)} operator-periods compared")

    # --- net adds (operators only; market-total row is pandas-side) --
    sql_na = sql_net_adds(con)
    na = B.net_adds(obs)
    na = na[na.Operator.isin(B.OPERATORS)]
    if len(sql_na) != len(na):
        ok = False
        lines.append(f"net-adds row count: SQL {len(sql_na)} "
                     f"vs pandas {len(na)}")
    for _, r in na.iterrows():
        key = (r["Operator"], r["From"], r["To"])
        if key not in sql_na:
            ok = False
            lines.append(f"net adds missing in SQL: {key}")
            continue
        gap, change = sql_na[key]
        if gap != r["Gap (months)"]:
            ok = False
            lines.append(f"net adds gap mismatch {key}: "
                         f"SQL {gap} vs pandas {r['Gap (months)']}")
        diff = abs(change - r["Net additions (mn)"])
        max_diff = max(max_diff, diff)
        if diff > tolerance:
            ok = False
            lines.append(f"net adds mismatch {key}: SQL {change!r} "
                         f"vs pandas {r['Net additions (mn)']!r}")
        per_month_diff = abs(change / gap - r["Net adds per month (mn)"])
        max_diff = max(max_diff, per_month_diff)
        if per_month_diff > tolerance:
            ok = False
            lines.append(f"net adds/month mismatch {key}")
    lines.append(f"net adds: {len(na)} operator intervals compared "
                 f"(LAG in SQL vs adjacent-period loop in pandas)")
    lines.append(f"max abs difference: {max_diff:.3e} "
                 f"(tolerance {tolerance:.0e})")
    return ok, lines, max_diff


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tolerance", type=float, default=1e-9)
    ap.add_argument("--data", default=None,
                    help="observations.csv path (default data/observations.csv)")
    args = ap.parse_args(argv)
    try:
        ok, lines, _ = crosscheck(args.tolerance, args.data)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for line in lines:
        print(("OK   " if ok else "FAIL ") + line if "mismatch" in line
              or "missing" in line or "count" in line else line)
    print("SQL cross-check:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

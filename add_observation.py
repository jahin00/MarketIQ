#!/usr/bin/env python3
"""Assisted, auditable append of new MarketIQ observations.

Manual collection stays manual (no scraper); this script makes it safe:
fill data/add_observation_template.csv (copy it, one row per new value,
obs_id left blank), then

    python3 add_observation.py my_new_rows.csv [--dry-run]

It validates the merged dataset first and appends only if there are no
validation errors. Append-only: existing rows are never edited or
overwritten. To revise a published value, add a new row for the same
entity/metric/period with supersedes_obs_id set to the old obs_id; the
old row stays in the file as history. Each append adds a line to
data/CHANGELOG_DATA.md.

New sources: add the source row to data/sources.csv first (new SRC-id),
then reference it. Exit codes: 0 appended/dry-run ok, 1 validation
refused, 2 IO/usage.
"""
import argparse
import csv
import os
import sys
from datetime import date

import validate as validate_mod
from migrate import OBS_FIELDS

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")


def next_obs_id(obs):
    nums = [int(o["obs_id"].split("-")[1]) for o in obs
            if o["obs_id"].startswith("OBS-")]
    return (max(nums) + 1) if nums else 1


def append_rows(candidate_path, data_dir=DATA, dry_run=False, today=None):
    """Returns (exit_code, message)."""
    today = today or date.today()
    try:
        obs = validate_mod.load_csv(os.path.join(data_dir,
                                                 "observations.csv"))
        sources = validate_mod.load_csv(os.path.join(data_dir,
                                                     "sources.csv"))
        metrics = validate_mod.load_csv(os.path.join(data_dir,
                                                     "metrics.csv"))
        candidates = validate_mod.load_csv(candidate_path)
    except OSError as e:
        return 2, f"cannot read input: {e}"
    if not candidates:
        return 2, "candidate file has no rows"
    missing_cols = [c for c in OBS_FIELDS
                    if c not in candidates[0] and c != "obs_id"]
    if missing_cols:
        return 2, f"candidate file missing columns: {missing_cols}"

    n = next_obs_id(obs)
    new_rows = []
    for c in candidates:
        row = {k: (c.get(k) or "").strip() for k in OBS_FIELDS}
        if row["obs_id"]:
            return 1, ("candidate obs_id must be blank; ids are assigned "
                       "on append (use supersedes_obs_id for revisions)")
        row["obs_id"] = f"OBS-{n:04d}"
        n += 1
        if not row["retrieved_on"]:
            row["retrieved_on"] = today.isoformat()
        new_rows.append(row)

    rep = validate_mod.validate(obs + new_rows, sources, metrics,
                                today=today)
    if not rep.ok:
        return 1, ("refused -- merged data fails validation:\n"
                   + rep.render())
    if dry_run:
        return 0, (f"dry run ok: {len(new_rows)} row(s) would be appended "
                   f"as {new_rows[0]['obs_id']}..{new_rows[-1]['obs_id']}\n"
                   + rep.render())

    with open(os.path.join(data_dir, "observations.csv"), "a", newline="",
              encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=OBS_FIELDS, lineterminator="\n")
        w.writerows(new_rows)
    changelog = os.path.join(data_dir, "CHANGELOG_DATA.md")
    with open(changelog, "a", encoding="utf-8") as f:
        for r in new_rows:
            rev = (f" superseding {r['supersedes_obs_id']}"
                   if r["supersedes_obs_id"] else "")
            f.write(f"- {today.isoformat()}: appended {r['obs_id']} "
                    f"{r['entity']} {r['metric_id']} {r['period_label']} "
                    f"= {r['value']} {r['unit']} "
                    f"({r['value_type']}, {r['tier']}, "
                    f"{r['source_id']}){rev}\n")
    return 0, (f"appended {len(new_rows)} row(s) "
               f"{new_rows[0]['obs_id']}..{new_rows[-1]['obs_id']}; "
               f"changelog updated\n" + rep.render())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("candidate_csv")
    ap.add_argument("--data-dir", default=DATA)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    code, msg = append_rows(args.candidate_csv, args.data_dir,
                            dry_run=args.dry_run)
    print(msg, file=sys.stderr if code else sys.stdout)
    return code


if __name__ == "__main__":
    sys.exit(main())

# MarketIQ data changelog

Append-only log of observation additions and revisions. Existing rows in
observations.csv are never edited; a revision is a new row whose
supersedes_obs_id points at the row it replaces.

- 2026-12-14: Phase 1 migration created observations.csv / metrics.csv /
  sources.csv from the legacy subscribers_by_operator.csv and
  operator_financials.csv (legacy files kept untouched). Dec 2022 Market
  total left missing (never published as one figure). No Oct 2026 row:
  unverified, not added.

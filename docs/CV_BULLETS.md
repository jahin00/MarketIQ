# MarketIQ — CV bullets (honest, verified numbers only)

Source for every number: [../CLAIMS.md](../CLAIMS.md), verified
2026-12-14. Pick 2–3; do not add automation, live-data, or
forecasting language — collection is manual and validated.

- Built MarketIQ, a Streamlit market-intelligence app tracking
  Bangladesh's four mobile operators on published BTRC and
  operator-disclosure data: 85 long-format observations, each with
  source citation, quality tier, and uncertainty bounds for rounded,
  floor, and derived values.
- Implemented subscriber/revenue HHI and effective-competitor
  analysis (HHI 3,440 Sep 2026, broadly flat since Dec 2021), a
  same-base revenue-share-minus-subscriber-share gap (Grameenphone
  +3.36 pp, Banglalink −3.14 pp, FY2025), net additions per month
  with bound-derived intervals over irregular periods, and a revenue
  bridge with an explicit residual.
- Designed the data layer for auditability: append-only revisions,
  validation suite (schema, sums, shares, tiers, freshness),
  definition-separated ARPU panels, a claim ledger tying every
  published number to evidence, and an independent SQLite
  cross-check (window SUM, LAG) matching the pandas analytics.
- Covered by 57 unit tests across data integrity, analytics
  identities, presentation guardrails, and packaging, plus a CI
  workflow running tests, data validation, and the SQL cross-check;
  exports a 10-slide, source-footnoted deck from the same verified
  figures.

Do not claim: automation of collection, a live data feed,
forecasting, churn or MNP analysis, revenue for the whole market,
or a single weighted operator ranking — none of these exist in the
project, by design.

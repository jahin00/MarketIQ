# MarketIQ

Bangladesh mobile-market intelligence on published data: subscriber
shares, concentration, and operator revenue for the four mobile
operators, with per-value provenance, quality tiers, and uncertainty
bounds — and explicit labels on everything the data cannot support.

> Repository URL: not published yet. Replace this line with the clone
> URL after the first push; no URL is claimed before then.

![Deck chart: subscriber share at observed dates and HHI](docs/charts/share_hhi.png)
*Deck chart (matplotlib, from the bundled observations) — not an app
screenshot. See [docs/SCREENSHOTS.md](docs/SCREENSHOTS.md).*

## Three questions, answered as of Sep 2026

Data as of: subscribers Sep 2026; financials FY2025 plus Q3 2026 where
published. Every number below is in [CLAIMS.md](CLAIMS.md) with its
evidence and verification date (2026-12-14).

1. **Who is winning subscribers?** Robi Axiata added the most in the
   latest interval, +0.66 mn (Jun → Sep 2026); Grameenphone still
   leads with 87.16 mn and 45.5% share. Market total 191.39 mn
   (Sep 2026, tier T2).
2. **Who earns more or less than their subscriber share?**
   Grameenphone's revenue share sat +3.36 pp above its subscriber
   share in FY2025 (index 1.072); Banglalink sat −3.14 pp below
   (index 0.850), same 3-operator base on both sides. Big-3 reported
   revenue (Grameenphone + Robi + Banglalink; Teletalk publishes none)
   moved BDT 317.65 bn (FY2024) → BDT 313.88 bn (FY2025).
3. **How concentrated is the market, and is that changing?**
   Broadly flat: subscriber HHI 3,440 in Sep 2026 against 3,440 in
   Dec 2021, about 2.9 effective competitors; exact range across the
   8 observed periods 3,332–3,444.

## Data, provenance, coverage

- **85 observations** in long format (`data/observations.csv`):
  39 subscriber (8 BTRC periods, Dec 2021–Sep 2026, irregular gaps,
  4 operators) and 46 financial (3 operators; Teletalk publishes no
  financials). Each row carries value, uncertainty bounds
  (`value_lo`/`value_hi`), value type (published / floor / rounded /
  derived), source, quality tier, and retrieval date.
- **Tiers:** T1 primary document archived by the author (none yet —
  stated, not hidden), T2 press/company quoting exact figures,
  T3 press rounded or floor figures, T4 derived. KPI cards show the
  worst tier among their inputs.
- **Known gaps, kept visible:** the Dec 2022 market total was never
  published as one figure and is left missing; Teletalk Dec 2022 is
  derived (T4); Grameenphone Dec 2022 is a floor ("more than"
  79.3 mn, stored as bounds 79.3–79.4). Dec 2024 operator values sum
  to 187.86 mn against a reported total of 187.5 mn — a known
  source-rounding discrepancy, flagged by validation, never adjusted.
- **Not included:** churn or MNP flows, regional splits, spectrum
  holdings, capex, voice/data revenue mix, and any Oct 2026 figure
  (unverified). Collection is manual; there is no scraper and no
  live feed.

## Run it (3 commands)

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python validate.py
.venv/bin/streamlit run app.py --server.port 8503
```

Then open http://localhost:8503. On Windows, `Launch MarketIQ.bat`
does the same setup and opens the app window; `Stop MarketIQ.bat`
stops it. Sections: Market Brief, Subscribers, Money, Operators,
Data & Methods, Upload & Check (uploads are labelled UNVERIFIED and
never enter the bundled charts or deck).

## Architecture

```
collected sources (data/collected_data.md)
  → observations / metrics / sources (data/*.csv, long format, bounds + tiers)
  → validation (validate.py: schema, sums, shares, tiers, freshness)
  → analytics (analytics2.py; legacy analytics.py retained)
  → app (app.py + brief.py) and deck (deck.py → PPTX)
```

An independent SQL implementation (`sql_crosscheck.py`) recomputes
share and net additions in SQLite (window SUM, LAG) from the same
observations and compares against pandas: 32 operator-periods and
28 operator intervals, max abs difference 2.8e-14 at a 1e-9 tolerance.

## Metric definitions (summary)

Full definitions live in `data/metrics.csv`; the app's Data & Methods
page renders them so they cannot drift from the data.

- **Share %** — operator subscribers ÷ operator-sum for that period
  (declared base, used for every period so Dec 2022 is included and
  shares sum to 100). The published total is carried alongside.
- **HHI** — sum of squared percentage shares (0–10,000), displayed to
  the nearest 10. Effective competitors = 10,000 ÷ HHI.
- **Net additions per month** — change between adjacent observed
  periods ÷ actual gap in months, with the uncertainty interval from
  the bounds; intervals covering zero are labelled not distinguishable
  from zero. Annualised growth only for gaps of 6+ months.
- **Revenue–subscriber gap (pp)** — revenue share minus subscriber
  share on the same 3-operator base; gaps sum to zero by construction
  (tested). Index = revenue share ÷ subscriber share.
- **ARPU** — two panels, never merged: reported ARPU split by
  definition (`arpu_annual` vs `service_arpu`, within-operator trend
  only, no cross-operator ranking), and a labelled like-for-like proxy
  (total revenue ÷ average subscribers ÷ months).
- **Revenue bridge** — operator contributions first; midpoint
  price/volume split only where published ARPU definitions allow,
  with the residual shown and the split marked not explanatory when
  the residual exceeds 25% of the reported change.

## Limitations — what is not claimed

- Subscriptions are not unique people (multi-SIM use is common);
  BTRC counts biometrically verified connections active in the
  preceding 90 days.
- Subscriber figures are mostly T2/T3 (press reporting BTRC), not
  archived primary documents; no T1 claim is made.
- Irregular periods: no interpolation, no smooth monthly line, no
  annualising short gaps.
- No forecasting, no churn/MNP computation, no revenue figure for
  the whole market (Teletalk publishes none — "Big-3 reported
  revenue" only),
  no cross-operator ARPU ranking on mixed definitions, no single
  weighted operator ranking (a rank matrix shows raw values instead).
- Company-reported bases differ from BTRC counts by definition
  (e.g. Banglalink Dec 2025: VEON 34.4 mn vs BTRC 37.52 mn); gaps are
  shown, never adjusted.

## Tests

```bash
python -m unittest test_phase1 test_phase2 test_phase3 test_phase4
python validate.py          # 0 errors expected; warnings are documented
python sql_crosscheck.py    # SQL vs pandas agreement
```

CI (`.github/workflows/tests.yml`) runs the same commands on push.
Validation currently reports 0 errors with documented warnings
(Dec 2024 rounding, large adjacent moves, partial ARPU disclosure,
freshness).

## Update procedure

1. Record the new figure and its source in `data/collected_data.md`.
2. Fill a row in `data/add_observation_template.csv` (raw text as
   published, e.g. "8.72 crore"; bounds and tier set honestly).
3. Run `python add_observation.py` — it validates the merged data
   before appending, appends only (corrections supersede, never
   overwrite), and writes a `data/CHANGELOG_DATA.md` line.
4. Run `python validate.py` and the tests; add any new headline
   number to `CLAIMS.md` before using it anywhere.

## Related project

TowerIQ is a separate project on synthetic tower-operations data;
MarketIQ uses only published real figures, and the two datasets are
never blended.

## Licence

MIT — see [LICENSE](LICENSE). Version 2.0.0; see
[CHANGELOG.md](CHANGELOG.md) and [docs/CASE_STUDY.md](docs/CASE_STUDY.md).

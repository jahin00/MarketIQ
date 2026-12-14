# Screenshots to capture (Jahin, locally)

App screenshots must be captured from the running app on Windows —
they are **not** generated here, and nothing in this repo fakes them.
Stop the old app fully, launch fresh (`Launch MarketIQ.bat`), then
capture at a 1440×920 window (the launcher's app-window size):

1. `01-market-brief.png` — Market Brief: KPI strip with tier badges
   and the three answers visible without scrolling.
2. `02-subscribers.png` — Subscribers: share at observed dates and
   variable-width net-adds bars with interval whiskers.
3. `03-money-gap.png` — Money: FY2024/FY2025 gap dumbbell.
4. `04-money-bridge.png` — Money: bridge waterfall with the residual
   marked not explanatory.
5. `05-operators.png` — Operators: rank matrix and BTRC-vs-company
   reconciliation.
6. `06-data-methods.png` — Data & Methods: coverage heatmap by tier
   (Dec 2022 total missing, Teletalk T4) and validation summary.
7. `07-upload-unverified.png` — Upload & Check with the UNVERIFIED
   banner visible (use any sample CSV).
8. `08-mobile-brief.png` — Market Brief at a narrow (~390px) width:
   KPI rows capped at two columns, no horizontal scroll.

Save under `docs/screenshots/` and reference the first in README.md
(replacing or alongside the deck chart) once captured.

## Deck charts already exported (not app screenshots)

`docs/charts/*.png` are the deck's matplotlib charts, exported
headless from the bundled observations and composited on white.
They are labelled deck charts wherever used — never presented as
app screenshots:

- `share_hhi.png` — share at observed dates + HHI trend
- `net_adds.png` — net additions per month by operator
- `gap.png` — revenue-share minus subscriber-share dumbbell
- `bridge.png` — Big-3 revenue bridge + GP price/volume residual
- `arpu.png` — ARPU Panel A (reported, by definition) + Panel B proxy
- `reconciliation.png` — BTRC vs company-reported bases

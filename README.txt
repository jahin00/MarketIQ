MarketIQ — Telecom Market Benchmarking & Executive Intelligence Platform
=========================================================================
Sibling of IntegrityIQ: an automated system, not a one-off report.

RUN: double-click "Launch MarketIQ.bat" (opens on port 8503), or
     python -m streamlit run app.py --server.port 8503
Needs: streamlit, pandas, plotly, python-pptx, matplotlib
(pip install streamlit pandas plotly python-pptx matplotlib).

WHAT IT DOES
- Loads BTRC subscriber data + published operator financials (bundled,
  Dec 2021 - Sep 2026, every figure sourced in data/collected_data.md).
  Upload a newer subscribers CSV in the sidebar to re-run everything.
- Overview: KPI cards, share trend, auto-computed market movements.
- Benchmarking: subscriber levels, published ARPU, FY revenue, a 3D
  market-landscape plot, and a competitive scorecard.
- Executive KPIs (v1.1): generated variance commentary, revenue-share
  vs subscriber-share gap, published ARPU beside a clearly-labelled
  total-revenue-per-subscriber proxy (average base, not period-end),
  EBITDA/NPAT margins and data penetration where published, net
  additions + share change in bps by interval, YoY revenue bridge,
  subscriber bridge, Robi five-quarter QoQ series, CSV downloads, and
  an explicit list of metrics the current data cannot support.
- Methodology & Sources (v1.1): source register, definition and
  comparability caveats (BTRC 90-day-active vs company-reported bases,
  ARPU vs Service ARPU), period-alignment and restatement rules,
  unsupported-metrics list and data dictionary — downloadable as
  METHODOLOGY.md + data_dictionary.csv (also shipped in the folder).
- Deep-Dive: automatic event detection (flags the Dec 2025 SIM-limit
  shock by itself) + compare-any-two-periods driver chart.
- Scenario Simulator: sliders for price / growth / ARPU mix against
  Robi's published FY2025 revenue base, with a system verdict.
- Data Quality: IntegrityIQ-style checks (completeness, duplicates,
  totals reconciliation, share integrity, declared gaps) with a score.
- Executive Report: an auto-generated briefing note from the computed
  numbers (downloadable Markdown), the dataset as CSV, AND a full
  8-slide executive PowerPoint deck generated live from the loaded
  data (deck.py) — upload new data and the deck regenerates.
- Appearance: 6 colour themes x 4 backgrounds in the sidebar.

The static deck + workbook in ../robi-benchmark/ are exports of the
same analysis; this app is the living system behind them.

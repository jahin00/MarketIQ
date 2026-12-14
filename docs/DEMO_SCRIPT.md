# MarketIQ demo script (3 minutes)

Numbers as of Sep 2026 subscribers / FY2025 financials; all in
[../CLAIMS.md](../CLAIMS.md). Stop any old app instance first, then
`Launch MarketIQ.bat` (Windows) or
`streamlit run app.py --server.port 8503`.

**0:00 — The problem (Market Brief on screen).**
"BTRC publishes subscriber data irregularly, and the operators
disclose revenue and ARPU on different definitions. MarketIQ
assembles the published figures into a comparable view — and labels
every number with where it came from and how much to trust it."

**0:20 — Three questions (Market Brief KPI strip + answers).**
"Market is 191.39 million subscriptions, Sep 2026, tier T2.
Grameenphone leads at 87.16 million, 45.5% share — but Robi added
the most in the latest interval, +0.66 million Jun to Sep.
Concentration: HHI 3,440, the same as Dec 2021 — about 2.9 effective
competitors. Flat is a finding."

**0:55 — Money (Money section, gap dumbbell).**
"Revenue share versus subscriber share, same 3-operator base both
sides: Grameenphone +3.36 points in FY2025, Banglalink −3.14, and
the gaps sum to zero — that identity is unit-tested. Big-3 reported
revenue fell 317.65 to 313.88 billion taka; the bridge shows
Banglalink −3.80 of the −3.77. Where the price/volume split's
residual is too large, the app says 'not explanatory' instead of
dressing it up."

**1:40 — Data & Methods (the differentiator; linger here).**
"85 observations, each with uncertainty bounds, a source, and a
quality tier. The coverage heatmap shows the holes: Dec 2022 total
never published, Teletalk that month derived, no T1 primary sources
yet — visible, not hidden. Dec 2024 sums to 187.86 against a
reported 187.5; validation flags it as source rounding and nothing
is silently adjusted. ARPU is two panels because the definitions
differ; there is no cross-operator ARPU ranking."

**2:30 — Deck + close (download button, limitations).**
"One click exports a 10-slide deck: insight titles, source and tier
footer on every slide, limitations appendix. What it does not do:
no forecasting, no churn computation, no scraping — collection is
manual and validated on append. An independent SQL implementation
recomputes share and net additions and matches pandas to 2.8e-14.
The point of the project: real public data is messy, and the
discipline is in labelling it, not smoothing it over."

# MarketIQ claim ledger

Every claim made in the README, deck, demo or CV must appear here with its
evidence and verification date. Only verified claims are listed; anything
not in this ledger is not claimed.

| Claim | Evidence | Verified on |
|---|---|---|
| Subscriber-market HHI (4 operators, shares of operator sum) by period: Dec 2021 3,440; Dec 2022 3,350; Dec 2023 3,332; Dec 2024 3,406; Nov 2025 3,432; Dec 2025 3,424; Jun 2026 3,444; Sep 2026 3,440. Effective competitors ≈2.9–3.0 throughout; concentration broadly flat. | Computed from data/subscribers_by_operator.csv (now data/observations.csv, metric subscribers_btrc); HHI = sum of squared percentage shares, reported to nearest 10 in prose | 2026-12-14 |
| FY2025 revenue-share minus subscriber-share gap, same 3-operator base on both sides: Grameenphone +3.36pp, Banglalink −3.14pp. | analytics.py revenue_share_gap() read and checked: revenue share of the 3 publishing operators vs subscriber share on the same 3-operator base (no denominator mismatch) | 2026-12-14 |
| Big-3 reported revenue (Grameenphone + Robi + Banglalink; Teletalk publishes none, so this is not whole-market revenue): BDT 317.65bn FY2024 → BDT 313.88bn FY2025. | Sum of total_revenue observations FY2024 (158,447 + 99,502 + 59,700 = 317,649 BDT mn) and FY2025 (158,057 + 99,922 + 55,900 = 313,879 BDT mn) in data/observations.csv | 2026-12-14 |
| Dataset: 8 BTRC subscriber periods (Dec 2021–Sep 2026, irregular), 4 operators; 13 operator financial rows (3 operators). Dec 2022 market total was never published as one figure and is left missing; Teletalk Dec 2022 is derived; Grameenphone Dec 2022 is a floor. | data/observations.csv (85 observations: 39 subscriber, 46 financial), data/sources.csv, data/collected_data.md gaps section | 2026-12-14 |
| Dec 2024 operator subscribers sum to 187.86 mn against a reported total of 187.5 mn — a known source-rounding discrepancy, flagged by validate.py, not adjusted. | validate.py output 2026-12-14; collected_data.md Dec 2024 note | 2026-12-14 |

| Big-3 reported-revenue HHI: FY2024 3,823, FY2025 3,866 (effective competitors 2.62 → 2.59). Two points only, shown as bars, not a trend. | analytics2.py hhi_revenue() over total_revenue observations; test_phase2.py | 2026-12-14 |
| FY2024 revenue-subscriber gap, same 3-operator base: Grameenphone +3.27pp, Robi −0.17pp, Banglalink −3.10pp; FY2025 index (rev share / sub share): GP 1.072, Robi 0.993, Banglalink 0.850. Gaps sum to zero both years. | analytics2.py revenue_subscriber_gap(); test_phase2.py identity tests | 2026-12-14 |
| Net additions Jun → Sep 2026 (3 months): GP +0.57 mn, Robi +0.66 mn, Banglalink +0.21 mn, Teletalk +0.13 mn; all distinguishable from zero on Phase 1 bounds. Teletalk Dec 2025 → Jun 2026 change (0.00 mn) is not distinguishable from zero. | analytics2.py net_adds() with bound-derived intervals; test_phase2.py | 2026-12-14 |
| Revenue bridge FY2024 → FY2025 contributions: GP −0.39 bn, Robi +0.42 bn, Banglalink −3.80 bn, summing to −3.77 bn. Midpoint price/volume split is possible only for GP (published annual ARPU both years: volume +1.80 bn, price −4.02 bn) and its residual (+1.84 bn) exceeds 25% of GP's reported change, so the split is marked not explanatory. Robi and Banglalink are not decomposable on published ARPU. | analytics2.py revenue_bridge2(); test_phase2.py | 2026-12-14 |
| Total-revenue proxy sits 1.00–1.05× the published ARPU figure where both exist for the same period (GP/Robi FY2024, GP FY2025, GP/Robi Q3 2026); no proxy/published ratio falls outside 0.8–1.2. | analytics2.py arpu_panel_b(); test_phase2.py | 2026-12-14 |
| BTRC vs company-reported base, Dec 2025: Banglalink VEON 34.4 mn vs BTRC 37.52 mn (−3.12 mn, −8.3%); GP 83.9 vs 84.16 mn; Robi 57.4 vs 57.40 mn. Definitions differ; gaps shown, never adjusted. | analytics2.py reconciliation(); test_phase2.py | 2026-12-14 |
| Dec 2025 SIM-per-person limit tightening (15 → 10 per NID) is recorded in the collected sources as context for the Dec 2025 subscriber fall; no causal magnitude is claimed. 5G-launch and spectrum-auction rows in data/events.csv are flagged unverified_do_not_publish and are not claimed. | data/collected_data.md Dec 2025 note; data/events.csv verification_status | 2026-12-14 |

| Latest snapshot, Sep 2026: market total 191.39 mn (published total, tier T2); Grameenphone 87.16 mn, 45.5% share on the operator-sum base, still the leader; Robi Axiata added the most Jun → Sep 2026 (+0.66 mn). | brief.py market_brief() over data/observations.csv; test_phase3.py headline-number tests | 2026-12-14 |
| Independent SQL implementation agrees with pandas: share (32 operator-periods) and net additions (28 operator intervals, LAG) computed in SQLite from data/observations.csv match analytics2.py with max abs difference 2.8e-14, within the 1e-9 tolerance. | sql_crosscheck.py; test_phase4.py | 2026-12-14 |

| Test suite: 57 unit tests (test_phase1–4) pass; validate.py reports 0 errors, 13 documented warnings, 1 info. | python -m unittest test_phase1 test_phase2 test_phase3 test_phase4; python validate.py | 2026-12-14 |

Not claimed: real-time or automated pipeline (collection is manual),
forecasting, churn/MNP flows, whole-market revenue, cross-operator ARPU
ranking on mixed definitions, any Oct 2026 subscriber figure (unverified).

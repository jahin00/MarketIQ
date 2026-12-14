# MarketIQ case study

*Bangladesh mobile-market intelligence on published data, with the
provenance discipline treated as the product. All figures below are in
[../CLAIMS.md](../CLAIMS.md), verified 2026-12-14.*

## Problem

BTRC publishes subscriber counts irregularly; the three private
operators disclose revenue and ARPU on their own schedules and
definitions; Teletalk discloses no financials. Anyone assembling a
market view from public sources faces a comparability problem before
an analysis problem: rounded press figures, "more than" floors, a
missing market total, and ARPU numbers that look comparable but are
not. MarketIQ's job is to answer three questions — who is winning
subscribers, who earns more or less than their subscriber share, and
how concentrated the market is — without manufacturing precision the
sources do not contain.

## Data challenges found in the real data

- **Irregular periods.** 8 subscriber snapshots from Dec 2021 to
  Sep 2026 with gaps from 1 to 12 months. Raw net additions across
  unequal gaps mislead; a smooth monthly line would invent data.
- **Floors, rounding, derivation.** Grameenphone Dec 2022 was
  published as "more than 7.93 crore" (a floor, not 79.3 mn exact);
  Teletalk Dec 2022 exists only as a derived residual; the Dec 2022
  market total was never published as one figure.
- **A source-rounding discrepancy.** Dec 2024 operator values sum to
  187.86 mn against a reported total of 187.5 mn. Adjusting either
  side would falsify a published figure.
- **Mixed ARPU definitions.** Annual ARPU and quarterly Service ARPU
  sit in the same disclosures with operator-specific bases. Plotting
  them as one series invites a false ranking.
- **Two subscriber universes.** Company-reported bases differ from
  BTRC counts by definition: Banglalink Dec 2025 is 34.4 mn on VEON's
  definition against 37.52 mn from BTRC (−3.12 mn, −8.3%);
  Grameenphone 83.9 vs 84.16 mn; Robi matches at 57.4 mn. Neither is
  "wrong" — they measure different things.
- **Denominator traps.** Revenue covers 3 operators, subscribers 4.
  A revenue-share-minus-subscriber-share gap computed across
  mismatched bases would attribute Teletalk's absence to the other
  operators. (Checked: the gap uses the same 3-operator base on both
  sides, and the gaps sum to zero — an identity test now guards it.)

## Decisions

- **Long-format observations with bounds and tiers.** 85 observations
  (39 subscriber, 46 financial), each with value, `value_lo`/`value_hi`
  uncertainty bounds, value type, source, tier (T1 primary archived —
  none yet, stated plainly; T2 exact press/company; T3 rounded/floor;
  T4 derived), and retrieval date. Analytics consume the bounds:
  net-addition intervals that cover zero are labelled not
  distinguishable from zero instead of being reported as moves.
- **Append-only revisions.** Corrections supersede; nothing is
  overwritten. A validated append workflow and data changelog make
  the manual update procedure auditable.
- **No single weighted operator ranking.** A rank matrix shows raw
  values and per-metric ranks; invented weights across three
  operators would be false precision.
- **Two ARPU panels, never merged.** Reported ARPU split by
  definition, within-operator trend only; plus a labelled
  like-for-like proxy (total revenue ÷ average subscribers ÷ months),
  which sits 1.00–1.05× the published figure where both exist.
- **Residual honesty in the bridge.** Operator contributions first;
  midpoint price/volume only where definitions allow. For
  Grameenphone FY2024→FY2025 the residual (+1.84 bn) exceeds 25% of
  its reported change, so the split is marked not explanatory rather
  than presented as insight. Robi and Banglalink are stated as not
  decomposable on published ARPU.
- **Claim ledger.** Every number in the README, deck, demo, or CV
  must appear in CLAIMS.md with evidence and verification date.
  Commentary is template-generated with guardrails (no causal or
  forward-looking language; every number carries period and tier).
- **Independent SQL cross-check.** Share and net additions recomputed
  in SQLite (window SUM, LAG) agree with pandas to 2.8e-14 across
  32 operator-periods and 28 intervals.

## Three verified findings

1. **Concentration is broadly flat.** Subscriber HHI 3,440 in
   Dec 2021 and 3,440 in Sep 2026 (exact range 3,332–3,444 across
   the 8 periods), about 2.9 effective competitors throughout.
   Big-3 reported-revenue HHI is higher (FY2024 3,823 → FY2025
   3,866; two points, shown as bars, not a trend).
2. **The monetisation gap is a trend, not a snapshot.**
   Grameenphone +3.27 pp (FY2024) → +3.36 pp (FY2025);
   Banglalink −3.10 → −3.14 pp; Robi near zero. Big-3 reported
   revenue fell BDT 317.65 bn → 313.88 bn, and the bridge attributes
   −3.80 bn of the −3.77 bn to Banglalink, partly offset by Robi
   +0.42 bn, with Grameenphone −0.39 bn.
3. **Latest momentum favours Robi, leadership does not change.**
   Jun → Sep 2026 net additions: Robi +0.66 mn, Grameenphone
   +0.57 mn, Banglalink +0.21 mn, Teletalk +0.13 mn — all
   distinguishable from zero on the bounds — while Grameenphone
   still leads at 87.16 mn and 45.5% share of a 191.39 mn market.

## Limitations and next steps

Subscriber figures are mostly T2/T3 press reporting of BTRC, not
archived primary documents; subscriptions are not unique people;
periods remain irregular until a monthly backfill is verified row by
row against sources. Capex enters only if all three operators share
one basis. The Dec 2025 SIM-per-person limit tightening (15 → 10 per
NID) is recorded as context for that month's fall, with no causal
magnitude claimed. Next: archive primary sources to earn T1 rows,
add each new BTRC month through the validated append workflow, and
keep the claim ledger ahead of every public number.

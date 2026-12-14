# MarketIQ — Sources, Definitions & Methodology

Dataset window: Dec 2021 – Sep 2026 (subscriber snapshots); financials FY2024–FY2025 plus latest published quarters. Every figure traces to a named public source in `data/collected_data.md`; row-level sources ride in the CSV `source` columns.

## Sources
- **Subscribers:** BTRC monthly statistics as quoted by named secondary sources (The Daily Star, The Financial Express, DigiBangla Tech parliamentary briefing, MediaBangladesh compilation). BTRC's own site table was not opened during collection; re-verify against btrc.gov.bd for citation-grade use.
- **Grameenphone:** Annual Reports 2024/2025, Q3 2026 press release; FY2025 revenue/NPAT via StockAnalysis (DSE: GP) and EBL Securities note.
- **Robi Axiata:** Integrated Annual Report 2024, FY2025 press release, Q3 2026 press release and performance presentation (five-quarter series).
- **Banglalink:** VEON Integrated Annual Report 2025, Bangladesh section (BDT); Q4 2025 revenue ≈BDT 14.0 bn via Telecompaper (approximate). Banglalink publishes no standalone annual report or ARPU in the sources found.
- **Teletalk:** subscriber counts only; unlisted, no financials collected.

## Definitions & comparability caveats
- **BTRC subscriber** = biometrically verified connection active at least once in the preceding 90 days. Subscriptions, not unique people; multi-SIM inflates the base.
- **Company-reported base** uses each operator's own definition. Gaps vs BTRC: Robi end-2024 56.7 vs BTRC 57.1 mn; Banglalink VEON 'mobile customers' 34.4 vs BTRC 37.52 mn (Dec 2025) — VEON's measure is not comparable to BTRC and is never used as a share base.
- **ARPU vs Service ARPU** are different published measures (GP annual 'ARPU' 151 FY2025 vs EBL-reported 'Service ARPU' 152; Robi defines Service ARPU as service revenue over 90-day average active base). They are labelled and never mixed in one series.
- **Revenue** is total revenue, not service revenue. The computed 'revenue/subscriber/month proxy' therefore sits above published service ARPU and is labelled a proxy wherever shown.
- **Dec 2022 caveats:** GP published only as 'more than 79.3 mn' (floor); Teletalk 6.69 mn derived from its reported 2023 loss; market total never published as one figure, so Dec 2022 shares are not computed.
- **Dec 2024 rounding:** operator figures rounded to 0.1 crore in the source report; they sum to ≈187.9 mn vs the published 187.5 mn total.
- **Rounded financials:** Banglalink revenue/EBITDA published to BDT 0.1 bn; GP Q3 2026 NPAT to BDT 0.1 bn; Robi quarterly revenue to BDT 0.1 bn except Q4 2025/Q3 2026 exact. Margins from rounded inputs carry ±~0.1–0.3 pp tolerance.

## Period alignment
- Subscriber snapshots are month-end stocks; financials are flows over a year/quarter. Averages for the ARPU proxy use the two bracketing snapshots ((Dec prior + Dec current)/2 for a fiscal year; (Jun + Sep)/2 for Q3) — an approximation of the true daily average, stated wherever the proxy appears. Period-end bases are never divided into flow revenue.
- Revenue-share vs subscriber-share gap uses December subscribers of the fiscal year on the same 3-operator base as revenue, so both shares share a denominator population.
- Net additions and share change (bps) are snapshot-to-snapshot; intervals are labelled with their month counts because snapshots are not evenly spaced.

## Restatements
- Figures are as first published in the collected sources. Where a later report restates a comparative (e.g. VEON FY2024 revenue printed alongside FY2025), the comparative as printed in the later document is used and the source column says so. No silent revisions: to update, append/replace rows with their new source string and re-run; the Data Quality tab re-checks totals reconciliation and share integrity on the loaded file.

## Metrics the current data cannot support
- **Service revenue (and true service ARPU computed from it).** Only total revenue is in the dataset; operators publish ARPU/Service ARPU directly, so the published measure is used and the computed figure is labelled a total-revenue proxy.
- **EBITDA margin for Grameenphone (any period) and Robi (full years).** EBITDA is published in the collected sources only for Banglalink FY2024/FY2025 and Robi Q3 2026.
- **Data-subscriber penetration for Banglalink and Teletalk; market-wide data penetration.** Data/internet subscribers are published only for Grameenphone (Q3 2026) and Robi (FY2024, FY2025, Q3 2026) in the collected sources.
- **Whole-market revenue share including Teletalk.** Teletalk is unlisted and publishes no financials in the collected sources.
- **Quarter-on-quarter bridges for Grameenphone and Banglalink.** Only one quarter each is in the dataset (GP Q3 2026; Banglalink Q4 2025, approximate). Robi has a five-quarter series, so its QoQ bridge is shown.
- **Monthly ARPU / monthly revenue.** Financials are quarterly/annual; subscribers are snapshot months. No monthly financial series exists in the sources.
- **Churn, gross additions, porting (MNP) flows.** BTRC snapshots give net base only; net additions are computed, gross flows are not published in the collected sources.
- **Capex, capex/revenue, network coverage/quality KPIs.** Not collected; would need operator annual-report capex lines.
- **Unique subscribers / multi-SIM adjustment.** BTRC counts 90-day-active verified connections, not unique people; no unique-subscriber series is in the sources.

## Data dictionary

| File | Field | Definition | Source |
|---|---|---|---|
| subscribers_by_operator.csv | period | Snapshot month (e.g. Dec 2025) | BTRC via named press reports |
| subscribers_by_operator.csv | grameenphone_mn / robi_axiata_mn / banglalink_mn / teletalk_mn | 90-day-active verified connections, millions (subscriptions, not unique people) | BTRC |
| subscribers_by_operator.csv | total_mn | Published market total, millions; blank Dec 2022 (never published as one figure) | BTRC |
| subscribers_by_operator.csv | source | Publisher + report for that row; caveats (floor/derived/rounding) | — |
| operator_financials.csv | operator / period | Operator; FY = calendar year, Q = calendar quarter | Operator results |
| operator_financials.csv | total_revenue_bdt_mn | Total revenue, BDT million (not service revenue) | Annual reports / press releases / VEON |
| operator_financials.csv | arpu_bdt_per_month + arpu_measure | Published ARPU or Service ARPU, BDT/month; measure label must travel with the value; blank = not published | Operator |
| operator_financials.csv | subscribers_mn_company_reported | Operator's own base definition; differs from BTRC (largest gap: Banglalink VEON 34.4 vs BTRC 37.52, Dec 2025) | Operator / VEON |
| operator_financials.csv | ebitda_bdt_mn / npat_bdt_mn | EBITDA / net profit after tax, BDT million; blank = not in collected sources | Operator / VEON |
| operator_financials.csv | data_subscribers_mn | Data/internet subscribers, millions, company-reported; blank = not published | Operator |
| operator_financials.csv | source | Publisher + document for that row | — |
| computed | Share % | Operator subscribers / BTRC published total × 100 | MarketIQ |
| computed | Net additions / share change (bps) | Snapshot-to-snapshot change; bps = percentage points × 100 | MarketIQ |
| computed | Revenue share % (3-op) | Operator revenue / combined GP+Robi+Banglalink revenue × 100 (Teletalk excluded, no financials) | MarketIQ |
| computed | Rev−sub share gap (pp) | Revenue share (3-op) − subscriber share on same 3-op base, Dec of FY | MarketIQ |
| computed | Revenue/subscriber/month proxy (BDT) | Total revenue / average BTRC subscribers (two-snapshot mean) / months. NOT service ARPU | MarketIQ |
| computed | EBITDA / NPAT margin % | EBITDA or NPAT / total revenue × 100, only where published | MarketIQ |
| computed | Data penetration % | Data subscribers / company-reported base × 100, only where published | MarketIQ |

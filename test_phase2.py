#!/usr/bin/env python3
"""Phase 2 identity tests. Run: python3 -m unittest test_phase2 -v"""
import os
import re
import unittest

import numpy as np
import pandas as pd

import analytics2 as B

OBS = B.load_observations()


class TestHHI(unittest.TestCase):
    KNOWN = {"Dec 2021": 3440, "Dec 2022": 3350, "Dec 2023": 3332,
             "Dec 2024": 3406, "Nov 2025": 3432, "Dec 2025": 3424,
             "Jun 2026": 3444, "Sep 2026": 3440}

    def test_known_values(self):
        h = B.hhi_subscribers(OBS).set_index("Period")
        self.assertEqual(set(h.index), set(self.KNOWN))
        for period, expected in self.KNOWN.items():
            self.assertAlmostEqual(h.loc[period, "HHI"], expected, delta=1.0,
                                   msg=period)
            self.assertEqual(h.loc[period, "HHI (display, nearest 10)"] % 10, 0)

    def test_effective_and_hstar(self):
        h = B.hhi_subscribers(OBS)
        self.assertTrue(((h["Effective competitors"] > 2.8)
                         & (h["Effective competitors"] < 3.1)).all())
        self.assertTrue(((h["Normalised H*"] > 0)
                         & (h["Normalised H*"] < 1)).all())
        # N_eff identity
        self.assertTrue(np.allclose(h["Effective competitors"],
                                    10000 / h["HHI"]))

    def test_revenue_hhi_two_points(self):
        h = B.hhi_revenue(OBS).set_index("Period")
        self.assertAlmostEqual(h.loc["FY2024", "HHI"], 3823, delta=1.0)
        self.assertAlmostEqual(h.loc["FY2025", "HHI"], 3866, delta=1.0)

    def test_shares_sum_100(self):
        sh = B.shares(OBS)
        for _, g in sh.groupby("Period"):
            self.assertAlmostEqual(
                g["Share % (operator-sum base)"].sum(), 100.0, places=9)


class TestNetAdds(unittest.TestCase):
    def setUp(self):
        self.na = B.net_adds(OBS)

    def test_gaps_and_per_month(self):
        seg = self.na[(self.na.From == "Jun 2026") & (self.na.To == "Sep 2026")]
        self.assertTrue((seg["Gap (months)"] == 3).all())
        gp = seg[seg.Operator == "Grameenphone"].iloc[0]
        self.assertAlmostEqual(gp["Net additions (mn)"], 0.57, places=9)
        self.assertAlmostEqual(gp["Net adds per month (mn)"], 0.19, places=9)
        one = self.na[(self.na.From == "Nov 2025") & (self.na.To == "Dec 2025")]
        self.assertTrue((one["Gap (months)"] == 1).all())

    def test_interval_from_bounds(self):
        # Teletalk Dec 2025 -> Jun 2026: 6.80 -> 6.80, bounds +-0.005 each
        r = self.na[(self.na.From == "Dec 2025") & (self.na.To == "Jun 2026")
                    & (self.na.Operator == "Teletalk")].iloc[0]
        self.assertAlmostEqual(r["Interval lo (mn)"], -0.01, places=9)
        self.assertAlmostEqual(r["Interval hi (mn)"], 0.01, places=9)
        self.assertFalse(r["Distinguishable from zero"])

    def test_annualised_only_long_gaps(self):
        short = self.na[self.na["Gap (months)"] < 6]
        self.assertTrue(short["Annualised growth %"].isna().all())
        long = self.na[self.na["Gap (months)"] >= 6]
        self.assertTrue(long["Annualised growth %"].notna().all())

    def test_operator_net_adds_sum_to_market(self):
        for (a, b), g in self.na.groupby(["From", "To"]):
            ops = g[g.Operator.isin(B.OPERATORS)]["Net additions (mn)"].sum()
            mkt = g[g.Operator.str.startswith("Market")][
                "Net additions (mn)"].iloc[0]
            self.assertAlmostEqual(ops, mkt, places=9, msg=f"{a}->{b}")


class TestGap(unittest.TestCase):
    def test_gaps_sum_zero_both_years(self):
        for fy in ("FY2024", "FY2025"):
            g = B.revenue_subscriber_gap(OBS, fy)
            self.assertAlmostEqual(g["Gap (pp)"].sum(), 0.0, places=9, msg=fy)
            self.assertAlmostEqual(g["Revenue share % (3-op)"].sum(), 100.0,
                                   places=9)
            self.assertAlmostEqual(g["Subscriber share % (3-op)"].sum(), 100.0,
                                   places=9)

    def test_fy25_headline(self):
        g = B.revenue_subscriber_gap(OBS, "FY2025").set_index("Operator")
        self.assertAlmostEqual(g.loc["Grameenphone", "Gap (pp)"], 3.36, delta=0.01)
        self.assertAlmostEqual(g.loc["Banglalink", "Gap (pp)"], -3.14, delta=0.01)
        self.assertAlmostEqual(
            g.loc["Grameenphone", "Index (rev share / sub share)"], 1.072,
            delta=0.001)


class TestARPU(unittest.TestCase):
    def test_panel_a_separate_definitions_no_rank(self):
        a = B.arpu_panel_a(OBS)
        self.assertEqual(a["Definition"].nunique(), 2)
        self.assertFalse(any("rank" in c.lower() for c in a.columns))
        # Banglalink publishes no ARPU: absent, not zero
        self.assertNotIn("Banglalink", set(a.Operator))

    def test_panel_b_proxy_and_flags(self):
        b = B.arpu_panel_b(OBS)
        self.assertTrue(b["Basis"].str.contains("total revenue").all())
        known = b[b["Proxy / published"].notna()]
        self.assertTrue(((known["Proxy / published"] >= 0.8)
                         & (known["Proxy / published"] <= 1.2)).all())
        self.assertTrue((known["Flag"] == "").all())
        missing = b[b["Published definition"] == "not published"]
        self.assertTrue(missing["Proxy / published"].isna().all())


class TestBridge(unittest.TestCase):
    def test_level1_sums_exactly(self):
        df, t_from, t_to = B.revenue_bridge2(OBS)
        self.assertAlmostEqual(t_from, 317.649, places=9)
        self.assertAlmostEqual(t_to, 313.879, places=9)
        self.assertAlmostEqual(df["Change (BDT bn)"].sum(), t_to - t_from,
                               places=9)
        self.assertAlmostEqual(t_to - t_from, -3.77, delta=0.005)

    def test_level2_identity_and_residual_flag(self):
        df, _, _ = B.revenue_bridge2(OBS)
        gp = df[df.Operator == "Grameenphone"].iloc[0]
        self.assertAlmostEqual(
            gp["Volume effect (BDT bn)"] + gp["Price effect (BDT bn)"]
            + gp["Residual (BDT bn)"], gp["Change (BDT bn)"], places=9)
        self.assertIn("NOT explanatory", gp["Decomposition"])
        others = df[df.Operator != "Grameenphone"]
        self.assertTrue(others["Residual (BDT bn)"].isna().all())
        self.assertTrue(others["Decomposition"].str.startswith(
            "not decomposable").all())


class TestRankMatrix(unittest.TestCase):
    def test_no_blended_score_anywhere(self):
        df = B.rank_matrix(OBS)
        for c in df.columns:
            self.assertNotIn("composite", c.lower())
            self.assertNotIn("overall", c.lower())
        # grep-level: module + app carry no composite-score code
        for fname in ("analytics2.py", "app.py"):
            with open(os.path.join(B.BASE_DIR, fname)) as f:
                self.assertNotIn("composite", f.read().lower(), fname)

    def test_ranks_and_missing(self):
        df = B.rank_matrix(OBS).set_index("Operator")
        self.assertEqual(df.loc["Grameenphone",
                                "Share % (operator-sum base) — rank"], 1)
        self.assertTrue(pd.isna(df.loc["Teletalk", "FY2025 revenue (BDT bn)"]))
        self.assertTrue(pd.isna(df.loc["Teletalk",
                                       "FY2025 revenue (BDT bn) — rank"]))
        # EBITDA margin periods differ: no rank column for it
        self.assertFalse(any(c.startswith("Latest EBITDA")
                             and "rank" in c for c in df.columns))


class TestCommentary(unittest.TestCase):
    def test_no_banned_language(self):
        text = " ".join(B.commentary(OBS)).lower()
        for phrase in B.BANNED_COMMENTARY:
            self.assertIsNone(re.search(rf"\b{re.escape(phrase)}\b", text),
                              phrase)

    def test_every_number_sentence_has_period_and_tier(self):
        for s in B.commentary(OBS):
            if any(ch.isdigit() for ch in s):
                self.assertRegex(s, r"tier T\d", s)
                self.assertRegex(
                    s, r"(FY20\d\d|(Dec|Nov|Jun|Sep) 20\d\d)", s)


class TestReconciliationEvents(unittest.TestCase):
    def test_reconciliation_known_gaps(self):
        r = B.reconciliation(OBS)
        bl = r[(r.Operator == "Banglalink") & (r.Month == "Dec 2025")].iloc[0]
        self.assertAlmostEqual(bl["Difference company - BTRC (mn)"], -3.12,
                               places=9)
        # no duplicate month-end rows
        self.assertFalse(r.duplicated(
            subset=["Operator", "Month", "Company-reported (mn)"]).any())

    def test_events_verified_filter(self):
        ev = B.load_events()
        self.assertTrue((ev.verification_status
                         == "verified_in_local_evidence").all())
        all_ev = B.load_events(verified_only=False)
        self.assertTrue((all_ev[all_ev.verification_status
                                != "verified_in_local_evidence"]
                         .verification_status
                         == "unverified_do_not_publish").all())


if __name__ == "__main__":
    unittest.main()

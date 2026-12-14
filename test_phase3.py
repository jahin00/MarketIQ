#!/usr/bin/env python3
"""Phase 3 tests: brief numbers match analytics2, deck text carries
footers/caveats and no banned claims, uploads stay excluded."""
import unittest

import pandas as pd

import analytics2 as B
import brief as BR

BANNED = ["market revenue", "composite", "forecast", "real-time",
          "real time", "ai-powered", "automated pipeline", "churn rate"]


class TestBriefNumbers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.obs = B.load_observations()
        cls.brief = BR.market_brief(cls.obs)

    def test_kpi_headlines(self):
        values = [k["value"] for k in self.brief["kpis"]]
        self.assertEqual(values, ["191.39 mn", "87.16 mn", "3,440",
                                  "BDT 313.88 bn"])
        for kpi in self.brief["kpis"]:
            self.assertRegex(kpi["sub"], r"tier T[1-4]")

    def test_answers_match_analytics2(self):
        na = B.net_adds(self.obs)
        seg = na[(na.From == "Jun 2026") & (na.To == "Sep 2026")
                 & (na.Operator.isin(B.OPERATORS))]
        best = seg.loc[seg["Net additions (mn)"].idxmax()]
        self.assertIn(best["Operator"], self.brief["answers"][0]["headline"])
        self.assertIn(f"{best['Net additions (mn)']:+.2f} mn",
                      self.brief["answers"][0]["headline"])
        gap = B.revenue_subscriber_gap(self.obs, "FY2025").set_index("Operator")
        self.assertIn(f"{gap.loc['Grameenphone', 'Gap (pp)']:+.2f} pp",
                      self.brief["answers"][1]["headline"])
        self.assertIn(f"{gap.loc['Banglalink', 'Gap (pp)']:+.2f} pp",
                      self.brief["answers"][1]["headline"])
        hhi = B.hhi_subscribers(self.obs)
        self.assertIn(f"{hhi.iloc[-1]['HHI (display, nearest 10)']:,}",
                      self.brief["answers"][2]["headline"])

    def test_what_changed_latest_interval(self):
        text = "\n".join(self.brief["what_changed"])
        self.assertIn("Jun 2026", text)
        self.assertIn("Sep 2026", text)
        self.assertIn("+1.57 mn", text)  # market operator-sum change
        self.assertIn("Robi Axiata: +0.66 mn", text)

    def test_coverage_matrix(self):
        cov = BR.coverage_matrix(self.obs)
        self.assertEqual(cov.loc["Market total", "Dec 2022"], "missing")
        self.assertEqual(cov.loc["Teletalk", "Dec 2022"], "T4")
        self.assertEqual(cov.loc["Grameenphone", "Dec 2024"], "T3")
        self.assertNotIn("T1", set(cov.values.ravel()))


class TestDeckContent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slides = BR.deck_slides(B.load_observations())
        parts = []
        for s in cls.slides:
            parts += [s["title"]] + ([s["subtitle"]] if s.get("subtitle")
                                     else []) + s["bullets"] + [s["footer"]]
        cls.text = "\n".join(parts).lower()

    def test_slide_count_and_footers(self):
        self.assertEqual(len(self.slides), 10)
        for slide in self.slides:
            self.assertIn("Source:", slide["footer"])
            self.assertIn("worst input tier T", slide["footer"])
            self.assertIn("data as of:", slide["footer"])

    def test_caveats_present(self):
        for phrase in ["limitations", "definitions", "big-3 reported revenue",
                       "teletalk publishes none", "never adjusted",
                       "not explanatory", "unverified"]:
            self.assertIn(phrase, self.text)

    def test_no_banned_claims(self):
        for phrase in BANNED:
            self.assertNotIn(phrase, self.text)

    def test_verified_headline_numbers(self):
        for phrase in ["3,440", "+3.36 pp", "-3.14 pp", "313.88",
                       "317.65", "+0.66 mn"]:
            self.assertIn(phrase, self.text)

    def test_unverified_events_absent(self):
        self.assertNotIn("5g", self.text)
        self.assertNotIn("auction", self.text)


class TestUploadExclusion(unittest.TestCase):
    def test_partition_flags(self):
        part = BR.partition_upload(pd.DataFrame({"period": ["Oct 2026"]}))
        self.assertEqual(part["upload_status"], "UNVERIFIED")
        self.assertFalse(part["upload_included_in_bundled_charts"])
        self.assertFalse(part["upload_included_in_deck"])
        self.assertEqual(part["bundled_source"], "data/observations.csv")

    def test_brief_and_deck_unchanged_by_upload(self):
        obs = B.load_observations()
        before_brief = BR.market_brief(obs)
        before_deck = BR.deck_slides(obs)
        fake_upload = pd.DataFrame(
            {"period": ["Oct 2026"], "grameenphone_mn": [999.0]})
        BR.partition_upload(fake_upload)  # upload path touches nothing else
        self.assertEqual(before_brief, BR.market_brief(obs))
        self.assertEqual(before_deck, BR.deck_slides(obs))


if __name__ == "__main__":
    unittest.main()

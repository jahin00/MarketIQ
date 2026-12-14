#!/usr/bin/env python3
"""Phase 4 packaging tests: SQL cross-check + documentation honesty."""
import os
import unittest

BASE = os.path.dirname(os.path.abspath(__file__))


def read(rel):
    with open(os.path.join(BASE, rel), encoding="utf-8") as fh:
        return fh.read()


class TestSqlCrosscheck(unittest.TestCase):
    def test_share_and_net_adds_match_pandas(self):
        import sql_crosscheck
        ok, lines, max_diff = sql_crosscheck.crosscheck(tolerance=1e-9)
        self.assertTrue(ok, "\n".join(lines))
        self.assertLess(max_diff, 1e-9)

    def test_sql_views_cover_all_periods(self):
        import sql_crosscheck
        con = sql_crosscheck.build_db()
        # 8 periods x 4 operators; 7 adjacent intervals x 4 operators.
        self.assertEqual(len(sql_crosscheck.sql_share(con)), 32)
        self.assertEqual(len(sql_crosscheck.sql_net_adds(con)), 28)
        # Shares sum to 100 on the operator-sum base, in SQL alone.
        for period, total in con.execute(
                "SELECT period_label, SUM(share_pct) FROM share"
                " GROUP BY period_label"):
            self.assertAlmostEqual(total, 100.0, places=9, msg=period)


class TestPackagingDocs(unittest.TestCase):
    DOCS = ["README.md", "docs/CASE_STUDY.md", "docs/DEMO_SCRIPT.md",
            "docs/SCREENSHOTS.md", "docs/CV_BULLETS.md", "CHANGELOG.md",
            "LICENSE", ".gitignore", ".github/workflows/tests.yml"]

    def test_docs_exist(self):
        for rel in self.DOCS:
            self.assertTrue(os.path.exists(os.path.join(BASE, rel)), rel)

    def test_no_banned_claims_in_readme_or_cv(self):
        # Phrases may appear only inside explicit "not claimed" context;
        # keep the check simple: banned marketing claims absent outright.
        for rel in ("README.md", "docs/CV_BULLETS.md"):
            text = read(rel).lower()
            for banned in ("ai-powered", "real-time", "real time",
                           "automated pipeline", "market revenue",
                           "composite score"):
                self.assertNotIn(banned, text, f"{banned} in {rel}")

    def test_headline_numbers_trace_to_claims(self):
        claims = read("CLAIMS.md")
        readme = read("README.md")
        for number in ("3,440", "+3.36", "−3.14", "317.65", "313.88",
                       "191.39", "87.16", "45.5"):
            self.assertIn(number, readme, number)
            self.assertIn(number, claims, f"{number} missing from CLAIMS.md")

    def test_no_invented_repo_url(self):
        readme = read("README.md")
        self.assertNotIn("github.com/jahin", readme)
        self.assertIn("replace", readme.lower())

    def test_deck_charts_labelled_not_screenshots(self):
        shots = read("docs/SCREENSHOTS.md").lower()
        self.assertIn("not app screenshots", shots)
        # Exported PNGs are binary artefacts and may be absent from a
        # text-only snapshot (e.g. the GitHub repo); when the charts
        # directory is present, every exported chart must be there.
        charts_dir = os.path.join(BASE, "docs", "charts")
        if os.path.isdir(charts_dir):
            for name in ("share_hhi", "net_adds", "gap", "bridge", "arpu",
                         "reconciliation"):
                self.assertTrue(os.path.exists(
                    os.path.join(charts_dir, name + ".png")), name)
        # Either way, all six deck charts must actually render headless
        # from the bundled observations to non-trivial PNGs.
        import analytics2 as B
        import deck
        obs = B.load_observations()
        self.assertEqual(len(deck.CHARTS), 6)
        for name, fn in deck.CHARTS.items():
            buf = fn(obs)
            data = buf.getvalue()
            self.assertTrue(data.startswith(b"\x89PNG"), name)
            self.assertGreater(len(data), 5000, name)


if __name__ == "__main__":
    unittest.main()

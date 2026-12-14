#!/usr/bin/env python3
"""Phase 1 tests (stdlib unittest): migration reconciliation, bounds,
validation catching corruption, crore/lakh parsing, supersede chains,
assisted append. Run: python3 -m unittest test_phase1 -v"""
import copy
import csv
import os
import shutil
import tempfile
import unittest
from datetime import date

import add_observation
import migrate
import units
import validate as V

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
TODAY = date(2026, 12, 14)


class MigrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.obs, cls.metrics, cls.sources = migrate.migrate(DATA)
        cls.heads = V.head_observations(cls.obs)

    def get(self, entity, metric, period):
        rows = [o for o in self.heads if o["entity"] == entity
                and o["metric_id"] == metric
                and o["period_label"] == period]
        self.assertEqual(len(rows), 1, (entity, metric, period))
        return rows[0]

    def test_counts_reconcile_to_legacy(self):
        with open(os.path.join(DATA, "subscribers_by_operator.csv")) as f:
            legacy_subs = list(csv.DictReader(f))
        legacy_sub_values = sum(
            1 for r in legacy_subs for c in
            ["grameenphone_mn", "robi_axiata_mn", "banglalink_mn",
             "teletalk_mn", "total_mn"] if r[c].strip())
        with open(os.path.join(DATA, "operator_financials.csv")) as f:
            legacy_fin = list(csv.DictReader(f))
        fin_cols = ["total_revenue_bdt_mn", "arpu_bdt_per_month",
                    "subscribers_mn_company_reported", "ebitda_bdt_mn",
                    "npat_bdt_mn", "data_subscribers_mn"]
        legacy_fin_values = sum(1 for r in legacy_fin for c in fin_cols
                                if r[c].strip())
        subs = [o for o in self.obs if o["metric_id"] == "subscribers_btrc"]
        self.assertEqual(len(subs), legacy_sub_values)       # 39
        self.assertEqual(len(self.obs) - len(subs), legacy_fin_values)  # 46
        self.assertEqual(len(self.obs), 85)

    def test_every_legacy_value_present_unchanged(self):
        with open(os.path.join(DATA, "subscribers_by_operator.csv")) as f:
            for r in csv.DictReader(f):
                for col, entity in migrate.SUB_ENTITIES:
                    if r[col].strip():
                        o = self.get(entity, "subscribers_btrc", r["period"])
                        self.assertEqual(float(o["value"]), float(r[col]))
        with open(os.path.join(DATA, "operator_financials.csv")) as f:
            for r in csv.DictReader(f):
                entity = migrate.FIN_ENTITY[r["operator"]]
                o = self.get(entity, "total_revenue", r["period"])
                self.assertEqual(float(o["value"]),
                                 float(r["total_revenue_bdt_mn"]))

    def test_dec2022_total_missing_not_invented(self):
        rows = [o for o in self.obs if o["entity"] == "Market total"
                and o["period_label"] == "Dec 2022"]
        self.assertEqual(rows, [])

    def test_bounds_logic(self):
        exact = self.get("Grameenphone", "subscribers_btrc", "Dec 2023")
        self.assertAlmostEqual(float(exact["value_hi"])
                               - float(exact["value"]), 0.005)
        floor = self.get("Grameenphone", "subscribers_btrc", "Dec 2022")
        self.assertEqual(floor["value_type"], "floor")
        self.assertEqual(float(floor["value_lo"]), float(floor["value"]))
        self.assertAlmostEqual(float(floor["value_hi"])
                               - float(floor["value"]), 0.1)
        rounded = self.get("Grameenphone", "subscribers_btrc", "Dec 2024")
        self.assertEqual(rounded["value_type"], "rounded")
        self.assertAlmostEqual(float(rounded["value_hi"])
                               - float(rounded["value"]), 0.5)
        derived = self.get("Teletalk", "subscribers_btrc", "Dec 2022")
        self.assertEqual((derived["value_type"], derived["tier"]),
                         ("derived", "T4"))
        self.assertTrue(derived["derivation"])
        # summed input bounds: 0.005 (6.46) + 0.05 (2.3 lakh)
        self.assertAlmostEqual(float(derived["value_hi"])
                               - float(derived["value"]), 0.055)

    def test_tiers_honest_no_t1(self):
        self.assertNotIn("T1", {o["tier"] for o in self.obs})
        self.assertTrue(all(o["source_id"] for o in self.obs))

    def test_arpu_split_by_definition(self):
        metrics = {o["metric_id"] for o in self.obs if "arpu" in o["metric_id"]}
        self.assertEqual(metrics, {"arpu_annual", "service_arpu"})
        self.assertEqual(self.get("Grameenphone", "arpu_annual", "FY2025")
                         ["value"], "151")
        self.assertEqual(self.get("Robi Axiata", "service_arpu", "Q3 2026")
                         ["value"], "152")
        # Robi FY2025 / Banglalink ARPU not published -> no observation
        self.assertFalse([o for o in self.obs if o["entity"] == "Banglalink"
                          and "arpu" in o["metric_id"]])

    def test_migration_deterministic(self):
        obs2, _, sources2 = migrate.migrate(DATA)
        self.assertEqual(self.obs, obs2)
        self.assertEqual(self.sources, sources2)

    def test_validation_passes_with_known_warnings(self):
        rep = V.validate(self.obs, self.sources, self.metrics, today=TODAY)
        self.assertEqual(rep.errors, [])
        joined = "\n".join(rep.warnings)
        self.assertIn("Dec 2024: operator sum 187.86", joined)
        self.assertIn("known source rounding discrepancy", joined)
        self.assertIn("freshness", joined)
        self.assertTrue(any("Dec 2022: no reported Market total" in i
                            for i in rep.infos))


class ValidationCorruptionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.obs, cls.metrics, cls.sources = migrate.migrate(DATA)

    def corrupted(self, mutate):
        obs = copy.deepcopy(self.obs)
        mutate(obs)
        return V.validate(obs, self.sources, self.metrics, today=TODAY)

    def test_value_outside_bounds_caught(self):
        def m(obs):
            obs[0]["value"] = "999"
        self.assertTrue(self.corrupted(m).errors)

    def test_missing_source_caught(self):
        def m(obs):
            obs[0]["source_id"] = ""
        self.assertTrue(self.corrupted(m).errors)

    def test_derived_claimed_t1_caught(self):
        def m(obs):
            for o in obs:
                if o["value_type"] == "derived":
                    o["tier"] = "T1"
        self.assertTrue(any("derived" in e
                            for e in self.corrupted(m).errors))

    def test_duplicate_head_caught(self):
        def m(obs):
            dup = copy.deepcopy(obs[0])
            dup["obs_id"] = "OBS-9999"
            obs.append(dup)
        self.assertTrue(any("duplicate head" in e
                            for e in self.corrupted(m).errors))

    def test_irreconcilable_total_caught(self):
        def m(obs):
            for o in obs:
                if o["entity"] == "Market total" \
                        and o["period_label"] == "Sep 2026":
                    o["value"] = o["value_lo"] = o["value_hi"] = "150"
        self.assertTrue(any("cannot reconcile" in e
                            for e in self.corrupted(m).errors))


class UnitsTest(unittest.TestCase):
    def test_crore_lakh(self):
        self.assertAlmostEqual(units.parse_to_mn("8.39 crore"), 83.9)
        self.assertAlmostEqual(units.parse_to_mn("67 lakh"), 6.7)
        self.assertAlmostEqual(units.parse_to_mn("65.6 lakh"), 6.56)
        self.assertAlmostEqual(units.parse_to_mn("1 crore"), 10.0)
        self.assertAlmostEqual(units.parse_to_mn("1 lakh"), 0.1)
        self.assertAlmostEqual(units.parse_to_mn("191.39 mn"), 191.39)
        self.assertAlmostEqual(units.parse_to_mn("18.10 crore"), 181.0)

    def test_qualifiers(self):
        self.assertEqual(units.parse_with_qualifier("more than 7.93 crore"),
                         (79.3, "floor"))
        self.assertEqual(units.parse_with_qualifier("about 67 lakh")[1],
                         "approximate")
        self.assertEqual(units.parse_with_qualifier("8.34 crore")[1], "exact")

    def test_garbage_rejected(self):
        for bad in ["", "many crore", "8.3.4 crore", None, "crore 8"]:
            with self.assertRaises(ValueError):
                units.parse_to_mn(bad)


class SupersedeAndAppendTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="marketiq-test-",
                                    dir=os.path.join(BASE))
        for name in ["observations.csv", "metrics.csv", "sources.csv",
                     "CHANGELOG_DATA.md"]:
            shutil.copy(os.path.join(DATA, name), self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def write_candidate(self, rows):
        path = os.path.join(self.tmp, "candidate.csv")
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=migrate.OBS_FIELDS)
            w.writeheader()
            for r in rows:
                w.writerow({k: r.get(k, "") for k in migrate.OBS_FIELDS})
        return path

    def test_supersede_chain_head(self):
        obs, metrics, sources = migrate.migrate(DATA)
        target = [o for o in obs if o["entity"] == "Teletalk"
                  and o["period_label"] == "Dec 2022"][0]
        revision = dict(target, obs_id="OBS-9000", value="6.7",
                        value_lo="6.695", value_hi="6.705",
                        value_type="published", tier="T2",
                        derivation="", supersedes_obs_id=target["obs_id"],
                        note="hypothetical published figure (test only)")
        heads = V.head_observations(obs + [revision])
        current = [o for o in heads if o["entity"] == "Teletalk"
                   and o["period_label"] == "Dec 2022"]
        self.assertEqual([o["obs_id"] for o in current], ["OBS-9000"])
        rep = V.validate(obs + [revision], sources, metrics, today=TODAY)
        self.assertEqual(rep.errors, [])

    def test_append_and_changelog(self):
        obs = V.load_csv(os.path.join(self.tmp, "observations.csv"))
        src = obs[0]["source_id"]
        cand = self.write_candidate([dict(
            entity="Grameenphone", metric_id="subscribers_btrc",
            period_label="Oct 2026", as_of="2026-10-31", value="87.5",
            value_lo="87.495", value_hi="87.505", unit="mn subscribers",
            value_type="published", raw_text="87.5 mn (TEST ONLY)",
            source_id=src, tier="T2", note="test fixture, not real data")])
        code, msg = add_observation.append_rows(cand, self.tmp, today=TODAY)
        self.assertEqual(code, 0, msg)
        after = V.load_csv(os.path.join(self.tmp, "observations.csv"))
        self.assertEqual(len(after), len(obs) + 1)
        self.assertEqual(after[-1]["obs_id"], "OBS-0086")
        with open(os.path.join(self.tmp, "CHANGELOG_DATA.md")) as f:
            self.assertIn("OBS-0086", f.read())

    def test_append_refuses_duplicate_and_corrupt(self):
        obs = V.load_csv(os.path.join(self.tmp, "observations.csv"))
        dup = dict(obs[0], obs_id="")
        code, _ = add_observation.append_rows(
            self.write_candidate([dup]), self.tmp, today=TODAY)
        self.assertEqual(code, 1)
        bad = dict(obs[0], obs_id="", period_label="Oct 2026",
                   as_of="2026-10-31", value="999")
        code, _ = add_observation.append_rows(
            self.write_candidate([bad]), self.tmp, today=TODAY)
        self.assertEqual(code, 1)
        after = V.load_csv(os.path.join(self.tmp, "observations.csv"))
        self.assertEqual(len(after), len(obs))  # nothing appended


if __name__ == "__main__":
    unittest.main()

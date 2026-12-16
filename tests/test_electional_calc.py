import re
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engine.kerykeion_engine import KerykeionEngine
from app.engine.calculators.electional_calc import VALID_CATEGORIES


class TestElectionalCalc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = KerykeionEngine()
        # Warm up ephemeris handles once
        cls.engine.electional_search("2026-10-15", "2026-10-16", 55.7558, 37.6173, "Europe/Moscow", "business")

    def test_30_days_speed_voc_and_windows(self):
        t0 = time.perf_counter()
        res = self.engine.electional_search(
            "2026-10-15",
            "2026-11-13",
            55.7558,
            37.6173,
            "Europe/Moscow",
            "business",
        )
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(elapsed_ms, 350.0, f"Expected fast run, took {elapsed_ms:.1f}ms")

        days = res["days"]
        self.assertEqual(len(days), 30)
        self.assertEqual(res["meta"]["algo_version"], "electional_v2_swisseph")
        self.assertFalse(res["meta"]["has_natal_overlay"])

        hhmm_re = re.compile(r"^\d{2}:\d{2}$")
        voc_total = 0
        top5_windows = 0
        for d in days:
            self.assertGreaterEqual(d["score"], 15)
            self.assertLessEqual(d["score"], 99)
            self.assertIsInstance(d["voc_intervals"], list)
            for iv in d["voc_intervals"]:
                voc_total += 1
                self.assertRegex(iv["start"], hhmm_re)
                self.assertRegex(iv["end"], hhmm_re)
                self.assertLess(iv["start"], iv["end"])
            if d.get("best_window"):
                top5_windows += 1
                self.assertRegex(d["best_window"]["start"], hhmm_re)
                self.assertRegex(d["best_window"]["end"], hhmm_re)
                self.assertTrue(d["best_window"]["asc_sign"])
                self.assertIsInstance(d["best_window"]["reason_codes"], list)

        self.assertGreater(voc_total, 5)
        self.assertEqual(top5_windows, 5)

    def test_natal_overlay_and_categories(self):
        natal = {
            "date": "1990-05-03",
            "time": "14:30",
            "lat": 55.7558,
            "lon": 37.6173,
            "tz": "Europe/Moscow",
        }
        res_natal = self.engine.electional_search(
            "2026-10-15",
            "2026-10-28",
            55.7558,
            37.6173,
            "Europe/Moscow",
            "wedding",
            natal_data=natal,
        )
        self.assertTrue(res_natal["meta"]["has_natal_overlay"])
        for d in res_natal["days"]:
            self.assertGreaterEqual(d["personal_score"], -25)
            self.assertLessEqual(d["personal_score"], 25)

        scores_by_cat = {}
        for cat in VALID_CATEGORIES:
            r = self.engine.electional_search(
                "2026-10-15",
                "2026-10-20",
                55.7558,
                37.6173,
                "Europe/Moscow",
                cat,
            )
            scores_by_cat[cat] = [d["score"] for d in r["days"]]
        # Different categories must produce differentiated scoring vectors
        self.assertNotEqual(scores_by_cat["business"], scores_by_cat["wedding"])
        self.assertNotEqual(scores_by_cat["health"], scores_by_cat["purchase"])


if __name__ == "__main__":
    unittest.main()

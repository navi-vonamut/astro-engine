import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engine.calculators.directions_calc import (
    KEY_POINTS,
    MAJOR_ASPECTS,
    compute_sign_ingresses,
    get_natal_jd_utc,
    scan_five_year_timeline,
)
from app.engine.core.models import BirthInput
from app.engine.kerykeion_engine import KerykeionEngine


class TestDirectionsCalc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = KerykeionEngine()
        cls.inp = BirthInput(
            name="Test",
            date="1995-05-15",
            time="12:00",
            tz="Europe/Moscow",
            lat=55.7558,
            lon=37.6173,
        )
        cls.res = cls.engine.directions(cls.inp, "2026-10-14", mode="symbolic", orb=1.0)

    def test_major_aspects_ranked_before_minor(self):
        aspects = self.res["aspects"]
        self.assertGreater(len(aspects), 10)
        majors = [a for a in aspects if a["tier"] == "major"]
        minors = [a for a in aspects if a["tier"] == "minor"]
        self.assertGreater(len(majors), 0)
        self.assertGreater(len(minors), 0)

        # No minor aspect should appear before any major aspect
        seen_minor = False
        for a in aspects:
            if a["tier"] == "major":
                self.assertFalse(seen_minor, f"Major aspect {a} appeared after a minor aspect")
                self.assertIn(a["directed_point"], KEY_POINTS)
                self.assertIn(a["natal_point"], KEY_POINTS)
                self.assertIn(a["aspect"], MAJOR_ASPECTS)
                self.assertLessEqual(a["orb"], 1.0)
                self.assertGreater(len(a["sphere_codes"]), 0)
            else:
                seen_minor = True

    def test_five_year_scan_speed_and_ingresses(self):
        natal_planets = self.res["natal_chart"]["planets"]
        natal_jd = get_natal_jd_utc(self.inp)

        t0 = time.perf_counter()
        yearly_peaks, conv = scan_five_year_timeline(natal_planets, natal_jd, "2026-10-14", mode="symbolic")
        ingresses = compute_sign_ingresses(natal_planets, natal_jd, "2026-10-14", mode="symbolic", converter=conv)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        self.assertLess(elapsed_ms, 25.0, f"5-year timeline + ingresses took {elapsed_ms:.2f}ms")
        self.assertEqual([y["year"] for y in yearly_peaks], [2025, 2026, 2027, 2028, 2029])
        for yp in yearly_peaks:
            self.assertGreaterEqual(yp["intensity"], 15)
            self.assertLessEqual(yp["intensity"], 98)
            self.assertIsInstance(yp["exacts"], list)
        self.assertIsInstance(ingresses, list)
        self.assertGreaterEqual(len(ingresses), 1)
        for ing in ingresses:
            self.assertNotEqual(ing["from_sign"], ing["to_sign"])

    def test_solar_arc_and_year_intensity(self):
        sa = self.engine.directions(self.inp, "2026-10-14", mode="solar_arc", orb=1.0)
        self.assertEqual(sa["meta"]["mode"], "solar_arc")
        self.assertAlmostEqual(sa["meta"]["arc_degrees"], 30.29, delta=1.5)
        self.assertGreaterEqual(sa["meta"]["year_intensity_score"], 18)
        self.assertLessEqual(sa["meta"]["year_intensity_score"], 99)
        self.assertEqual(len(sa["yearly_peaks"]), 5)


if __name__ == "__main__":
    unittest.main()

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.engine.core.models import BirthInput
from app.engine.core.utils import get_utc_jd_from_input, parse_fixed_tz_offset_hours
from app.engine.kerykeion_engine import KerykeionEngine
from app.engine.calculators.solar_calc import calculate_solar_return_input, get_utc_jd
from app.engine.calculators.lunar_calc import calculate_lunar_return_input
from app.engine.calculators.progression_calc import calculate_progressed_input
from app.engine.calculators.directions_calc import calculate_direction_arc


class TestCombustAndTzOffset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = KerykeionEngine()

    def test_combust_1991_11_27_no_false_positives(self):
        inp = BirthInput(
            name="Test 1991",
            date="1991-11-27",
            time="14:36",
            tz="+03:00",
            lat=65.9938,
            lon=57.5515,
        )
        chart = self.engine.natal(inp)
        by_name = {p["name"]: p for p in chart["planets"]}

        # Mars ~238.8° is ~6.0° from Sun ~244.8° -> combust
        self.assertIn("Mars", by_name)
        self.assertTrue(by_name["Mars"]["is_combust"], f"Expected Mars combust, got {by_name['Mars']}")
        self.assertEqual(by_name["Mars"]["solar_status"], "combust")
        self.assertFalse(by_name["Mars"]["is_cazimi"])

        # Sun itself and parallel/distant planets & fictitious points must NOT be combust
        self.assertFalse(by_name["Sun"]["is_combust"])
        self.assertIsNone(by_name["Sun"]["solar_status"])
        for pt in ("Saturn", "Neptune", "Mean_Lilith", "True_North_Lunar_Node", "Chiron"):
            if pt in by_name:
                self.assertFalse(
                    by_name[pt]["is_combust"],
                    f"Unexpected false combust on {pt}: {by_name[pt]}",
                )
                self.assertFalse(by_name[pt]["is_cazimi"])

    def test_parse_fixed_tz_offset_hours(self):
        self.assertAlmostEqual(parse_fixed_tz_offset_hours("+03:00"), 3.0)
        self.assertAlmostEqual(parse_fixed_tz_offset_hours("+05:30"), 5.5)
        self.assertAlmostEqual(parse_fixed_tz_offset_hours("-04:30"), -4.5)
        self.assertIsNone(parse_fixed_tz_offset_hours("Europe/Moscow"))

    def test_fixed_tz_offset_natal_equivalence(self):
        # 14:36 at +03:00 == 11:36 UTC
        inp_offset = BirthInput(name="Off3", date="1991-11-27", time="14:36", tz="+03:00", lat=65.9938, lon=57.5515)
        inp_utc = BirthInput(name="UTC3", date="1991-11-27", time="11:36", tz="UTC", lat=65.9938, lon=57.5515)
        c_off = self.engine.natal(inp_offset)
        c_utc = self.engine.natal(inp_utc)
        sun_off = next(p["abs_pos"] for p in c_off["planets"] if p["name"] == "Sun")
        sun_utc = next(p["abs_pos"] for p in c_utc["planets"] if p["name"] == "Sun")
        asc_off = c_off["houses"][0]["abs_pos"]
        asc_utc = c_utc["houses"][0]["abs_pos"]
        self.assertAlmostEqual(sun_off, sun_utc, places=4)
        self.assertAlmostEqual(asc_off, asc_utc, places=4)

        # Fractional offset: 14:36 at +05:30 == 09:06 UTC
        inp_530 = BirthInput(name="Off530", date="1991-11-27", time="14:36", tz="+05:30", lat=28.6139, lon=77.2090)
        inp_530_utc = BirthInput(name="UTC530", date="1991-11-27", time="09:06", tz="UTC", lat=28.6139, lon=77.2090)
        c_530 = self.engine.natal(inp_530)
        c_530_utc = self.engine.natal(inp_530_utc)
        asc_530 = c_530["houses"][0]["abs_pos"]
        asc_530_utc = c_530_utc["houses"][0]["abs_pos"]
        self.assertAlmostEqual(asc_530, asc_530_utc, places=4)

    def test_fixed_tz_offset_calculators(self):
        for offset_tz, eq_utc_time in [("+03:00", "11:36"), ("+05:30", "09:06")]:
            inp_off = BirthInput(name="Calc", date="1991-11-27", time="14:36", tz=offset_tz, lat=55.75, lon=37.61)
            inp_utc = BirthInput(name="Calc", date="1991-11-27", time=eq_utc_time, tz="UTC", lat=55.75, lon=37.61)

            self.assertAlmostEqual(get_utc_jd_from_input(inp_off), get_utc_jd_from_input(inp_utc), places=6)
            self.assertAlmostEqual(get_utc_jd(inp_off), get_utc_jd(inp_utc), places=6)

            sol_off = calculate_solar_return_input(inp_off, 2026, 55.75, 37.61, offset_tz)
            sol_utc = calculate_solar_return_input(inp_utc, 2026, 55.75, 37.61, offset_tz)
            self.assertEqual(sol_off.date, sol_utc.date)
            self.assertEqual(sol_off.time, sol_utc.time)

            lun_off = calculate_lunar_return_input(inp_off, "2026-12-01", 55.75, 37.61, offset_tz)
            lun_utc = calculate_lunar_return_input(inp_utc, "2026-12-01", 55.75, 37.61, offset_tz)
            self.assertEqual(lun_off.date, lun_utc.date)
            self.assertEqual(lun_off.time, lun_utc.time)

            prog_off = calculate_progressed_input(inp_off, "2026-12-01")
            prog_utc = calculate_progressed_input(inp_utc, "2026-12-01")
            self.assertEqual(prog_off.date, prog_utc.date)
            self.assertEqual(prog_off.time, prog_utc.time)

            arc_off, _ = calculate_direction_arc(inp_off, "2026-12-01", mode="solar_arc")
            arc_utc, _ = calculate_direction_arc(inp_utc, "2026-12-01", mode="solar_arc")
            self.assertAlmostEqual(arc_off, arc_utc, places=5)


if __name__ == "__main__":
    unittest.main()

import math
import unittest
from datetime import datetime

from starcart import catalog, coords, riseset, sky

CHARLOTTE = (35.2, -80.8)
START = datetime(2026, 12, 18, 5, 0)  # local midnight EST


def by_event(evs):
    return {e["event"]: e for e in evs}


class TestRiseSet(unittest.TestCase):
    def test_sun_day_length_matches_hour_angle_formula(self):
        _, evs = riseset.events("Sun", CHARLOTTE[0], CHARLOTTE[1], START)
        e = by_event(evs)
        self.assertEqual([x["event"] for x in evs], ["rise", "transit", "set"])
        noon_jd = coords.julian_date(e["transit"]["utc"])
        dec = sky.locate("Sun", *CHARLOTTE, noon_jd)["dec"]
        lat, d, h0 = map(math.radians, (CHARLOTTE[0], dec, -0.8333))
        cos_h = (math.sin(h0) - math.sin(lat) * math.sin(d)) / (
            math.cos(lat) * math.cos(d))
        expected_hours = 2 * math.degrees(math.acos(cos_h)) / 15.0 * 0.99727
        length = (e["set"]["utc"] - e["rise"]["utc"]).total_seconds() / 3600.0
        self.assertAlmostEqual(length, expected_hours, delta=2 / 60.0)
        # Solar noon near 12:20 EST at 80.8 W in mid-December.
        self.assertEqual(e["transit"]["utc"].strftime("%H"), "17")
        self.assertAlmostEqual(e["rise"]["alt"], -0.8333, delta=0.01)

    def test_star_transit_altitude_and_symmetry(self):
        _, evs = riseset.events("Sirius", CHARLOTTE[0], CHARLOTTE[1], START)
        e = by_event(evs)
        dec = sky.locate("Sirius", *CHARLOTTE, coords.julian_date(
            e["transit"]["utc"]))["dec"]
        self.assertAlmostEqual(e["transit"]["alt"], 90.0 - 35.2 + dec, delta=0.01)
        self.assertAlmostEqual(e["transit"]["az"], 180.0, delta=0.05)
        # Rise azimuth east of north by as much as set is west.
        self.assertAlmostEqual(e["rise"]["az"], 360.0 - e["set"]["az"], delta=0.1)

    def test_circumpolar_and_never_rising(self):
        name, evs, status = riseset.describe("Polaris", *CHARLOTTE, START)
        self.assertEqual(status, "always above the horizon")
        self.assertEqual([x["event"] for x in evs], ["transit"])
        _, _, status = riseset.describe("Acrux", *CHARLOTTE, START)
        self.assertEqual(status, "never rises")
        _, _, status = riseset.describe("Sun", *CHARLOTTE, START)
        self.assertIsNone(status)

    def test_midnight_sun_and_polar_night(self):
        _, _, status = riseset.describe("Sun", 78.2, 15.6, datetime(2026, 6, 21))
        self.assertEqual(status, "always above the horizon")
        _, _, status = riseset.describe("Sun", 78.2, 15.6, datetime(2026, 12, 21))
        self.assertEqual(status, "never rises")

    def test_moon_rises_about_50_minutes_later_each_day(self):
        _, a = riseset.events("Moon", *CHARLOTTE, START)
        _, b = riseset.events("Moon", *CHARLOTTE, datetime(2026, 12, 19, 5, 0))
        ra = by_event(a)["rise"]["utc"]
        rb = by_event(b)["rise"]["utc"]
        delay = (rb - ra).total_seconds() / 60.0 - 24 * 60
        self.assertTrue(20 < delay < 80, delay)


if __name__ == "__main__":
    unittest.main()

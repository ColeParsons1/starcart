import math
import unittest
from datetime import datetime

from starcart import coords, moon

# Greatest-eclipse instants (UT) of recent and coming eclipses.
SOLAR = [datetime(2024, 4, 8, 18, 17), datetime(2026, 8, 12, 17, 46)]
LUNAR_TOTAL = [datetime(2025, 3, 14, 6, 59), datetime(2025, 9, 7, 18, 12),
               datetime(2026, 3, 3, 11, 34)]


def lon_offset(dt):
    jd = coords.julian_date(dt)
    lon, lat, _ = moon.moon_ecliptic(jd)
    return (lon - coords.sun_true_longitude_deg(jd)) % 360.0, lat


class TestMoonPosition(unittest.TestCase):
    def test_new_moon_at_solar_eclipses(self):
        for dt in SOLAR:
            with self.subTest(dt=dt):
                d, lat = lon_offset(dt)
                self.assertLess(min(d, 360.0 - d), 0.3)
                self.assertLess(abs(lat), 1.5)  # eclipse limit

    def test_full_moon_in_shadow_at_total_lunar_eclipses(self):
        for dt in LUNAR_TOTAL:
            with self.subTest(dt=dt):
                d, lat = lon_offset(dt)
                self.assertAlmostEqual(d, 180.0, delta=0.3)
                self.assertLess(abs(lat), 0.6)  # inside the umbra

    def test_distance_range(self):
        dists = [moon.moon_radec(2461000.5 + k / 4.0)[2] for k in range(0, 4 * 400)]
        self.assertGreater(min(dists), 355000.0)
        self.assertLess(max(dists), 407500.0)
        self.assertLess(min(dists), 358500.0)  # a perigee is reached
        self.assertGreater(max(dists), 405000.0)  # and an apogee

    def test_radec_consistent_with_ecliptic(self):
        jd = 2461393.5833
        lon, lat, _ = moon.moon_ecliptic(jd)
        ra, dec, _ = moon.moon_radec(jd)
        eps = math.radians(coords.mean_obliquity_deg(jd))
        a, d = math.radians(ra), math.radians(dec)
        sin_b = math.sin(d) * math.cos(eps) - math.cos(d) * math.sin(eps) * math.sin(a)
        self.assertAlmostEqual(math.degrees(math.asin(sin_b)), lat, places=9)


class TestPhase(unittest.TestCase):
    def test_phase_at_eclipses(self):
        f, _, _ = moon.moon_phase(coords.julian_date(SOLAR[0]))
        self.assertLess(f, 0.001)
        f, _, _ = moon.moon_phase(coords.julian_date(LUNAR_TOTAL[0]))
        self.assertGreater(f, 0.999)

    def test_waxing_after_new_moon(self):
        jd = coords.julian_date(SOLAR[0])
        f, elong, waxing = moon.moon_phase(jd + 7.4)
        self.assertTrue(waxing)
        self.assertAlmostEqual(f, 0.5, delta=0.1)
        self.assertIn(moon.phase_name(f, waxing),
                      ("Waxing Crescent", "First Quarter", "Waxing Gibbous"))
        f, _, waxing = moon.moon_phase(jd + 22.0)
        self.assertFalse(waxing)

    def test_phase_names(self):
        self.assertEqual(moon.phase_name(0.01, True), "New Moon")
        self.assertEqual(moon.phase_name(0.2, True), "Waxing Crescent")
        self.assertEqual(moon.phase_name(0.5, False), "Last Quarter")
        self.assertEqual(moon.phase_name(0.8, False), "Waning Gibbous")
        self.assertEqual(moon.phase_name(0.99, False), "Full Moon")


class TestParallax(unittest.TestCase):
    def test_topocentric_altitude(self):
        p = 0.95
        # Horizontal parallax: geocentric altitude p is seen on the horizon.
        self.assertAlmostEqual(moon.topocentric_altitude(p, p), 0.0, places=9)
        self.assertAlmostEqual(moon.topocentric_altitude(90.0, p), 90.0, places=6)
        mid = moon.topocentric_altitude(45.0, p)
        self.assertAlmostEqual(45.0 - mid, p * math.cos(math.radians(45.0)),
                               delta=0.01)


if __name__ == "__main__":
    unittest.main()

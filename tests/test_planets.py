import math
import unittest
from datetime import datetime

from starcart import coords, planets


def elongation(name, dt):
    """Angular distance between a planet and the Sun, in degrees."""
    jd = coords.julian_date(dt)
    r1, d1, _ = planets.planet_radec(name, jd)
    r2, d2, _ = planets.sun_radec(jd)
    r1, d1, r2, d2 = map(math.radians, (r1, d1, r2, d2))
    c = (math.sin(d1) * math.sin(d2)
         + math.cos(d1) * math.cos(d2) * math.cos(r1 - r2))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


class TestSun(unittest.TestCase):
    def test_june_solstice_declination(self):
        # 2026 June solstice: 2026-06-21 08:24 UTC.
        _, dec, dist = planets.sun_radec(
            coords.julian_date(datetime(2026, 6, 21, 8, 24)))
        self.assertAlmostEqual(dec, 23.44, delta=0.05)
        self.assertAlmostEqual(dist, 1.016, delta=0.002)  # near aphelion

    def test_march_equinox(self):
        # 2026 March equinox: 2026-03-20 14:46 UTC.  The J2000-frame RA is
        # offset from 0 by ~0.36 deg of precession; precess to date.
        jd = coords.julian_date(datetime(2026, 3, 20, 14, 46))
        ra, dec, _ = planets.sun_radec(jd)
        ra_d, dec_d = coords.precess_from_j2000(ra, dec, jd)
        self.assertLess(abs((ra_d + 180.0) % 360.0 - 180.0), 0.05)
        self.assertLess(abs(dec_d), 0.05)

    def test_sun_below_horizon_at_night(self):
        jd = coords.julian_date(datetime(2026, 12, 19, 2, 0))  # 21:00 EST
        self.assertLess(planets.sun_alt(35.2, -80.8, jd), -18.0)


class TestTwilight(unittest.TestCase):
    def test_limits(self):
        cases = [(10.0, "day"), (-0.5, "day"), (-1.0, "civil twilight"),
                 (-6.0, "civil twilight"), (-6.1, "nautical twilight"),
                 (-12.5, "astronomical twilight"), (-18.0, "astronomical twilight"),
                 (-18.01, "night"), (-60.0, "night")]
        for alt, name in cases:
            self.assertEqual(planets.twilight(alt)[0], name, alt)

    def test_charlotte_evening_sequence(self):
        # 2026-12-18 at Charlotte: sunset ~17:15 EST, dark by ~18:45.
        seen = []
        for minutes in range(16 * 60, 20 * 60, 15):
            utc = datetime(2026, 12, 18, 21, 0)
            jd = coords.julian_date(utc) + minutes / 1440.0 - 16 / 24.0
            seen.append(planets.twilight(planets.sun_alt(35.2, -80.8, jd))[0])
        order = ["day", "civil twilight", "nautical twilight",
                 "astronomical twilight", "night"]
        compact = [p for i, p in enumerate(seen) if i == 0 or seen[i - 1] != p]
        self.assertEqual(compact, order)


class TestFrames(unittest.TestCase):
    def test_ecliptic_pole_maps_to_j2000_obliquity_at_any_date(self):
        # J2000 ecliptic -> J2000 equatorial must not depend on the date.
        for jd in (2451545.0, 2469807.5, 2415020.5):
            x, y, z = planets._ecliptic_to_equatorial(0.0, 0.0, 1.0, jd)
            dec = math.degrees(math.asin(z))
            self.assertAlmostEqual(90.0 - dec, 23.4392911, places=9)
            self.assertAlmostEqual(x, 0.0, places=12)

    def test_sun_latitude_matches_earth_orbit_plane_in_2100(self):
        # Undo the equatorial rotation with the J2000 obliquity: the Sun's
        # ecliptic latitude must equal minus Earth's heliocentric latitude
        # in the same frame.  With an obliquity of date this was off by
        # ~47 arcsec at the 2100 solstice.
        jd = coords.julian_date(datetime(2100, 6, 21, 12, 0))
        ra, dec, _ = planets.sun_radec(jd)
        eps = math.radians(23.4392911)
        ra, dec = math.radians(ra), math.radians(dec)
        sin_beta = (math.sin(dec) * math.cos(eps)
                    - math.cos(dec) * math.sin(eps) * math.sin(ra))
        ex, ey, ez = planets.heliocentric_ecliptic("Earth", jd)
        earth_beta = math.asin(ez / math.sqrt(ex * ex + ey * ey + ez * ez))
        self.assertAlmostEqual(math.degrees(math.asin(sin_beta)),
                               -math.degrees(earth_beta), delta=1e-9)


class TestPlanetEvents(unittest.TestCase):
    """Published opposition / elongation dates as an end-to-end check."""

    def test_oppositions(self):
        cases = [
            ("Jupiter", datetime(2026, 1, 10)),
            ("Saturn", datetime(2025, 9, 21)),
            ("Mars", datetime(2025, 1, 16)),
        ]
        for name, dt in cases:
            with self.subTest(name=name):
                self.assertGreater(elongation(name, dt), 172.0)

    def test_venus_greatest_eastern_elongation(self):
        # 2026-08-15, about 45.9 degrees.
        self.assertAlmostEqual(
            elongation("Venus", datetime(2026, 8, 15)), 45.9, delta=0.5)

    def test_inferior_planets_stay_near_sun(self):
        for day in range(0, 730, 9):
            dt = datetime.fromordinal(datetime(2026, 1, 1).toordinal() + day)
            self.assertLess(elongation("Mercury", dt), 28.5)
            self.assertLess(elongation("Venus", dt), 47.5)

    def test_distances_in_physical_range(self):
        ranges = {"Mercury": (0.5, 1.5), "Venus": (0.26, 1.74),
                  "Mars": (0.37, 2.68), "Jupiter": (3.9, 6.5),
                  "Saturn": (8.0, 11.1)}
        for day in range(0, 3650, 37):
            jd = 2461041.5 + day
            for name, (lo, hi) in ranges.items():
                _, _, d = planets.planet_radec(name, jd)
                self.assertTrue(lo <= d <= hi, (name, jd, d))

    def test_unknown_body_rejected(self):
        with self.assertRaises(ValueError):
            planets.planet_radec("Pluto", 2451545.0)
        with self.assertRaises(ValueError):
            planets.planet_radec("Earth", 2451545.0)


if __name__ == "__main__":
    unittest.main()

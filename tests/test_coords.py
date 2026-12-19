import math
import unittest
from datetime import datetime

from starcart import catalog, coords


class TestJulianDate(unittest.TestCase):
    def test_j2000_epoch(self):
        self.assertEqual(
            coords.julian_date(datetime(2000, 1, 1, 12, 0, 0)), 2451545.0
        )

    def test_midnight_reference(self):
        # Meeus, Astronomical Algorithms, ex. 7.a: 1987-01-27 0h UT.
        self.assertEqual(
            coords.julian_date(datetime(1987, 1, 27, 0, 0, 0)), 2446822.5
        )

    def test_tz_aware_datetime(self):
        from datetime import timezone, timedelta

        aware = datetime(2000, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(coords.julian_date(aware), 2451545.0)
        shifted = datetime(
            2000, 1, 1, 7, 0, 0, tzinfo=timezone(timedelta(hours=-5))
        )
        self.assertEqual(coords.julian_date(shifted), 2451545.0)


class TestSiderealTime(unittest.TestCase):
    def test_gmst_at_j2000(self):
        self.assertAlmostEqual(
            coords.gmst_deg(2451545.0), 280.46062, delta=0.01
        )

    def test_lst_wraps(self):
        jd = coords.julian_date(datetime(2026, 12, 18, 21, 0, 0))
        lst = coords.local_sidereal_time_deg(jd, -80.8)
        self.assertTrue(0.0 <= lst < 360.0)


class TestEquatorialToHorizontal(unittest.TestCase):
    def test_polaris_altitude_matches_latitude(self):
        """The pole star sits at an altitude equal to the observer latitude."""
        polaris = catalog.get_star("Polaris")
        for hour in range(0, 24, 3):
            utc = datetime(2026, 12, 18, hour, 0, 0)
            jd = coords.julian_date(utc)
            alt, az = coords.alt_az(
                polaris.ra_deg, polaris.dec_deg, 35.2,
                coords.local_sidereal_time_deg(jd, -80.8),
            )
            self.assertAlmostEqual(alt, 35.2, delta=1.0)
            # Azimuth flips through north; always near 0 or 360.
            self.assertTrue(min(az, 360.0 - az) < 20.0)

    def test_object_on_horizon_at_rising_has_alt_zero(self):
        # dec = 0, hour angle -90 deg (LST 270, RA 0) -> rising due east.
        alt, az = coords.alt_az(0.0, 0.0, 0.0, 270.0)
        self.assertAlmostEqual(alt, 0.0, delta=1e-9)
        self.assertAlmostEqual(az, 90.0, delta=1e-9)

    def test_transiting_object_is_due_south_or_north(self):
        # hour angle 0 on the meridian; for lat 35 and dec 0 the object
        # transits due south at altitude 55 = 90 - 35.
        alt, az = coords.alt_az(0.0, 0.0, 35.0, 0.0)
        self.assertAlmostEqual(alt, 55.0, delta=1e-9)
        self.assertAlmostEqual(az, 180.0, delta=1e-9)


class TestPrecession(unittest.TestCase):
    def test_meeus_example_21b(self):
        # Meeus, Astronomical Algorithms, ex. 21.b: theta Persei (proper
        # motion applied) precessed from J2000 to 2028 Nov 13.19.
        ra, dec = coords.precess_from_j2000(41.054063, 49.227750, 2462088.69)
        self.assertAlmostEqual(ra, 41.547214, delta=2e-5)
        self.assertAlmostEqual(dec, 49.348483, delta=2e-5)

    def test_identity_at_epoch(self):
        ra, dec = coords.precess_from_j2000(123.4, -45.6, 2451545.0)
        self.assertAlmostEqual(ra, 123.4, places=9)
        self.assertAlmostEqual(dec, -45.6, places=9)

    def test_polaris_with_precession_tracks_latitude_closely(self):
        polaris = catalog.get_star("Polaris")
        jd0 = coords.julian_date(datetime(2026, 12, 19, 2, 0))
        ra, dec = coords.precess_from_j2000(polaris.ra_deg, polaris.dec_deg, jd0)
        self.assertAlmostEqual(dec, 89.37, delta=0.03)  # Polaris dec in 2026
        for lat in (10.0, 35.2, 51.5, 64.0):
            for k in range(8):
                jd = jd0 + k * 0.125
                lst = coords.local_sidereal_time_deg(jd, -80.8)
                alt, _ = coords.alt_az(ra, dec, lat, lst)
                # altitude = latitude to within Polaris's polar distance
                self.assertLessEqual(abs(alt - lat), 90.0 - dec + 1e-6)


class TestRoundTrip(unittest.TestCase):
    def test_altaz_hour_angle_round_trip(self):
        sirius = catalog.get_star("Sirius")
        cases = [
            (35.2, 12.0),    # mid-northern site
            (-33.87, 200.0), # Sydney
            (0.0, 310.0),   # equator
            (61.0, 75.5),   # high northern
        ]
        for lat, lst in cases:
            alt, az = coords.alt_az(sirius.ra_deg, sirius.dec_deg, lat, lst)
            ha, dec = coords.ha_dec(alt, az, lat)
            ra = coords.ra_from_ha(ha, lst)
            self.assertAlmostEqual(dec, sirius.dec_deg, delta=1e-9,
                                   msg="lat=%s lst=%s" % (lat, lst))
            self.assertAlmostEqual(
                (ra - sirius.ra_deg + 180.0) % 360.0 - 180.0, 0.0, delta=1e-9,
                msg="lat=%s lst=%s" % (lat, lst),
            )

    def test_observe_matches_alt_az(self):
        utc = datetime(2026, 12, 18, 21, 0, 0)
        jd = coords.julian_date(utc)
        star = catalog.get_star("Betelgeuse")
        lst = coords.local_sidereal_time_deg(jd, -80.8)
        alt, az, ha = coords.observe(star.ra_deg, star.dec_deg, 35.2, -80.8, jd)
        alt2, az2 = coords.alt_az(star.ra_deg, star.dec_deg, 35.2, lst)
        self.assertEqual((alt, az), (alt2, az2))
        self.assertAlmostEqual(
            (ha - coords.hour_angle_deg(star.ra_deg, lst)) % 360.0, 0.0,
            delta=1e-9,
        )


class TestRefraction(unittest.TestCase):
    @staticmethod
    def bennett_arcmin(apparent_alt):
        # Bennett (1982): refraction from the *apparent* altitude.
        h0 = apparent_alt
        return 1.0 / math.tan(math.radians(h0 + 7.31 / (h0 + 4.4)))

    def test_agrees_with_bennett_inverse(self):
        # Meeus ch. 16: the two formulas are consistent to ~4 arcsec.
        for h in (-0.5, 0.0, 1.0, 5.0, 15.0, 30.0, 45.0, 70.0, 85.0):
            with self.subTest(h=h):
                r = coords.refraction_deg(h) * 60.0
                self.assertAlmostEqual(r, self.bennett_arcmin(h + r / 60.0),
                                       delta=0.1)

    def test_classic_values(self):
        # ~34' at the apparent horizon (so the true horizon object is
        # raised to about 0.57 deg), ~1' at 45 deg, ~0 at the zenith.
        self.assertAlmostEqual(coords.apparent_altitude(-0.57), 0.0, delta=0.02)
        self.assertAlmostEqual(coords.refraction_deg(45.0) * 60.0, 1.0,
                               delta=0.05)
        self.assertLess(abs(coords.refraction_deg(90.0)) * 3600.0, 0.5)
        self.assertEqual(coords.refraction_deg(-10.0), 0.0)

    def test_monotonic_and_weather_scaling(self):
        alts = [x / 4.0 for x in range(-6, 360)]
        r = [coords.refraction_deg(a) for a in alts]
        self.assertTrue(all(a >= b for a, b in zip(r, r[1:])))
        base = coords.refraction_deg(10.0)
        self.assertAlmostEqual(coords.refraction_deg(10.0, pressure_mbar=505.0),
                               base / 2.0, places=12)
        self.assertLess(coords.refraction_deg(10.0, temp_c=35.0), base)


if __name__ == "__main__":
    unittest.main()

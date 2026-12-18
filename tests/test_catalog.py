import unittest

from starcart import catalog, constellations


class TestCatalog(unittest.TestCase):
    def test_catalog_size(self):
        self.assertGreaterEqual(len(catalog.STARS), 140)

    def test_unique_names(self):
        names = [s.name for s in catalog.STARS]
        self.assertEqual(len(names), len(set(names)))

    def test_ranges(self):
        for star in catalog.STARS:
            self.assertGreaterEqual(star.ra_deg, 0.0)
            self.assertLess(star.ra_deg, 360.0)
            self.assertGreaterEqual(star.dec_deg, -90.0)
            self.assertLessEqual(star.dec_deg, 90.0)
            self.assertLess(star.mag, 6.0)

    def test_sirius_matches_published_values(self):
        """Sirius: RA 6h45m, Dec -16d43', mag -1.46."""
        sirius = catalog.get_star("Sirius")
        self.assertIsNotNone(sirius)
        self.assertAlmostEqual(sirius.ra_deg, (6 + 45.0 / 60.0) * 15.0, delta=0.05)
        self.assertAlmostEqual(sirius.dec_deg, -(16 + 43.0 / 60.0), delta=0.05)
        self.assertAlmostEqual(sirius.mag, -1.46, delta=0.01)

    def test_polaris_near_north_celestial_pole(self):
        polaris = catalog.get_star("Polaris")
        self.assertAlmostEqual(polaris.dec_deg, 89.4, delta=0.2)

    def test_brightest_ordered(self):
        stars = catalog.brightest()
        mags = [s.mag for s in stars]
        self.assertEqual(mags, sorted(mags))
        self.assertEqual(stars[0].name, "Sirius")

    def test_stars_just_south_of_equator_keep_sign(self):
        mintaka = catalog.get_star("Mintaka")
        self.assertAlmostEqual(mintaka.dec_deg, -(17 / 60.0 + 57 / 3600.0),
                               delta=1e-9)
        self.assertLess(catalog.get_star("Sadalmelik").dec_deg, 0.0)

    def test_reference_positions(self):
        # name: (RA hours, Dec degrees) from standard J2000 references.
        refs = {"Vega": (18.6156, 38.7837), "Betelgeuse": (5.9195, 7.4071),
                "Polaris": (2.5303, 89.2641), "Alpheratz": (0.1398, 29.0904),
                "Acrux": (12.4433, -63.0991)}
        for name, (ra_h, dec) in refs.items():
            star = catalog.get_star(name)
            self.assertAlmostEqual(star.ra_deg / 15.0, ra_h, delta=0.002)
            self.assertAlmostEqual(star.dec_deg, dec, delta=0.01)

    def test_constellation_figures_resolve(self):
        segs = list(constellations.segments())
        self.assertGreater(len(segs), 80)
        for fig, a, b in segs:
            self.assertIsNotNone(a, fig)
            self.assertIsNotNone(b, fig)

    def test_find_prefix(self):
        hits = catalog.find("alde")
        self.assertTrue(any(s.name == "Aldebaran" for s in hits))


if __name__ == "__main__":
    unittest.main()

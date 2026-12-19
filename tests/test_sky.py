import unittest
from datetime import datetime

from starcart import chart, coords, sky

CHARLOTTE = (35.2, -80.8)
JD = coords.julian_date(datetime(2026, 12, 19, 2, 0))


class TestResolve(unittest.TestCase):
    def test_kinds_and_case(self):
        self.assertEqual(sky.resolve("sirius"), ("Sirius", "star"))
        self.assertEqual(sky.resolve("SATURN"), ("Saturn", "planet"))
        self.assertEqual(sky.resolve(" moon "), ("Moon", "moon"))
        self.assertEqual(sky.resolve("Sun"), ("Sun", "sun"))

    def test_unknown_suggests(self):
        with self.assertRaises(KeyError) as ctx:
            sky.resolve("Betelguese")
        self.assertIn("did you mean: Betelgeuse", str(ctx.exception))
        with self.assertRaises(KeyError) as ctx:
            sky.resolve("Jupitr")
        self.assertIn("Jupiter", str(ctx.exception))


class TestLocate(unittest.TestCase):
    def test_matches_chart_positions(self):
        _svg, info = chart.render_chart_svg(CHARLOTTE[0], CHARLOTTE[1],
                                            datetime(2026, 12, 19, 2, 0))
        sat = sky.locate("Saturn", CHARLOTTE[0], CHARLOTTE[1], JD)
        chart_sat = info["planets"][0]
        self.assertAlmostEqual(sat["alt"], chart_sat["alt"], places=9)
        self.assertAlmostEqual(sat["az"], chart_sat["az"], places=9)
        m = sky.locate("Moon", CHARLOTTE[0], CHARLOTTE[1], JD)
        self.assertAlmostEqual(m["alt"], info["moon"]["alt"], places=9)

    def test_polaris_and_refraction(self):
        p = sky.locate("Polaris", CHARLOTTE[0], CHARLOTTE[1], JD)
        self.assertAlmostEqual(p["alt"], 35.2, delta=0.7)
        geo = sky.locate("Polaris", CHARLOTTE[0], CHARLOTTE[1], JD,
                         refraction=False)
        self.assertAlmostEqual(p["alt"] - geo["alt"], 1.4 / 60.0, delta=0.3 / 60.0)
        self.assertEqual(p["mag"], 1.98)

    def test_sun_below_horizon_at_night(self):
        s = sky.locate("sun", CHARLOTTE[0], CHARLOTTE[1], JD)
        self.assertLess(s["alt"], -18.0)
        self.assertAlmostEqual(s["dist"], 0.984, delta=0.003)  # near perihelion


if __name__ == "__main__":
    unittest.main()

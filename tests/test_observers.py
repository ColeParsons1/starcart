"""Observers away from mid-northern latitudes: southern, equatorial, polar."""

import contextlib
import io
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime

from starcart import chart, cli, riseset, sky

SVG_NS = "{http://www.w3.org/2000/svg}"
SYDNEY = (-33.87, 151.21)
SYD_UTC = datetime(2026, 12, 18, 12, 0)  # 23:00 AEDT


class TestSouthernHemisphere(unittest.TestCase):
    def setUp(self):
        self.svg, self.info = chart.render_chart_svg(SYDNEY[0], SYDNEY[1],
                                                     SYD_UTC, size=800)
        root = ET.fromstring(self.svg)
        self.titles = {t.text.split(" (")[0]
                       for t in root.iter(SVG_NS + "title")}

    def test_southern_stars_shown_polaris_hidden(self):
        for name in ("Acrux", "Canopus", "Achernar", "Sirius"):
            self.assertIn(name, self.titles)
        self.assertNotIn("Polaris", self.titles)

    def test_south_celestial_pole_stars_circumpolar(self):
        # Beta Hydri (Dec -77) never sets from Sydney; Polaris never rises.
        _, _, status = riseset.describe("Beta Hydri", *SYDNEY, SYD_UTC)
        self.assertEqual(status, "always above the horizon")
        _, _, status = riseset.describe("Polaris", *SYDNEY, SYD_UTC)
        self.assertEqual(status, "never rises")

    def test_crux_due_south_side(self):
        p = sky.locate("Acrux", *SYDNEY, 2461392.0)
        self.assertTrue(90.0 < p["az"] < 270.0)


class TestEquatorAndPoles(unittest.TestCase):
    def test_equator_sees_both_poles_on_horizon(self):
        p = sky.locate("Polaris", 0.0, 0.0, 2461393.5, refraction=False)
        self.assertAlmostEqual(p["alt"], 0.0, delta=0.7)

    def test_pole_altitude_equals_declination(self):
        for name in ("Sirius", "Vega", "Capella"):
            p = sky.locate(name, 90.0, 0.0, 2461393.5, refraction=False)
            self.assertAlmostEqual(p["alt"], p["dec"], places=6)

    def test_charts_render_at_poles(self):
        for lat in (90.0, -90.0, 0.0):
            svg, info = chart.render_chart_svg(lat, 0.0, SYD_UTC, size=600)
            ET.fromstring(svg)
            self.assertGreater(info["stars_drawn"], 50)

    def test_long_names_keep_columns_aligned(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.main(["where", "Acrux", "Beta Trianguli Australis", "--lat",
                      str(SYDNEY[0]), "--lon", str(SYDNEY[1]), "--when",
                      "2026-12-18 23:00", "--tz", "Australia/Sydney"])
        rows = buf.getvalue().splitlines()[1:]
        self.assertEqual(rows[0].index(" alt "), rows[1].index(" alt "))


if __name__ == "__main__":
    unittest.main()

import math
import contextlib
import io
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime

from starcart import chart, cli

SVG_NS = "{http://www.w3.org/2000/svg}"
CHARLOTTE = (35.2, -80.8)


class TestChartSVG(unittest.TestCase):
    def setUp(self):
        self.utc = datetime(2026, 12, 19, 2, 0)  # 21:00 EST on Dec 18
        self.svg, self.info = chart.render_chart_svg(
            CHARLOTTE[0], CHARLOTTE[1], self.utc, size=800)

    def test_svg_is_well_formed(self):
        root = ET.fromstring(self.svg)
        self.assertEqual(root.tag, SVG_NS + "svg")
        self.assertEqual(root.get("width"), "800")

    def test_counts_reported(self):
        self.assertGreater(self.info["stars_drawn"], 60)
        self.assertGreater(self.info["segments_drawn"], 30)
        self.assertLess(self.info["sun_alt"], -18.0)
        self.assertEqual(self.info["twilight"], "night")
        names = [p["name"] for p in self.info["planets"]]
        self.assertIn("Saturn", names)
        self.assertEqual(self.info["planets_drawn"], len(names))

    def test_all_star_markers_inside_horizon(self):
        root = ET.fromstring(self.svg)
        cx = cy = 400.0
        radius = 800 * 0.42
        for c in root.iter(SVG_NS + "circle"):
            title = c.find(SVG_NS + "title")
            if title is None:
                continue
            d = ((float(c.get("cx")) - cx) ** 2
                 + (float(c.get("cy")) - cy) ** 2) ** 0.5
            self.assertLessEqual(d, radius + 1e-6, title.text)

    def test_compass_labels_outside_horizon(self):
        root = ET.fromstring(self.svg)
        labels = {t.text: t for t in root.iter(SVG_NS + "text")}
        for name in ("N", "E", "S", "W"):
            self.assertIn(name, labels)
        n, s = labels["N"], labels["S"]
        self.assertLess(float(n.get("y")), 400 - 800 * 0.42)
        self.assertGreater(float(s.get("y")), 400 + 800 * 0.42)
        # East is drawn on the left when looking up.
        self.assertLess(float(labels["E"].get("x")),
                        float(labels["W"].get("x")))

    def test_orion_is_up_in_the_east_on_a_december_evening(self):
        root = ET.fromstring(self.svg)
        titles = [t.text for t in root.iter(SVG_NS + "title")]
        for star in ("Betelgeuse (mag 0.50)", "Rigel (mag 0.13)",
                     "Polaris (mag 1.98)"):
            self.assertIn(star, titles)
        self.assertNotIn("Antares (mag 1.09)", titles)

    def test_refraction_lifts_stars_near_the_horizon(self):
        _, geo = chart.render_chart_svg(CHARLOTTE[0], CHARLOTTE[1], self.utc,
                                        size=800, refraction=False)
        self.assertTrue(self.info["refraction"])
        self.assertFalse(geo["refraction"])
        self.assertGreaterEqual(self.info["stars_drawn"], geo["stars_drawn"])
        by_name = {p["name"]: p for p in geo["planets"]}
        for p in self.info["planets"]:
            lift = p["alt"] - by_name[p["name"]]["alt"]
            self.assertGreater(lift, 0.0)
            self.assertLess(lift, 0.6)
        # The Sun's altitude (used for twilight) stays geometric.
        self.assertEqual(self.info["sun_alt"], geo["sun_alt"])

    def test_moon_drawn_with_phase(self):
        m = self.info["moon"]
        self.assertTrue(m["visible"])
        self.assertEqual(m["phase"], "Waxing Gibbous")  # full Moon is Dec 24
        self.assertGreater(m["fraction"], 0.5)
        root = ET.fromstring(self.svg)
        groups = [g for g in root.iter(SVG_NS + "g") if g.get("id") == "moon"]
        self.assertEqual(len(groups), 1)
        self.assertIn("Waxing Gibbous", groups[0].find(SVG_NS + "title").text)

    def test_moon_glyph_terminator(self):
        # Crescent: terminator bulges toward the lit side (sweep 0);
        # gibbous: away from it (sweep 1); quarter: straight line.
        self.assertIn("0 0 0 0 -9.00", chart.moon_glyph(0, 0, 9, 0.2, 0))
        self.assertIn("0 0 1 0 -9.00", chart.moon_glyph(0, 0, 9, 0.8, 0))
        self.assertIn("A 0.00 9.00", chart.moon_glyph(0, 0, 9, 0.5, 0))
        ET.fromstring('<svg xmlns="http://www.w3.org/2000/svg">%s</svg>'
                      % chart.moon_glyph(10, 10, 9, 0.3, 45))

    def test_labels_do_not_overlap(self):
        # Castor and Pollux used to print on top of each other.
        for label_mag in (1.6, 2.5):
            svg, info = chart.render_chart_svg(
                CHARLOTTE[0], CHARLOTTE[1], self.utc, size=800,
                label_mag=label_mag)
            boxes = info["label_boxes"]
            self.assertGreater(len(boxes), 10)
            for i, a in enumerate(boxes):
                self.assertTrue(0 <= a[0] and a[2] <= 800, a)
                for b in boxes[:i]:
                    self.assertEqual(chart._overlap(a, b), 0.0, (a, b))
        root = ET.fromstring(self.svg)
        texts = [t.text for t in root.iter(SVG_NS + "text")]
        for name in ("Castor", "Pollux", "Saturn", "Moon"):
            self.assertIn(name, texts)

    def test_ecliptic_and_equator_drawn(self):
        root = ET.fromstring(self.svg)
        groups = {g.get("id"): g for g in root.iter(SVG_NS + "g")}
        cx = cy = 400.0
        for gid in ("ecliptic", "equator"):
            paths = groups[gid].findall(SVG_NS + "path")
            self.assertGreaterEqual(len(paths), 1)
            nums = [float(v) for p in paths
                    for v in p.get("d").replace("M", " ").replace("L", " ").split()]
            for x, y in zip(nums[::2], nums[1::2]):
                self.assertLessEqual(math.hypot(x - cx, y - cy), 800 * 0.42 + 0.5)
        # Saturn lies within ~2.5 deg of the ecliptic, so its marker is
        # close to some ecliptic vertex (2 deg sampling).
        sat = [c for c in root.iter(SVG_NS + "circle")
               if c.find(SVG_NS + "title") is not None
               and c.find(SVG_NS + "title").text == "Saturn"][0]
        sx, sy = float(sat.get("cx")), float(sat.get("cy"))
        ecl = [float(v) for p in groups["ecliptic"].findall(SVG_NS + "path")
               for v in p.get("d").replace("M", " ").replace("L", " ").split()]
        nearest = min(math.hypot(x - sx, y - sy)
                      for x, y in zip(ecl[::2], ecl[1::2]))
        self.assertLess(nearest, 20.0)
        svg, info = chart.render_chart_svg(CHARLOTTE[0], CHARLOTTE[1], self.utc,
                                           size=800, guides=False)
        self.assertNotIn('id="ecliptic"', svg)

    def test_great_circle_paths_split_at_horizon(self):
        pts = [(10.0, 0.0), (20.0, 90.0), (-5.0, 180.0), (5.0, 270.0)]
        paths = chart.great_circle_paths(pts, lambda a, z: (a, z))
        self.assertEqual(len(paths), 1)
        self.assertEqual(paths[0], "M 5.0 270.0 L 10.0 0.0 L 20.0 90.0")
        self.assertEqual(chart.great_circle_paths([(-1, 0), (-2, 9)],
                                                  lambda a, z: (a, z)), [])

    def test_mag_limit_hides_faint_stars_and_their_segments(self):
        svg, info = chart.render_chart_svg(CHARLOTTE[0], CHARLOTTE[1],
                                           self.utc, size=800, mag_limit=1.0)
        root = ET.fromstring(svg)
        mags = [float(t.text.rsplit("mag ", 1)[1].rstrip(")"))
                for t in root.iter(SVG_NS + "title") if "(mag " in t.text]
        self.assertTrue(mags)
        self.assertLessEqual(max(mags), 1.0)
        self.assertLess(info["stars_drawn"], self.info["stars_drawn"])
        self.assertLess(info["segments_drawn"], self.info["segments_drawn"])
        # Betelgeuse (0.50) and Rigel (0.13) stay; Bellatrix (1.64) goes.
        titles = [t.text for t in root.iter(SVG_NS + "title")]
        self.assertIn("Rigel (mag 0.13)", titles)
        self.assertNotIn("Bellatrix (mag 1.64)", titles)

    def test_deterministic(self):
        again, _ = chart.render_chart_svg(
            CHARLOTTE[0], CHARLOTTE[1], self.utc, size=800)
        self.assertEqual(self.svg, again)


class TestChartHTML(unittest.TestCase):
    def test_twilight_note_and_sky_tint(self):
        # Charlotte, 17:30 EST: the Sun has just set (civil twilight).
        page, info = chart.render_chart_html(
            35.2, -80.8, datetime(2026, 12, 18, 22, 30))
        self.assertEqual(info["twilight"], "civil twilight")
        self.assertIn("(civil twilight)", page)
        self.assertIn('fill="#2b4677"', page)
        night, _ = chart.render_chart_html(35.2, -80.8,
                                           datetime(2026, 12, 19, 2, 0))
        self.assertIn("(night)", night)

    def test_title_is_escaped(self):
        page, _ = chart.render_chart_html(
            35.2, -80.8, datetime(2026, 12, 19, 2, 0),
            title='Tom & Jerry\'s <script>alert(1)</script> "sky"')
        self.assertNotIn("<script>", page)
        self.assertIn("Tom &amp; Jerry", page)
        head = page[:page.index("<svg")]
        self.assertEqual(head.count("&lt;script&gt;"), 2)  # <title> and <h1>


class TestCLI(unittest.TestCase):
    def test_parse_when(self):
        self.assertEqual(cli.parse_when("2026-12-18 21:00"),
                         datetime(2026, 12, 18, 21, 0))
        self.assertIsNone(cli.parse_when("next tuesday"))

    def test_chart_command_writes_html_with_est_conversion(self):
        out = os.path.join(tempfile.mkdtemp(), "sky.html")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.main(["chart", "--lat", "35.2", "--lon", "-80.8",
                      "--when", "2026-12-18 21:00", "--out", out])
        text = buf.getvalue()
        self.assertIn("2026-12-19 02:00:00 UTC", text)
        with open(out, encoding="utf-8") as fh:
            html = fh.read()
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertIn("2026-12-19 02:00 UTC", html)
        svg = html[html.index("<svg"):html.index("</svg>") + 6]
        ET.fromstring(svg)

    def test_bad_when_rejected(self):
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stderr(io.StringIO()):
                cli.main(["chart", "--lat", "0", "--lon", "0",
                          "--when", "garbage", "--out", os.devnull])

    def test_where_command(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.main(["where", "sirius", "Moon", "Sun", "--lat", "35.2",
                      "--lon", "-80.8", "--when", "2026-12-18 21:00"])
        lines = buf.getvalue().splitlines()
        self.assertIn("2026-12-19 02:00:00 UTC", lines[0])
        self.assertTrue(lines[1].lstrip().startswith("Sirius"))
        self.assertIn("mag -1.46", lines[1])
        self.assertIn("km", lines[2])
        self.assertIn("(below horizon)", lines[3])
        with self.assertRaises(SystemExit) as ctx:
            with contextlib.redirect_stdout(io.StringIO()):
                cli.main(["where", "Vulcan", "--lat", "0", "--lon", "0"])
        self.assertIn("unknown object", str(ctx.exception.code))

    def test_svg_output_by_extension(self):
        out = os.path.join(tempfile.mkdtemp(), "sky.svg")
        with contextlib.redirect_stdout(io.StringIO()):
            cli.main(["chart", "--lat", "35.2", "--lon", "-80.8", "--when",
                      "2026-12-18 21:00", "--out", out])
        with open(out, encoding="utf-8") as fh:
            text = fh.read()
        self.assertTrue(text.startswith('<?xml version="1.0"'))
        root = ET.fromstring(text.encode("utf-8"))
        self.assertEqual(root.tag, SVG_NS + "svg")
        self.assertIn("Georgia", root.get("font-family"))
        self.assertNotIn("<html", text)

    def test_json_export(self):
        import json
        d = tempfile.mkdtemp()
        out, js = os.path.join(d, "sky.html"), os.path.join(d, "sky.json")
        with contextlib.redirect_stdout(io.StringIO()):
            cli.main(["chart", "--lat", "35.2", "--lon", "-80.8", "--when",
                      "2026-12-18 21:00", "--out", out, "--json", js])
        with open(js, encoding="utf-8") as fh:
            doc = json.load(fh)
        self.assertEqual(doc["utc"], "2026-12-19T02:00:00Z")
        self.assertEqual(doc["sun"]["twilight"], "night")
        self.assertEqual([p["name"] for p in doc["planets"]], ["Saturn"])
        self.assertEqual(doc["moon"]["phase"], "Waxing Gibbous")
        names = {s["name"]: s for s in doc["stars"]}
        self.assertIn("Polaris", names)
        self.assertAlmostEqual(names["Polaris"]["alt"], 35.2, delta=0.7)
        self.assertTrue(all(s["alt"] >= 0.3 for s in doc["stars"]))
        self.assertEqual(len(doc["stars"]), 84)

    def test_riseset_command(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.main(["riseset", "Sun", "Polaris", "--lat", "35.2", "--lon",
                      "-80.8", "--when", "2026-12-18", "--tz",
                      "America/New_York"])
        lines = buf.getvalue().splitlines()
        self.assertIn("UTC-5.0 h", lines[0])
        self.assertRegex(lines[1], r"Sun +rise 07:2\d .*transit 12:\d\d .*set 17:1\d")
        self.assertIn("always above the horizon", lines[2])

    def test_named_time_zone_follows_daylight_saving(self):
        winter = cli.local_to_utc(datetime(2026, 12, 18, 21, 0),
                                  tz_name="America/New_York")
        summer = cli.local_to_utc(datetime(2026, 7, 4, 21, 0),
                                  tz_name="America/New_York")
        self.assertEqual(winter, datetime(2026, 12, 19, 2, 0))
        self.assertEqual(summer, datetime(2026, 7, 5, 1, 0))
        self.assertEqual(cli.local_to_utc(datetime(2026, 12, 18, 23, 0),
                                          tz_name="Australia/Sydney"),
                         datetime(2026, 12, 18, 12, 0))
        # Fixed offsets still work, and -5 is the default.
        self.assertEqual(cli.local_to_utc(datetime(2026, 1, 1, 0, 0)),
                         datetime(2026, 1, 1, 5, 0))
        self.assertEqual(cli.local_to_utc(datetime(2026, 1, 1, 0, 0), 5.5),
                         datetime(2025, 12, 31, 18, 30))

    def test_unknown_time_zone_rejected(self):
        with self.assertRaises(ValueError):
            cli.local_to_utc(datetime(2026, 1, 1), tz_name="Mars/Olympus")
        with self.assertRaises(SystemExit) as ctx:
            cli.main(["chart", "--lat", "0", "--lon", "0", "--when",
                      "2026-01-01 00:00", "--tz", "Mars/Olympus",
                      "--out", os.devnull])
        self.assertIn("unknown time zone", str(ctx.exception.code))

    def test_out_of_range_options_rejected(self):
        bad = [["--lat", "120", "--lon", "0"],
               ["--lat", "35", "--lon", "-200"],
               ["--lat", "nan", "--lon", "0"],
               ["--lat", "35", "--lon", "0", "--size", "-5"],
               ["--lat", "35", "--lon", "0", "--tz-hours", "30"]]
        for extra in bad:
            with self.subTest(extra=extra):
                err = io.StringIO()
                with self.assertRaises(SystemExit) as ctx:
                    with contextlib.redirect_stderr(err):
                        cli.main(["chart"] + extra + ["--out", os.devnull])
                self.assertEqual(ctx.exception.code, 2)
                self.assertIn("must be", err.getvalue())


if __name__ == "__main__":
    unittest.main()

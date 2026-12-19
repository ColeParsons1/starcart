import contextlib
import io
import os
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime

from starcart import cli, timelapse


class TestTimelapse(unittest.TestCase):
    def test_frames_step_through_the_evening(self):
        page, infos = timelapse.render_timelapse_html(
            35.2, -80.8, datetime(2026, 12, 18, 22, 0), frames=5,
            step_minutes=60, size=400, tz_offset_hours=-5)
        self.assertEqual(len(infos), 5)
        suns = [i["sun_alt"] for i in infos]
        self.assertEqual(suns, sorted(suns, reverse=True))  # Sun keeps sinking
        self.assertEqual(infos[0]["twilight"], "day")
        self.assertEqual(infos[-1]["twilight"], "night")
        frames = re.findall(r'<div class="frame"( hidden)? data-stamp="([^"]+)">', page)
        self.assertEqual(len(frames), 5)
        self.assertEqual(frames[0][0], "")  # only the first frame visible
        self.assertTrue(all(f[0] for f in frames[1:]))
        self.assertTrue(frames[0][1].startswith("2026-12-18 17:00 local"))
        for svg in re.findall(r"<svg .*?</svg>", page, re.S):
            ET.fromstring(svg)
        self.assertIn("5 frames, 60 min apart", page)
        self.assertIn('max="4"', page)

    def test_rejects_bad_frame_counts(self):
        with self.assertRaises(ValueError):
            timelapse.render_timelapse_html(0, 0, datetime(2026, 1, 1), frames=1)
        with self.assertRaises(ValueError):
            timelapse.render_timelapse_html(0, 0, datetime(2026, 1, 1),
                                            step_minutes=0)

    def test_animate_command(self):
        out = os.path.join(tempfile.mkdtemp(), "t.html")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            cli.main(["animate", "--lat", "35.2", "--lon", "-80.8", "--when",
                      "2026-12-18 17:00", "--frames", "3", "--step", "90",
                      "--size", "400", "--out", out])
        self.assertIn("3 frames from 2026-12-18 22:00:00 UTC", buf.getvalue())
        with open(out, encoding="utf-8") as fh:
            self.assertIn("starcartTimelapse", fh.read())
        with self.assertRaises(SystemExit):
            cli.main(["animate", "--lat", "0", "--lon", "0", "--frames", "1",
                      "--out", os.devnull])


if __name__ == "__main__":
    unittest.main()

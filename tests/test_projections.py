import math
import random
import unittest

from starcart import projections


class TestStereographic(unittest.TestCase):
    def test_zenith_at_origin_and_horizon_on_unit_circle(self):
        x, y = projections.project(90.0, 123.0)
        self.assertAlmostEqual(x, 0.0, places=12)
        self.assertAlmostEqual(y, 0.0, places=12)
        for az in range(0, 360, 15):
            x, y = projections.project(0.0, az)
            self.assertAlmostEqual(math.hypot(x, y), 1.0, places=12)

    def test_orientation_north_up_east_left(self):
        nx, ny = projections.project(0.0, 0.0)
        ex, ey = projections.project(0.0, 90.0)
        self.assertAlmostEqual(ny, -1.0)   # north at the top (SVG y up is -)
        self.assertAlmostEqual(ex, -1.0)   # east to the left

    def test_inverse_round_trip(self):
        rng = random.Random(42)
        for _ in range(2000):
            alt = rng.uniform(0.01, 89.99)
            az = rng.uniform(0.0, 360.0)
            alt2, az2 = projections.unproject(*projections.project(alt, az))
            self.assertLess(abs(alt2 - alt), 1e-6)
            daz = (az2 - az + 180.0) % 360.0 - 180.0
            self.assertLess(abs(daz), 1e-6)

    def test_plane_round_trip(self):
        rng = random.Random(7)
        for _ in range(1000):
            r = rng.uniform(0.0, 0.999)
            t = rng.uniform(0.0, 2 * math.pi)
            x, y = r * math.cos(t), r * math.sin(t)
            x2, y2 = projections.project(*projections.unproject(x, y))
            self.assertLess(abs(x2 - x), 1e-6)
            self.assertLess(abs(y2 - y), 1e-6)

    def test_below_horizon_clipped(self):
        x, y = projections.project(-20.0, 200.0)
        self.assertAlmostEqual(math.hypot(x, y), 1.0, places=12)
        x, y = projections.project(-20.0, 200.0, clip_to_horizon=False)
        self.assertGreater(math.hypot(x, y), 1.0)

    def test_conformal_scale_is_isotropic(self):
        # Stereographic projection preserves angles: the radial and
        # tangential scale factors agree at every point.
        for alt in (10.0, 35.0, 70.0):
            h = 1e-5
            x0, y0 = projections.project(alt, 40.0)
            xr, yr = projections.project(alt + h, 40.0)
            xt, yt = projections.project(alt, 40.0 + h)
            radial = math.hypot(xr - x0, yr - y0) / math.radians(h)
            tangential = (math.hypot(xt - x0, yt - y0)
                          / (math.radians(h) * math.cos(math.radians(alt))))
            self.assertAlmostEqual(radial / tangential, 1.0, places=4)


if __name__ == "__main__":
    unittest.main()

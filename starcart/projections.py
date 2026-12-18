"""Stereographic sky-dome projection for starcart.

The whole visible hemisphere is projected from the antizenith onto a plane
tangent at the zenith, looking *up* at the sky:

* the zenith maps to the origin (0, 0);
* the horizon maps to the unit circle;
* north is at the top, and east is to the **left** (the mirror behaviour
  you get when you lie on your back with your head pointing north).

The radial map is ``r = tan((90 - alt) / 2)`` in degrees, so the horizon
lies at radius exactly 1 and the projection is conformal.  The inverse
recovers the sky position to floating-point precision for any point inside
the unit circle.
"""

import math

__all__ = ["project", "unproject", "HORIZON_RADIUS"]

HORIZON_RADIUS = 1.0


def project(alt_deg, az_deg, clip_to_horizon=True):
    """Project altitude/azimuth to plane coordinates (x, y) on the unit disk.

    ``x`` grows to the right (west), ``y`` grows downward (south), matching
    SVG coordinates once the caller scales by the chart radius.  When
    ``clip_to_horizon`` is true, objects below the horizon are clamped onto
    the horizon circle instead of falling outside the disk.
    """
    alt = alt_deg
    if clip_to_horizon and alt < 0.0:
        alt = 0.0
    r = math.tan(math.radians((90.0 - alt) / 2.0))
    az = math.radians(az_deg)
    # East (az=90) to the left, north (az=0) up.
    x = -r * math.sin(az)
    y = -r * math.cos(az)
    return x, y


def unproject(x, y):
    """Inverse of :func:`project` (without clipping).

    Returns (altitude, azimuth) in degrees.  Accurate to floating-point
    precision for points inside the unit circle.
    """
    r = math.hypot(x, y)
    alt = 90.0 - 2.0 * math.degrees(math.atan(r))
    az = math.degrees(math.atan2(-x, -y)) % 360.0
    return alt, az

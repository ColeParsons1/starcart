"""Simplified planetary ephemeris for starcart.

Mean Keplerian orbital elements (J2000 with linear rates per Julian
century) are propagated from epoch J2000.0, Kepler's equation is solved by
Newton iteration, and heliocentric ecliptic positions are differenced
against Earth's to give geocentric equatorial coordinates.

This is the classic "low-precision" method: positions are typically good
to a fraction of a degree for the naked-eye planets Mercury..Saturn, which
is ample for charts of this resolution.
"""

import math

__all__ = [
    "PLANETS",
    "heliocentric_ecliptic",
    "geocentric_equatorial",
    "planet_radec",
    "sun_radec",
    "sun_alt",
    "twilight",
]

# name: (a, e, i, L, varpi, Omega) at J2000 and rates per Julian century.
# Angles in degrees, semi-major axes in AU.
_ELEMENTS = {
    "Mercury": (
        (0.38709927, 0.20563593, 7.00497902, 252.25032350, 77.45779628, 48.33076593),
        (0.00000037, 0.00001906, -0.00594749, 149472.67411175, 0.16047689, -0.12534081),
    ),
    "Venus": (
        (0.72333566, 0.00677672, 3.39467605, 181.97909950, 131.60246718, 76.67984255),
        (0.00000390, -0.00004107, -0.00078890, 58517.81538729, 0.00268329, -0.27769418),
    ),
    "Earth": (
        (1.00000261, 0.01671123, -0.00001531, 100.46457166, 102.93768193, 0.0),
        (0.00000562, -0.00004392, -0.01294668, 35999.37244981, 0.32327364, 0.0),
    ),
    "Mars": (
        (1.52371034, 0.09339410, 1.84969142, -4.55343205, -23.94362959, 49.55953891),
        (0.00001847, 0.00007882, -0.00813131, 19140.30268499, 0.44441088, -0.29257343),
    ),
    "Jupiter": (
        (5.20288700, 0.04838624, 1.30439695, 34.39644051, 14.72847983, 100.47390909),
        (-0.00011607, -0.00013253, -0.00183714, 3034.74612775, 0.21252668, 0.20469106),
    ),
    "Saturn": (
        (9.53667594, 0.05386179, 2.48599187, 49.95424423, 92.59887831, 113.66242448),
        (-0.00125060, -0.00050991, 0.00193609, 1222.49362201, -0.41897216, -0.28867794),
    ),
}

PLANETS = ("Mercury", "Venus", "Mars", "Jupiter", "Saturn")

_J2000 = 2451545.0


def _kepler(m_rad, e):
    """Solve E - e*sin(E) = M by Newton iteration; returns eccentric anomaly."""
    ecc = m_rad + e * math.sin(m_rad)
    for _ in range(50):
        f = ecc - e * math.sin(ecc) - m_rad
        fp = 1.0 - e * math.cos(ecc)
        if fp == 0.0:
            break
        step = f / fp
        ecc -= step
        if abs(step) < 1e-12:
            break
    return ecc


# The JPL mean elements are referred to the mean ecliptic and equinox of
# J2000, so rotating them into the equatorial frame must use the J2000
# obliquity.  Using the obliquity of date mixed two frames (an error of
# ~23 arcsec in declination by 2050 and growing linearly); the result is
# precessed to date afterwards by the caller.
OBLIQUITY_J2000_DEG = 23.4392911


def heliocentric_ecliptic(name, jd):
    """Heliocentric ecliptic rectangular coordinates (AU) of a planet."""
    try:
        base, rate = _ELEMENTS[name]
    except KeyError:
        raise ValueError("unknown body: %r" % name)
    t = (jd - _J2000) / 36525.0
    a, e, inc, big_l, varpi, node = [b + r * t for b, r in zip(base, rate)]

    m = math.radians((big_l - varpi) % 360.0)
    ecc_anom = _kepler(m, e)

    # Position in the orbital plane, perihelion along x'.
    xp = a * (math.cos(ecc_anom) - e)
    yp = a * math.sqrt(max(1.0 - e * e, 0.0)) * math.sin(ecc_anom)

    inc_r = math.radians(inc)
    node_r = math.radians(node)
    peri_r = math.radians(varpi - node)  # argument of perihelion

    cw, sw = math.cos(peri_r), math.sin(peri_r)
    cn, sn = math.cos(node_r), math.sin(node_r)
    ci, si = math.cos(inc_r), math.sin(inc_r)

    x = (cw * cn - sw * sn * ci) * xp + (-sw * cn - cw * sn * ci) * yp
    y = (cw * sn + sw * cn * ci) * xp + (-sw * sn + cw * cn * ci) * yp
    z = (sw * si) * xp + (cw * si) * yp
    return x, y, z


def _ecliptic_to_equatorial(x, y, z, jd=None):
    """Rotate J2000 ecliptic coordinates to the J2000 equatorial frame.

    ``jd`` is accepted for call-site symmetry but does not change the
    rotation: both frames are fixed at J2000.
    """
    eps = math.radians(OBLIQUITY_J2000_DEG)
    xe = x
    ye = y * math.cos(eps) - z * math.sin(eps)
    ze = y * math.sin(eps) + z * math.cos(eps)
    return xe, ye, ze


def geocentric_equatorial(name, jd):
    """Geocentric equatorial rectangular coordinates (AU) of a planet."""
    x, y, z = heliocentric_ecliptic(name, jd)
    ex, ey, ez = heliocentric_ecliptic("Earth", jd)
    return _ecliptic_to_equatorial(x - ex, y - ey, z - ez, jd)


def planet_radec(name, jd):
    """Geocentric (RA, Dec, distance) of a planet; angles in degrees."""
    if name == "Earth":
        raise ValueError("Earth is the observing platform")
    x, y, z = geocentric_equatorial(name, jd)
    dist = math.sqrt(x * x + y * y + z * z)
    ra = math.degrees(math.atan2(y, x)) % 360.0
    dec = math.degrees(math.asin(z / dist)) if dist else 0.0
    return ra, dec, dist


def sun_radec(jd):
    """Geocentric (RA, Dec, distance) of the Sun."""
    ex, ey, ez = heliocentric_ecliptic("Earth", jd)
    x, y, z = _ecliptic_to_equatorial(-ex, -ey, -ez, jd)
    dist = math.sqrt(x * x + y * y + z * z)
    ra = math.degrees(math.atan2(y, x)) % 360.0
    dec = math.degrees(math.asin(z / dist)) if dist else 0.0
    return ra, dec, dist


def sun_alt(lat_deg, lon_deg, jd):
    """Approximate altitude of the Sun's centre (degrees)."""
    from .coords import observe

    ra, dec, _dist = sun_radec(jd)
    alt, _az, _ha = observe(ra, dec, lat_deg, lon_deg, jd)
    return alt


# (lowest geometric solar altitude, name, chart sky colour)
_TWILIGHT = (
    (-0.833, "day", "#3d6fa8"),  # upper limb on the refracted horizon
    (-6.0, "civil twilight", "#2b4677"),
    (-12.0, "nautical twilight", "#1a2a4f"),
    (-18.0, "astronomical twilight", "#121c3a"),
)
NIGHT_SKY = "#0c1228"


def twilight(sun_alt_deg):
    """Classify the sky from the Sun's geometric altitude.

    Returns ``(name, sky_colour)`` where the name is ``"day"``,
    ``"civil twilight"``, ``"nautical twilight"``, ``"astronomical
    twilight"`` or ``"night"`` using the standard -0.833/-6/-12/-18 degree
    limits (sunrise/sunset counts the Sun's upper limb and refraction).
    """
    for limit, name, colour in _TWILIGHT:
        if sun_alt_deg >= limit:
            return name, colour
    return "night", NIGHT_SKY

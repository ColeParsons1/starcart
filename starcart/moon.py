"""Low-precision lunar ephemeris for starcart.

The Moon's geocentric ecliptic longitude, latitude and horizontal
parallax come from the short trigonometric series printed in the
*Astronomical Almanac* ("low-precision formulae for the Moon"), good to
about 0.3 degrees in longitude, 0.2 degrees in latitude and 0.003 degrees
in parallax over several centuries around 2000.  Positions are referred
to the mean ecliptic and equinox of date.

Because the Moon is close, an observer on Earth's surface sees it up to
one degree lower than the geocentric direction (diurnal parallax);
:func:`topocentric_altitude` applies that correction.
"""

import math

from .coords import mean_obliquity_deg, sun_true_longitude_deg

__all__ = [
    "EARTH_RADIUS_KM",
    "moon_ecliptic",
    "moon_radec",
    "moon_phase",
    "topocentric_altitude",
]

EARTH_RADIUS_KM = 6378.14

_J2000 = 2451545.0


def _sin(deg):
    return math.sin(math.radians(deg))


def _cos(deg):
    return math.cos(math.radians(deg))


def moon_ecliptic(jd):
    """Geocentric (longitude, latitude, horizontal parallax) in degrees."""
    t = (jd - _J2000) / 36525.0
    lon = (218.32 + 481267.881 * t
           + 6.29 * _sin(135.0 + 477198.87 * t)
           - 1.27 * _sin(259.3 - 413335.36 * t)
           + 0.66 * _sin(235.7 + 890534.22 * t)
           + 0.21 * _sin(269.9 + 954397.74 * t)
           - 0.19 * _sin(357.5 + 35999.05 * t)
           - 0.11 * _sin(186.5 + 966404.03 * t))
    lat = (5.13 * _sin(93.3 + 483202.02 * t)
           + 0.28 * _sin(228.2 + 960400.89 * t)
           - 0.28 * _sin(318.3 + 6003.15 * t)
           - 0.17 * _sin(217.6 - 407332.21 * t))
    par = (0.9508
           + 0.0518 * _cos(135.0 + 477198.87 * t)
           + 0.0095 * _cos(259.3 - 413335.36 * t)
           + 0.0078 * _cos(235.7 + 890534.22 * t)
           + 0.0028 * _cos(269.9 + 954397.74 * t))
    return lon % 360.0, lat, par


def moon_radec(jd):
    """Geocentric (RA, Dec, distance km), mean equator and equinox of date."""
    lon, lat, par = moon_ecliptic(jd)
    eps = math.radians(mean_obliquity_deg(jd))
    lam, beta = math.radians(lon), math.radians(lat)
    x = math.cos(beta) * math.cos(lam)
    y = math.cos(beta) * math.sin(lam)
    z = math.sin(beta)
    ye = y * math.cos(eps) - z * math.sin(eps)
    ze = y * math.sin(eps) + z * math.cos(eps)
    ra = math.degrees(math.atan2(ye, x)) % 360.0
    dec = math.degrees(math.asin(max(-1.0, min(1.0, ze))))
    dist = EARTH_RADIUS_KM / math.sin(math.radians(par))
    return ra, dec, dist


def moon_phase(jd):
    """Return ``(illuminated_fraction, elongation_deg, waxing)``.

    The elongation is the Moon-Sun angle seen from Earth; the illuminated
    fraction uses the phase angle approximated as 180 - elongation, which
    is accurate to better than 0.3% because the Sun is ~400x farther away.
    """
    lon, lat, _ = moon_ecliptic(jd)
    sun = sun_true_longitude_deg(jd)
    cos_e = _cos(lat) * _cos(lon - sun)
    elong = math.degrees(math.acos(max(-1.0, min(1.0, cos_e))))
    fraction = (1.0 - math.cos(math.radians(elong))) / 2.0
    waxing = ((lon - sun) % 360.0) < 180.0
    return fraction, elong, waxing


def phase_name(fraction, waxing):
    """Common name of a lunar phase from fraction lit and waxing flag."""
    if fraction < 0.03:
        return "New Moon"
    if fraction > 0.97:
        return "Full Moon"
    if abs(fraction - 0.5) <= 0.03:
        return "First Quarter" if waxing else "Last Quarter"
    if fraction < 0.5:
        return "Waxing Crescent" if waxing else "Waning Crescent"
    return "Waxing Gibbous" if waxing else "Waning Gibbous"


def topocentric_altitude(geo_alt_deg, parallax_deg):
    """Correct a geocentric altitude for diurnal parallax.

    The observer sits one Earth radius (``sin(parallax)`` lunar distances)
    above the centre, so the Moon is lowered along its vertical circle by
    about ``parallax * cos(alt)``: close to one degree near the horizon,
    nothing at the zenith.  Rigorous for a spherical Earth.
    """
    alt = math.radians(geo_alt_deg)
    p = math.radians(parallax_deg)
    topo = math.atan2(math.sin(alt) - math.sin(p),
                      math.cos(alt))
    return math.degrees(topo)

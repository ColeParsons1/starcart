"""Time and coordinate transforms for starcart.

Conventions
----------
* Right ascension and declination are in degrees (J2000 equatorial).
* Longitude is positive east of Greenwich; latitude positive north.
* Azimuth is measured from north through east (N=0, E=90, S=180, W=270).
* Altitude is positive above the horizon.
* Hour angle is positive west of the meridian.
"""

import math
from datetime import timezone

__all__ = [
    "julian_date",
    "gmst_deg",
    "local_sidereal_time_deg",
    "hour_angle_deg",
    "alt_az",
    "ha_dec",
    "observe",
    "ra_from_ha",
    "precess_from_j2000",
    "refraction_deg",
    "mean_obliquity_deg",
    "nutation",
    "gast_deg",
    "nutate",
    "apparent_altitude",
]


def _to_utc(dt):
    """Normalise a datetime to naive UTC."""
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def julian_date(dt):
    """Julian Date for a datetime (aware datetimes are converted to UTC).

    >>> julian_date(datetime(2000, 1, 1, 12, 0, 0))
    2451545.0
    """
    dt = _to_utc(dt)
    a = (14 - dt.month) // 12
    y = dt.year + 4800 - a
    m = dt.month + 12 * a - 3
    jdn = (
        dt.day
        + (153 * m + 2) // 5
        + 365 * y
        + y // 4
        - y // 100
        + y // 400
        - 32045
    )
    frac = (
        dt.hour
        + dt.minute / 60.0
        + dt.second / 3600.0
        + dt.microsecond / 3.6e9
    ) / 24.0
    return jdn - 0.5 + frac


def gmst_deg(jd):
    """Greenwich mean sidereal time in degrees for a Julian Date."""
    d = jd - 2451545.0
    t = d / 36525.0
    gmst = (
        280.46061837
        + 360.98564736629 * d
        + 0.000387933 * t * t
        - (t ** 3) / 38710000.0
    )
    return gmst % 360.0


def local_sidereal_time_deg(jd, lon_deg):
    """Local mean sidereal time in degrees (longitude east-positive)."""
    return (gmst_deg(jd) + lon_deg) % 360.0


def hour_angle_deg(ra_deg, lst_deg):
    """Hour angle (positive west) of an object with the given RA and LST."""
    return (lst_deg - ra_deg) % 360.0


def _clamp(x, lo=-1.0, hi=1.0):
    return lo if x < lo else (hi if x > hi else x)


def alt_az(ra_deg, dec_deg, lat_deg, lst_deg):
    """Equatorial to horizontal coordinates.

    Given right ascension and declination (degrees), observer latitude and
    the local sidereal time (degrees), return (altitude, azimuth) in
    degrees with azimuth measured north through east.
    """
    h = math.radians(hour_angle_deg(ra_deg, lst_deg))
    dec = math.radians(dec_deg)
    lat = math.radians(lat_deg)
    sin_alt = (
        math.sin(dec) * math.sin(lat)
        + math.cos(dec) * math.cos(lat) * math.cos(h)
    )
    alt = math.degrees(math.asin(_clamp(sin_alt)))
    # East and north components of the unit vector toward the object.
    east = -math.cos(dec) * math.sin(h)
    north = (
        math.cos(lat) * math.sin(dec)
        - math.sin(lat) * math.cos(dec) * math.cos(h)
    )
    az = math.degrees(math.atan2(east, north)) % 360.0
    return alt, az


def ha_dec(alt_deg, az_deg, lat_deg):
    """Horizontal to equatorial coordinates (hour angle and declination).

    The inverse of :func:`alt_az`: given altitude, azimuth (degrees from
    north through east) and observer latitude, return (hour_angle, dec)
    in degrees, hour angle positive west of the meridian.
    """
    alt = math.radians(alt_deg)
    az = math.radians(az_deg)
    lat = math.radians(lat_deg)
    sin_dec = (
        math.sin(alt) * math.sin(lat)
        + math.cos(alt) * math.cos(lat) * math.cos(az)
    )
    dec = math.degrees(math.asin(_clamp(sin_dec)))
    east = math.cos(alt) * math.sin(az)
    along_meridian = (
        math.sin(alt) * math.cos(lat)
        - math.cos(alt) * math.cos(az) * math.sin(lat)
    )
    ha = math.degrees(math.atan2(-east, along_meridian)) % 360.0
    return ha, dec


def precess_from_j2000(ra_deg, dec_deg, jd):
    """Precess J2000.0 equatorial coordinates to the mean equinox of ``jd``.

    Uses the IAU 1976 (Lieske) precession angles zeta, z and theta, which
    are accurate to well under an arcsecond for centuries around J2000.
    Over 2000 -> 2026 the shift is about 0.36 degrees in longitude, enough
    to matter for alt-az pointing near the pole.
    """
    t = (jd - 2451545.0) / 36525.0
    arcsec = math.pi / (180.0 * 3600.0)
    zeta = (2306.2181 * t + 0.30188 * t * t + 0.017998 * t ** 3) * arcsec
    z = (2306.2181 * t + 1.09468 * t * t + 0.018203 * t ** 3) * arcsec
    theta = (2004.3109 * t - 0.42665 * t * t - 0.041833 * t ** 3) * arcsec
    ra = math.radians(ra_deg)
    dec = math.radians(dec_deg)
    a = math.cos(dec) * math.sin(ra + zeta)
    b = (math.cos(theta) * math.cos(dec) * math.cos(ra + zeta)
         - math.sin(theta) * math.sin(dec))
    c = (math.sin(theta) * math.cos(dec) * math.cos(ra + zeta)
         + math.cos(theta) * math.sin(dec))
    ra_out = (math.degrees(math.atan2(a, b) + z)) % 360.0
    dec_out = math.degrees(math.asin(_clamp(c)))
    return ra_out, dec_out


def ra_from_ha(ha_deg, lst_deg):
    """Right ascension (degrees) from hour angle and local sidereal time."""
    return (lst_deg - ha_deg) % 360.0


def observe(ra_deg, dec_deg, lat_deg, lon_deg, jd):
    """Convenience wrapper: full alt-az for an object at a time and place.

    Returns (altitude, azimuth, hour_angle) in degrees.
    """
    lst = local_sidereal_time_deg(jd, lon_deg)
    alt, az = alt_az(ra_deg, dec_deg, lat_deg, lst)
    ha = hour_angle_deg(ra_deg, lst)
    return alt, az, ha



def refraction_deg(true_alt_deg, pressure_mbar=1010.0, temp_c=10.0):
    """Atmospheric refraction (degrees) for a geometric (airless) altitude.

    Saemundsson's formula (Sky & Telescope, 1986), scaled for pressure and
    temperature as in Meeus, *Astronomical Algorithms*, ch. 16:

        R = 1.02' / tan(h + 10.3 / (h + 5.11))

    It lifts an object on the true horizon by about 29 arcmin and one at
    45 degrees by about 1 arcmin.  Below -1.5 degrees (well under the
    apparent horizon) the formula is meaningless and 0 is returned.
    """
    h = true_alt_deg
    if h < -1.5:
        return 0.0
    r_arcmin = 1.02 / math.tan(math.radians(h + 10.3 / (h + 5.11)))
    if h > 89.9:
        r_arcmin = max(r_arcmin, 0.0)
    r_arcmin *= (pressure_mbar / 1010.0) * (283.0 / (273.0 + temp_c))
    return r_arcmin / 60.0


def apparent_altitude(true_alt_deg, pressure_mbar=1010.0, temp_c=10.0):
    """Altitude as seen through the atmosphere (geometric + refraction)."""
    return true_alt_deg + refraction_deg(true_alt_deg, pressure_mbar, temp_c)


def mean_obliquity_deg(jd):
    """Mean obliquity of the ecliptic of date (IAU 1980, Meeus eq. 22.2)."""
    t = (jd - 2451545.0) / 36525.0
    arcsec = 21.448 - 46.8150 * t - 0.00059 * t * t + 0.001813 * t ** 3
    return 23.0 + 26.0 / 60.0 + arcsec / 3600.0


def nutation(jd):
    """Nutation in longitude and obliquity, (dpsi, deps) in arcseconds.

    The four leading terms of the IAU 1980 series (Meeus ch. 22), accurate
    to about 0.5 arcsec in longitude and 0.1 arcsec in obliquity; the full
    effect reaches about 17 and 9 arcsec respectively.
    """
    t = (jd - 2451545.0) / 36525.0
    omega = math.radians(125.04452 - 1934.136261 * t)
    l_sun = math.radians(280.4665 + 36000.7698 * t)
    l_moon = math.radians(218.3165 + 481267.8813 * t)
    dpsi = (-17.20 * math.sin(omega) - 1.32 * math.sin(2 * l_sun)
            - 0.23 * math.sin(2 * l_moon) + 0.21 * math.sin(2 * omega))
    deps = (9.20 * math.cos(omega) + 0.57 * math.cos(2 * l_sun)
            + 0.10 * math.cos(2 * l_moon) - 0.09 * math.cos(2 * omega))
    return dpsi, deps


def gast_deg(jd):
    """Greenwich apparent sidereal time: GMST plus the equation of equinoxes."""
    dpsi, deps = nutation(jd)
    eps = math.radians(mean_obliquity_deg(jd) + deps / 3600.0)
    return (gmst_deg(jd) + dpsi * math.cos(eps) / 3600.0) % 360.0


def nutate(ra_deg, dec_deg, jd):
    """Mean equator/equinox of date -> true equator/equinox of date.

    Rotates through the ecliptic by the nutation in longitude and obliquity
    (rigorous rotation, not the first-order series).
    """
    dpsi, deps = nutation(jd)
    eps0 = math.radians(mean_obliquity_deg(jd))
    eps = eps0 + math.radians(deps / 3600.0)
    dpsi = math.radians(dpsi / 3600.0)
    ra, dec = math.radians(ra_deg), math.radians(dec_deg)
    x = math.cos(dec) * math.cos(ra)
    y = math.cos(dec) * math.sin(ra)
    z = math.sin(dec)
    # Equatorial (mean) -> ecliptic of date.
    y1 = y * math.cos(eps0) + z * math.sin(eps0)
    z1 = -y * math.sin(eps0) + z * math.cos(eps0)
    # Shift the equinox along the ecliptic by dpsi.
    x2 = x * math.cos(dpsi) - y1 * math.sin(dpsi)
    y2 = x * math.sin(dpsi) + y1 * math.cos(dpsi)
    # Ecliptic -> true equator.
    y3 = y2 * math.cos(eps) - z1 * math.sin(eps)
    z3 = y2 * math.sin(eps) + z1 * math.cos(eps)
    return (math.degrees(math.atan2(y3, x2)) % 360.0,
            math.degrees(math.asin(_clamp(z3))))


ABERRATION_CONSTANT_ARCSEC = 20.49552


def sun_true_longitude_deg(jd):
    """Geometric true longitude of the Sun, mean equinox of date (Meeus 25)."""
    t = (jd - 2451545.0) / 36525.0
    l0 = 280.46646 + 36000.76983 * t + 0.0003032 * t * t
    m = math.radians(357.52911 + 35999.05029 * t - 0.0001537 * t * t)
    c = ((1.914602 - 0.004817 * t - 0.000014 * t * t) * math.sin(m)
         + (0.019993 - 0.000101 * t) * math.sin(2 * m)
         + 0.000289 * math.sin(3 * m))
    return (l0 + c) % 360.0


def aberration(ra_deg, dec_deg, jd):
    """Annual aberration (dra, ddec) in arcseconds (Meeus eq. 23.3).

    Includes the e-terms from the eccentricity of Earth's orbit.  The
    displacement is at most about 20.5 arcsec, toward the point on the
    ecliptic 90 degrees behind the Sun (the direction of Earth's motion).
    ``dra`` is the change in right ascension itself, not on the sky.
    """
    t = (jd - 2451545.0) / 36525.0
    k = ABERRATION_CONSTANT_ARCSEC
    e = 0.016708634 - 0.000042037 * t - 0.0000001267 * t * t
    pi_ = math.radians(102.93735 + 1.71946 * t + 0.00046 * t * t)
    sun = math.radians(sun_true_longitude_deg(jd))
    eps = math.radians(mean_obliquity_deg(jd))
    a, d = math.radians(ra_deg), math.radians(dec_deg)
    cd = math.cos(d)
    if abs(cd) < 1e-12:
        return 0.0, 0.0
    dra = (-k * (math.cos(a) * math.cos(sun) * math.cos(eps)
                 + math.sin(a) * math.sin(sun)) / cd
           + e * k * (math.cos(a) * math.cos(pi_) * math.cos(eps)
                      + math.sin(a) * math.sin(pi_)) / cd)
    tail = math.tan(eps) * cd - math.sin(a) * math.sin(d)
    ddec = (-k * (math.cos(sun) * math.cos(eps) * tail
                  + math.cos(a) * math.sin(d) * math.sin(sun))
            + e * k * (math.cos(pi_) * math.cos(eps) * tail
                       + math.cos(a) * math.sin(d) * math.sin(pi_)))
    return dra, ddec


def apparent_place(ra_deg, dec_deg, jd):
    """J2000 mean place -> apparent place of date.

    Applies precession, nutation and annual aberration (no proper motion,
    which the catalog does not carry).  The result is what a telescope
    pointed with apparent sidereal time (:func:`gast_deg`) sees.
    """
    ra, dec = precess_from_j2000(ra_deg, dec_deg, jd)
    ra, dec = nutate(ra, dec, jd)
    dra, ddec = aberration(ra, dec, jd)
    return (ra + dra / 3600.0) % 360.0, _clamp(dec + ddec / 3600.0, -90.0, 90.0)

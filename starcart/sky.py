"""Where is it?  Apparent topocentric positions of any named body.

One entry point, :func:`locate`, resolves a catalog star, a planet, the
Sun or the Moon by name and runs it through the same reduction the chart
uses: J2000 -> apparent place (precession, nutation, aberration), apparent
sidereal time, alt-az, diurnal parallax for the Moon and, optionally,
atmospheric refraction.
"""

import difflib

from . import catalog, coords, moon, planets

__all__ = ["resolve", "locate", "BODIES"]

BODIES = ("Sun", "Moon") + planets.PLANETS


def resolve(name):
    """Canonical name and kind (``"star"``/``"planet"``/``"sun"``/``"moon"``).

    Matching is case-insensitive.  Raises ``KeyError`` with suggestions
    when nothing matches.
    """
    key = name.strip().lower()
    for body in BODIES:
        if body.lower() == key:
            kind = body.lower() if body in ("Sun", "Moon") else "planet"
            return body, kind
    for star in catalog.STARS:
        if star.name.lower() == key:
            return star.name, "star"
    names = list(BODIES) + [s.name for s in catalog.STARS]
    lowered = {n.lower(): n for n in names}
    hints = [lowered[h] for h in
             difflib.get_close_matches(key, list(lowered), n=3, cutoff=0.6)]
    msg = "unknown object %r" % name
    if hints:
        msg += " (did you mean: %s?)" % ", ".join(hints)
    raise KeyError(msg)


def locate(name, lat, lon, jd, refraction=True):
    """Apparent position of a named body for an observer at a Julian Date.

    Returns a dict with ``name``, ``kind``, ``alt``, ``az`` (degrees,
    azimuth from north through east), ``ra``/``dec`` (apparent, equator
    and equinox of date), ``ha`` (hour angle, degrees west) and, for solar
    system bodies, ``dist`` (AU, or km for the Moon).
    """
    canon, kind = resolve(name)
    last = (coords.gast_deg(jd) + lon) % 360.0
    out = {"name": canon, "kind": kind}
    if kind == "moon":
        ra, dec, dist = moon.moon_radec(jd)
        ra, dec = coords.nutate(ra, dec, jd)
        alt, az = coords.alt_az(ra, dec, lat, last)
        alt = moon.topocentric_altitude(alt, moon.moon_ecliptic(jd)[2])
        out["dist"] = dist
    else:
        if kind == "star":
            star = catalog.get_star(canon)
            ra0, dec0 = star.ra_deg, star.dec_deg
            out["mag"] = star.mag
        elif kind == "sun":
            ra0, dec0, out["dist"] = planets.sun_radec(jd)
        else:
            ra0, dec0, out["dist"] = planets.planet_radec(canon, jd)
        ra, dec = coords.apparent_place(ra0, dec0, jd)
        alt, az = coords.alt_az(ra, dec, lat, last)
    if refraction:
        alt = coords.apparent_altitude(alt)
    out.update(alt=alt, az=az, ra=ra, dec=dec,
               ha=coords.hour_angle_deg(ra, last))
    return out

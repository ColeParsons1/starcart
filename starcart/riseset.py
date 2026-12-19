"""Rise, transit and set times for any body :mod:`starcart.sky` can locate.

Altitudes are sampled every 10 minutes over a 24-hour window and each
horizon crossing or meridian passage is refined by bisection to about a
second.  Standard altitudes follow the almanac convention: -0.5667 deg
(refraction) for stars and planets, -0.8333 deg (refraction plus the
semidiameter) for the Sun and for the Moon's topocentric centre.
"""

from datetime import timedelta

from . import coords, sky

__all__ = ["STANDARD_ALTITUDE", "events"]

STANDARD_ALTITUDE = {"star": -0.5667, "planet": -0.5667,
                     "sun": -0.8333, "moon": -0.8333}

_STEP_DAYS = 10.0 / 1440.0
_TOL_DAYS = 1.0 / 86400.0


def _bisect(f, a, b):
    fa = f(a)
    while b - a > _TOL_DAYS:
        mid = 0.5 * (a + b)
        fm = f(mid)
        if (fm >= 0.0) == (fa >= 0.0):
            a, fa = mid, fm
        else:
            b = mid
    return 0.5 * (a + b)


def events(name, lat, lon, start_utc, hours=24.0):
    """Rise/transit/set events of ``name`` in ``[start_utc, +hours)``.

    Returns ``(canonical_name, list)`` where each item is a dict with
    ``event`` (``"rise"``, ``"transit"`` or ``"set"``), ``utc`` (naive
    datetime) and geometric ``alt``/``az`` at that moment.  A body that
    never crosses the standard altitude yields only transits; use
    :func:`describe` to tell circumpolar from never-rising.
    """
    canon, kind = sky.resolve(name)
    h0 = STANDARD_ALTITUDE[kind]
    jd0 = coords.julian_date(start_utc)

    def alt(jd):
        return sky.locate(canon, lat, lon, jd, refraction=False)["alt"] - h0

    def ha_signed(jd):
        ha = sky.locate(canon, lat, lon, jd, refraction=False)["ha"]
        return (ha + 180.0) % 360.0 - 180.0

    out = []
    n = int(round(hours * 60 / 10.0))
    prev_jd, prev_alt, prev_ha = jd0, alt(jd0), ha_signed(jd0)
    for k in range(1, n + 1):
        jd = jd0 + k * _STEP_DAYS
        a, h = alt(jd), ha_signed(jd)
        if (prev_alt < 0.0) != (a < 0.0):
            t = _bisect(alt, prev_jd, jd)
            out.append(("rise" if a >= 0.0 else "set", t))
        if prev_ha < 0.0 <= h and h - prev_ha < 90.0:
            out.append(("transit", _bisect(ha_signed, prev_jd, jd)))
        prev_jd, prev_alt, prev_ha = jd, a, h
    result = []
    for ev, t in sorted(out, key=lambda item: item[1]):
        p = sky.locate(canon, lat, lon, t, refraction=False)
        utc = start_utc + timedelta(days=t - jd0)
        utc = (utc + timedelta(microseconds=500000)).replace(microsecond=0)
        result.append({"event": ev, "utc": utc, "alt": p["alt"], "az": p["az"]})
    return canon, result


def describe(name, lat, lon, start_utc, hours=24.0):
    """Like :func:`events`, plus a status string for bodies with no rise/set."""
    canon, evs = events(name, lat, lon, start_utc, hours)
    status = None
    if not any(e["event"] in ("rise", "set") for e in evs):
        kind = sky.resolve(canon)[1]
        a = sky.locate(canon, lat, lon, coords.julian_date(start_utc),
                       refraction=False)["alt"]
        status = ("always above the horizon"
                  if a >= STANDARD_ALTITUDE[kind] else "never rises")
    return canon, evs, status

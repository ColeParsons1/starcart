"""Command-line interface for starcart."""

import argparse
import math
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:  # pragma: no cover - Python < 3.9
    ZoneInfo = None

from . import chart as chart_mod
from . import coords, riseset, sky, timelapse

__all__ = ["main"]

_WHEN_FORMATS = (
    "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d",
)


def parse_when(text):
    """Parse a local date/time string; returns a naive datetime or None."""
    for fmt in _WHEN_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


DEFAULT_TZ_HOURS = -5.0


def local_to_utc(local, tz_hours=None, tz_name=None):
    """Convert a naive local datetime to naive UTC.

    ``tz_name`` is an IANA zone such as ``America/New_York`` and follows
    daylight-saving rules for that date; otherwise ``tz_hours`` is a fixed
    offset from UTC (default -5, US Eastern standard time).  Raises
    ``ValueError`` for an unknown zone name.
    """
    if tz_name:
        if ZoneInfo is None:
            raise ValueError("named time zones need Python 3.9+ (zoneinfo)")
        try:
            zone = ZoneInfo(tz_name)
        except (ZoneInfoNotFoundError, ValueError):
            raise ValueError("unknown time zone %r" % tz_name)
        aware = local.replace(tzinfo=zone)
        return aware.astimezone(timezone.utc).replace(tzinfo=None)
    if tz_hours is None:
        tz_hours = DEFAULT_TZ_HOURS
    return local - timedelta(hours=tz_hours)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="starcart",
        description="Render all-sky star charts as self-contained HTML pages.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    observer = argparse.ArgumentParser(add_help=False)
    observer.add_argument("--lat", type=float, required=True,
                          help="observer latitude in degrees (north positive)")
    observer.add_argument("--lon", type=float, required=True,
                          help="observer longitude in degrees (east positive)")
    observer.add_argument("--when", default=None,
                          help="local date and time, e.g. \"2026-12-18 21:00\" "
                               "(defaults to the current instant)")
    observer.add_argument("--tz", default=None, metavar="ZONE",
                          help="IANA time zone for --when, e.g. America/New_York "
                               "or Europe/London; applies daylight saving time "
                               "for the date. Overrides --tz-hours.")
    observer.add_argument("--tz-hours", type=float, default=None,
                          help="offset of --when from UTC in hours; the default "
                               "of -5 is US Eastern standard time (e.g. Charlotte "
                               "NC in December). Use 0 for UTC, -8 for US "
                               "Pacific, +1 for Central Europe, etc.")
    observer.add_argument("--no-refraction", action="store_true",
                          help="use geometric altitudes instead of the refracted "
                               "positions seen through the atmosphere")

    c = sub.add_parser("chart", parents=[observer],
                       help="render an all-sky chart for a time and place")
    c.add_argument("--out", default="sky.html",
                   help="output file: an HTML page, or a bare SVG image when "
                        "the name ends in .svg")
    c.add_argument("--json", default=None, metavar="FILE",
                   help="also write the visible stars, planets and Moon with "
                        "their alt/az as JSON")
    c.add_argument("--size", type=int, default=820, help="chart size in pixels")
    c.add_argument("--label-mag", type=float, default=1.6,
                   help="label stars brighter than this magnitude")
    c.add_argument("--mag-limit", type=float, default=None,
                   help="hide stars fainter than this magnitude (e.g. 2.0 "
                        "for a light-polluted city sky)")
    c.add_argument("--title", default=None, help="HTML page title")
    c.add_argument("--no-figures", action="store_true",
                   help="omit constellation stick figures")
    c.add_argument("--no-guides", action="store_true",
                   help="omit the ecliptic and celestial equator lines")

    w = sub.add_parser("where", parents=[observer],
                       help="print where a star, planet, the Sun or the Moon is")
    w.add_argument("objects", nargs="+", metavar="NAME",
                   help="catalog star, planet, Sun or Moon (case-insensitive)")

    a = sub.add_parser("animate", parents=[observer],
                       help="time-lapse page of charts stepping through time")
    a.add_argument("--frames", type=int, default=24, help="number of charts (2-200)")
    a.add_argument("--step", type=float, default=30.0,
                   help="minutes between frames")
    a.add_argument("--size", type=int, default=640, help="chart size in pixels")
    a.add_argument("--label-mag", type=float, default=1.6,
                   help="label stars brighter than this magnitude")
    a.add_argument("--title", default=None, help="HTML page title")
    a.add_argument("--out", default="timelapse.html", help="output HTML file")

    r = sub.add_parser("riseset", parents=[observer],
                       help="rise, transit and set times over one local day")
    r.add_argument("objects", nargs="+", metavar="NAME",
                   help="catalog star, planet, Sun or Moon (case-insensitive)")
    return parser


def validate_chart_args(parser, args):
    """Reject observer and rendering options that would give a bogus chart."""
    for name in ("lat", "lon", "tz_hours", "label_mag", "mag_limit"):
        value = getattr(args, name, None)
        if value is not None and not math.isfinite(value):
            parser.error("--%s must be a finite number" % name.replace("_", "-"))
    if not -90.0 <= args.lat <= 90.0:
        parser.error("--lat must be between -90 and 90 degrees (got %g)" % args.lat)
    if not -180.0 <= args.lon <= 360.0:
        parser.error("--lon must be between -180 and 360 degrees (got %g)" % args.lon)
    if args.tz_hours is not None and not -14.0 <= args.tz_hours <= 14.0:
        parser.error("--tz-hours must be between -14 and +14 (got %g)" % args.tz_hours)
    if hasattr(args, "size") and not 320 <= args.size <= 8000:
        parser.error("--size must be between 320 and 8000 pixels (got %d)" % args.size)


def observation_utc(args):
    """The observing instant (naive UTC) from --when/--tz/--tz-hours."""
    if args.when is not None:
        local = parse_when(args.when)
        if local is None:
            raise SystemExit(
                "could not parse --when %r; use e.g. \"2026-12-18 21:00\"" % args.when
            )
        try:
            utc = local_to_utc(local, args.tz_hours, args.tz)
        except ValueError as exc:
            raise SystemExit("--tz: %s" % exc)
    else:
        utc = datetime.utcnow().replace(microsecond=0)
    return utc


def _compass(az):
    names = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return names[int(((az % 360.0) + 22.5) // 45.0) % 8]


def _cmd_where(args):
    utc = observation_utc(args)
    jd = coords.julian_date(utc)
    print("observing %s UTC from %.4f, %.4f%s"
          % (utc, args.lat, args.lon,
             "" if not args.no_refraction else " (geometric altitudes)"))
    found = []
    for name in args.objects:
        try:
            found.append(sky.locate(name, args.lat, args.lon, jd,
                                    refraction=not args.no_refraction))
        except KeyError as exc:
            raise SystemExit(exc.args[0])
    width = max(12, max(len(p["name"]) for p in found))
    for p in found:
        ra_h = p["ra"] / 15.0
        dec = abs(p["dec"])
        extra = ""
        if "mag" in p:
            extra = "  mag %.2f" % p["mag"]
        elif p["kind"] == "moon":
            extra = "  %.0f km" % p["dist"]
        elif "dist" in p:
            extra = "  %.3f AU" % p["dist"]
        print("  %-*s alt %+6.2f  az %6.2f %-2s  RA %02dh%04.1fm  Dec %s%02d\u00b0%04.1f'%s%s"
              % (width, p["name"], p["alt"], p["az"], _compass(p["az"]),
                 int(ra_h), (ra_h % 1.0) * 60.0,
                 "-" if p["dec"] < 0 else "+", int(dec), (dec % 1.0) * 60.0,
                 extra, "" if p["alt"] >= 0.0 else "  (below horizon)"))


def _cmd_animate(args):
    utc = observation_utc(args)
    if not 2 <= args.frames <= 200:
        raise SystemExit("--frames must be between 2 and 200")
    if not args.step > 0:
        raise SystemExit("--step must be positive")
    local = parse_when(args.when) if args.when else None
    offset = (local - utc).total_seconds() / 3600.0 if local else 0.0
    page, infos = timelapse.render_timelapse_html(
        args.lat, args.lon, utc, frames=args.frames, step_minutes=args.step,
        size=args.size, tz_offset_hours=offset, title=args.title,
        label_mag=args.label_mag, refraction=not args.no_refraction)
    try:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(page)
    except OSError as exc:
        raise SystemExit("cannot write %s: %s" % (args.out, exc.strerror))
    print("%d frames from %s UTC, %g min apart; sun %+.1f -> %+.1f deg"
          % (len(infos), utc, args.step, infos[0]["sun_alt"], infos[-1]["sun_alt"]))
    print("wrote %s (%d KB)" % (args.out, len(page.encode("utf-8")) // 1024))


def _cmd_riseset(args):
    """Events from local midnight of --when's date for 24 hours."""
    if args.when is not None:
        local = parse_when(args.when)
        if local is None:
            raise SystemExit(
                "could not parse --when %r; use e.g. \"2026-12-18\"" % args.when)
    else:
        now = datetime.utcnow()
        # local = utc + offset, and local_to_utc(x) = x - offset.
        local = now - (local_to_utc(now, args.tz_hours, args.tz) - now)
    midnight = local.replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        start = local_to_utc(midnight, args.tz_hours, args.tz)
    except ValueError as exc:
        raise SystemExit("--tz: %s" % exc)
    offset = midnight - start  # local = utc + offset (fixed for the day)
    print("%s local day from %.4f, %.4f (times are local, UTC%+.1f h)"
          % (midnight.date(), args.lat, args.lon, offset.total_seconds() / 3600.0))
    rows = []
    for name in args.objects:
        try:
            rows.append(riseset.describe(name, args.lat, args.lon, start))
        except KeyError as exc:
            raise SystemExit(exc.args[0])
    width = max(12, max(len(row[0]) for row in rows))
    for canon, evs, status in rows:
        parts = []
        for e in evs:
            t = (e["utc"] + offset).strftime("%H:%M")
            if e["event"] == "transit":
                parts.append("transit %s (alt %.1f)" % (t, e["alt"]))
            else:
                parts.append("%s %s (az %.0f %s)" % (e["event"], t, e["az"],
                                                    _compass(e["az"])))
        if status:
            parts.append(status)
        print("  %-*s %s" % (width, canon, "   ".join(parts)))


def _cmd_chart(args):
    utc = observation_utc(args)
    title = args.title or "Starcart sky chart"
    options = dict(size=args.size, label_mag=args.label_mag,
                   figures=not args.no_figures,
                   refraction=not args.no_refraction,
                   guides=not args.no_guides, mag_limit=args.mag_limit)
    if args.out.lower().endswith(".svg"):
        svg, info = chart_mod.render_chart_svg(args.lat, args.lon, utc, **options)
        text = chart_mod.standalone_svg(svg)
    else:
        text, info = chart_mod.render_chart_html(args.lat, args.lon, utc,
                                                 title=title, **options)
    try:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    except OSError as exc:
        raise SystemExit("cannot write %s: %s" % (args.out, exc.strerror))
    if args.json:
        try:
            with open(args.json, "w", encoding="utf-8") as fh:
                fh.write(chart_mod.chart_json(args.lat, args.lon, info))
        except OSError as exc:
            raise SystemExit("cannot write %s: %s" % (args.json, exc.strerror))
    print("observing %s UTC (JD %.4f, LST %.2f deg)" % (utc, info["julian_date"], info["lst_deg"]))
    print("sun altitude: %+.1f deg (%s)" % (info["sun_alt"], info["twilight"]))
    print("%d stars, %d planets and %d constellation segments above the "
          "horizon" % (info["stars_drawn"], info["planets_drawn"],
                       info["segments_drawn"]))
    for p in info["planets"]:
        print("  %-8s alt %5.1f  az %5.1f" % (p["name"], p["alt"], p["az"]))
    m = info["moon"]
    print("  %-8s alt %5.1f  az %5.1f  (%s, %d%% lit)%s"
          % ("Moon", m["alt"], m["az"], m["phase"], round(m["fraction"] * 100),
             "" if m["visible"] else " below horizon"))
    print("wrote %s" % args.out)
    if args.json:
        print("wrote %s" % args.json)


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    validate_chart_args(parser, args)
    if args.command == "chart":
        _cmd_chart(args)
    elif args.command == "where":
        _cmd_where(args)
    elif args.command == "animate":
        _cmd_animate(args)
    elif args.command == "riseset":
        _cmd_riseset(args)


if __name__ == "__main__":
    main()

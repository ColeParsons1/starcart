"""Command-line interface for starcart."""

import argparse
import math
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:  # pragma: no cover - Python < 3.9
    ZoneInfo = None

from . import chart as chart_mod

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

    c = sub.add_parser("chart", help="render an all-sky chart for a time and place")
    c.add_argument("--lat", type=float, required=True,
                   help="observer latitude in degrees (north positive)")
    c.add_argument("--lon", type=float, required=True,
                   help="observer longitude in degrees (east positive)")
    c.add_argument("--when", default=None,
                   help="local date and time, e.g. \"2026-12-18 21:00\" "
                        "(defaults to the current instant)")
    c.add_argument("--tz", default=None, metavar="ZONE",
                   help="IANA time zone for --when, e.g. America/New_York or "
                        "Europe/London; applies daylight saving time for the "
                        "date. Overrides --tz-hours.")
    c.add_argument("--tz-hours", type=float, default=None,
                   help="offset of --when from UTC in hours; the default of -5 "
                        "is US Eastern standard time (e.g. Charlotte NC in "
                        "December). Use 0 for UTC, -8 for US Pacific, +1 for "
                        "Central Europe, etc.")
    c.add_argument("--out", default="sky.html", help="output HTML file")
    c.add_argument("--size", type=int, default=820, help="chart size in pixels")
    c.add_argument("--label-mag", type=float, default=1.6,
                   help="label stars brighter than this magnitude")
    c.add_argument("--title", default=None, help="HTML page title")
    c.add_argument("--no-figures", action="store_true",
                   help="omit constellation stick figures")
    c.add_argument("--no-guides", action="store_true",
                   help="omit the ecliptic and celestial equator lines")
    c.add_argument("--no-refraction", action="store_true",
                   help="plot geometric altitudes instead of the refracted "
                        "positions seen through the atmosphere")
    return parser


def validate_chart_args(parser, args):
    """Reject observer and rendering options that would give a bogus chart."""
    for name in ("lat", "lon", "tz_hours", "label_mag"):
        value = getattr(args, name)
        if value is not None and not math.isfinite(value):
            parser.error("--%s must be a finite number" % name.replace("_", "-"))
    if not -90.0 <= args.lat <= 90.0:
        parser.error("--lat must be between -90 and 90 degrees (got %g)" % args.lat)
    if not -180.0 <= args.lon <= 360.0:
        parser.error("--lon must be between -180 and 360 degrees (got %g)" % args.lon)
    if args.tz_hours is not None and not -14.0 <= args.tz_hours <= 14.0:
        parser.error("--tz-hours must be between -14 and +14 (got %g)" % args.tz_hours)
    if not 320 <= args.size <= 8000:
        parser.error("--size must be between 320 and 8000 pixels (got %d)" % args.size)


def _cmd_chart(args):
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

    title = args.title or "Starcart sky chart"
    html, info = chart_mod.render_chart_html(
        args.lat, args.lon, utc, size=args.size, label_mag=args.label_mag,
        title=title, figures=not args.no_figures,
        refraction=not args.no_refraction, guides=not args.no_guides,
    )
    try:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(html)
    except OSError as exc:
        raise SystemExit("cannot write %s: %s" % (args.out, exc.strerror))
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


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "chart":
        validate_chart_args(parser, args)
        _cmd_chart(args)


if __name__ == "__main__":
    main()

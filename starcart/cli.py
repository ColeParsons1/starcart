"""Command-line interface for starcart."""

import argparse
import math
from datetime import datetime, timedelta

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
    c.add_argument("--tz-hours", type=float, default=-5.0,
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
    return parser


def validate_chart_args(parser, args):
    """Reject observer and rendering options that would give a bogus chart."""
    for name in ("lat", "lon", "tz_hours", "label_mag"):
        if not math.isfinite(getattr(args, name)):
            parser.error("--%s must be a finite number" % name.replace("_", "-"))
    if not -90.0 <= args.lat <= 90.0:
        parser.error("--lat must be between -90 and 90 degrees (got %g)" % args.lat)
    if not -180.0 <= args.lon <= 360.0:
        parser.error("--lon must be between -180 and 360 degrees (got %g)" % args.lon)
    if not -14.0 <= args.tz_hours <= 14.0:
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
        utc = local - timedelta(hours=args.tz_hours)
    else:
        utc = datetime.utcnow().replace(microsecond=0)

    title = args.title or "Starcart sky chart"
    html, info = chart_mod.render_chart_html(
        args.lat, args.lon, utc, size=args.size, label_mag=args.label_mag,
        title=title, figures=not args.no_figures,
    )
    try:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(html)
    except OSError as exc:
        raise SystemExit("cannot write %s: %s" % (args.out, exc.strerror))
    print("observing %s UTC (JD %.4f, LST %.2f deg)" % (utc, info["julian_date"], info["lst_deg"]))
    print("sun altitude: %+.1f deg" % info["sun_alt"])
    print("%d stars, %d planets and %d constellation segments above the "
          "horizon" % (info["stars_drawn"], info["planets_drawn"],
                       info["segments_drawn"]))
    for p in info["planets"]:
        print("  %-8s alt %5.1f  az %5.1f" % (p["name"], p["alt"], p["az"]))
    print("wrote %s" % args.out)


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "chart":
        validate_chart_args(parser, args)
        _cmd_chart(args)


if __name__ == "__main__":
    main()

"""Command-line interface for starcart."""

import argparse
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
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(html)
    print("observing %s UTC (JD %.4f, LST %.2f deg)" % (utc, info["julian_date"], info["lst_deg"]))
    print("sun altitude: %+.1f deg" % info["sun_alt"])
    print("%d stars, %d planets and %d constellation segments above the "
          "horizon" % (info["stars_drawn"], info["planets_drawn"],
                       info["segments_drawn"]))
    for p in info["planets"]:
        print("  %-8s alt %5.1f  az %5.1f" % (p["name"], p["alt"], p["az"]))
    print("wrote %s" % args.out)


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command == "chart":
        _cmd_chart(args)


if __name__ == "__main__":
    main()

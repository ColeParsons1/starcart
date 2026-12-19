"""SVG sky-chart rendering for starcart."""

import html as html_lib
import math

from . import catalog, constellations, coords, planets, projections

__all__ = ["render_chart_svg", "render_chart_html"]

SKY_FILL = "#0c1228"
OUTSIDE_FILL = "#05070f"
GRID_STROKE = "#46527a"
HORIZON_STROKE = "#8fa0c8"
STAR_FILL = "#e9edff"
STAR_LABEL_FILL = "#b9c3dd"
PLANET_FILL = "#ff9e3d"
PLANET_STROKE = "#ffc98f"
COMPASS_FILL = "#a7b6d8"
FIGURE_STROKE = "#5c7bb5"
COMPASS_POINTS = [
    ("N", 0), ("NE", 45), ("E", 90), ("SE", 135),
    ("S", 180), ("SW", 225), ("W", 270), ("NW", 315),
]
ALT_RINGS = (30.0, 60.0)
AZ_SPOKE_STEP = 30.0


def _star_radius(mag):
    return max(1.0, 5.6 - 1.15 * mag)


def _star_opacity(mag):
    return min(1.0, max(0.35, 0.95 - 0.16 * mag))


def render_chart_svg(lat, lon, utc, size=820, label_mag=1.6, figures=True,
                     refraction=True):
    """Render an all-sky chart as an SVG string.

    ``utc`` is the observation instant as a naive UTC datetime.  Catalog
    (J2000) positions are reduced to apparent places of date (precession,
    nutation, annual aberration) and turned to alt-az with apparent
    sidereal time.  With ``refraction`` (the default) altitudes are
    lifted by standard atmospheric refraction, so objects up to ~0.6 deg
    below the geometric horizon are drawn, as they are seen.  Returns ``(svg_text, info)`` where ``info`` reports
    how many stars and planets were drawn and lists the visible planets.
    """
    jd = coords.julian_date(utc)
    lst = coords.local_sidereal_time_deg(jd, lon)
    last = (coords.gast_deg(jd) + lon) % 360.0  # apparent sidereal time

    def geometric(ra, dec):
        ra_d, dec_d = coords.apparent_place(ra, dec, jd)
        return coords.alt_az(ra_d, dec_d, lat, last)

    def horizontal(ra, dec):
        alt, az = geometric(ra, dec)
        if refraction:
            alt = coords.apparent_altitude(alt)
        return alt, az

    star_altaz = {s.name: horizontal(s.ra_deg, s.dec_deg)
                  for s in catalog.STARS}

    size = max(320, int(size))
    cx = cy = size / 2.0
    radius = size * 0.42  # chart radius in pixels (horizon circle)
    edge = radius * 1.02

    def px(x, y):
        return cx + x * radius, cy + y * radius

    parts = []
    add = parts.append

    add('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
        'viewBox="0 0 %d %d" role="img" aria-label="All-sky chart">' % (size, size, size, size))
    add('<rect width="%d" height="%d" fill="%s"/>' % (size, size, OUTSIDE_FILL))
    add('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s"/>' % (cx, cy, edge, SKY_FILL))

    # Altitude rings.
    for alt in ALT_RINGS:
        x, y = px(*projections.project(alt, 0.0))
        r = math.hypot(x - cx, y - cy)
        add('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" '
            'stroke-width="1" stroke-dasharray="3 4" opacity="0.55"/>'
            % (cx, cy, r, GRID_STROKE))
        lx, ly = px(*projections.project(alt, 350.0))
        add('<text x="%.1f" y="%.1f" font-size="10" fill="%s" opacity="0.7" '
            'text-anchor="end">%d&#176;</text>' % (lx, ly, GRID_STROKE, int(alt)))

    # Azimuth spokes from the zenith out to the horizon.
    for az_deg in range(0, 360, int(AZ_SPOKE_STEP)):
        x0, y0 = px(*projections.project(90.0, az_deg))
        x1, y1 = px(*projections.project(0.0, az_deg))
        add('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" '
            'stroke-width="1" opacity="0.35"/>' % (x0, y0, x1, y1, GRID_STROKE))

    # Zenith marker.
    add('<path d="M %.1f %.1f m -6 0 h 12 m -6 -6 v 12" stroke="%s" '
        'stroke-width="1.2" fill="none" opacity="0.6"/>' % (cx, cy, GRID_STROKE))

    # Constellation stick figures (segments with both ends above the
    # horizon only, so lines never cross the horizon circle).
    n_segments = 0
    if figures:
        add('<g id="figures" stroke="%s" stroke-width="1" opacity="0.55">'
            % FIGURE_STROKE)
        for _fig, a, b in constellations.segments():
            alt_a, az_a = star_altaz[a.name]
            alt_b, az_b = star_altaz[b.name]
            if alt_a < 0.3 or alt_b < 0.3:
                continue
            x0, y0 = px(*projections.project(alt_a, az_a))
            x1, y1 = px(*projections.project(alt_b, az_b))
            add('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/>'
                % (x0, y0, x1, y1))
            n_segments += 1
        add('</g>')

    # Stars.
    drawn = 0
    for star in catalog.STARS:
        alt, az = star_altaz[star.name]
        if alt < 0.3:
            continue  # clipped by the horizon
        x, y = px(*projections.project(alt, az))
        r = _star_radius(star.mag)
        add('<circle cx="%.1f" cy="%.1f" r="%.2f" fill="%s" opacity="%.2f">'
            '<title>%s (mag %.2f)</title></circle>'
            % (x, y, r, STAR_FILL, _star_opacity(star.mag), star.name, star.mag))
        if star.mag <= label_mag:
            add('<text x="%.1f" y="%.1f" font-size="12" fill="%s">%s</text>'
                % (x + r + 3, y - r - 2, STAR_LABEL_FILL, star.name))
        drawn += 1

    # Planets (and the Sun when it is up).
    bodies_drawn = 0
    visible_planets = []
    for name in planets.PLANETS:
        ra, dec, dist = planets.planet_radec(name, jd)
        alt, az = horizontal(ra, dec)
        if alt < 0.0:
            continue
        visible_planets.append({"name": name, "alt": alt, "az": az,
                                "ra": ra, "dec": dec, "dist_au": dist})
        x, y = px(*projections.project(alt, az))
        add('<circle cx="%.1f" cy="%.1f" r="6" fill="%s" stroke="%s" '
            'stroke-width="1.2"><title>%s</title></circle>'
            % (x, y, PLANET_FILL, PLANET_STROKE, name))
        add('<text x="%.1f" y="%.1f" font-size="13" font-weight="bold" '
            'fill="%s">%s</text>' % (x + 9, y - 6, PLANET_FILL, name))
        bodies_drawn += 1

    sun_ra, sun_dec, _ = planets.sun_radec(jd)
    sun_alt, sun_az = geometric(sun_ra, sun_dec)  # twilight uses true alt
    sun_seen, _ = horizontal(sun_ra, sun_dec)
    if sun_seen >= 0.0:
        x, y = px(*projections.project(sun_seen, sun_az))
        add('<circle cx="%.1f" cy="%.1f" r="8" fill="#ffd75e" opacity="0.95">'
            '<title>Sun</title></circle>' % (x, y))
        add('<text x="%.1f" y="%.1f" font-size="13" font-weight="bold" '
            'fill="#ffd75e">Sun</text>' % (x + 11, y - 7))

    # Horizon circle and compass.
    add('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="%s" '
        'stroke-width="2.5"/>' % (cx, cy, radius, HORIZON_STROKE))
    for label, az_deg in COMPASS_POINTS:
        x, y = px(*projections.project(-5.0, az_deg, clip_to_horizon=False))
        y += 5  # optical centring of the glyph on the point
        weight = ' font-weight="bold" font-size="16"' if len(label) == 1 else ' font-size="13"'
        add('<text x="%.1f" y="%.1f" fill="%s" text-anchor="middle"%s>%s</text>'
            % (x, y, COMPASS_FILL, weight, label))

    add("</svg>")

    info = {
        "stars_drawn": drawn,
        "planets_drawn": bodies_drawn,
        "utc": utc,
        "julian_date": jd,
        "lst_deg": lst,
        "sun_alt": sun_alt,
        "segments_drawn": n_segments,
        "refraction": bool(refraction),
        "planets": visible_planets,
    }
    return "".join(parts), info


def _hms(ra_deg):
    total = ra_deg / 15.0 * 3600.0
    h = int(total // 3600)
    m = int((total - h * 3600) // 60)
    return "%02dh %02dm" % (h, m)


def _compass(az):
    names = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return names[int(((az % 360.0) + 22.5) // 45.0) % 8]


def render_chart_html(lat, lon, utc, size=820, label_mag=1.6,
                      title="Starcart sky chart", figures=True,
                      refraction=True):
    """Render a self-contained HTML page wrapping the chart SVG."""
    svg, info = render_chart_svg(lat, lon, utc, size=size,
                                 label_mag=label_mag, figures=figures,
                                 refraction=refraction)
    when = info["utc"].strftime("%Y-%m-%d %H:%M UTC")
    rows = "".join(
        "<tr><td>%s</td><td>%.1f&#176;</td><td>%.1f&#176; %s</td>"
        "<td>%s</td><td>%+.1f&#176;</td><td>%.2f AU</td></tr>"
        % (p["name"], p["alt"], p["az"], _compass(p["az"]),
           _hms(p["ra"]), p["dec"], p["dist_au"])
        for p in info["planets"])
    table = ("<table><tr><th>Planet</th><th>Altitude</th><th>Azimuth</th>"
             "<th>RA (J2000)</th><th>Dec</th><th>Distance</th></tr>%s</table>"
             % rows) if rows else "<p>No planets above the horizon.</p>"
    sun_note = (
        "Sun is %.1f&#176; below the horizon (night)." % -info["sun_alt"]
        if info["sun_alt"] < 0
        else "Sun is up; only the brightest stars show."
    )
    title = html_lib.escape(title)
    html = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  body {{ background: #0b0f1d; color: #d7deee; font-family: Georgia, "Times New Roman", serif;
         margin: 0 auto; max-width: {size}px; padding: 18px 14px 40px; }}
  h1 {{ font-size: 1.5rem; margin: 0 0 4px; }}
  .meta {{ color: #8d99b8; font-size: 0.9rem; margin: 0 0 14px; }}
  .chart {{ text-align: center; }}
  .legend {{ color: #9aa6c4; font-size: 0.85rem; line-height: 1.6;
            border-top: 1px solid #232c47; margin-top: 16px; padding-top: 12px; }}
  table {{ border-collapse: collapse; margin: 14px auto 0; font-size: 0.9rem; }}
  th, td {{ padding: 4px 12px; border-bottom: 1px solid #232c47; text-align: right; }}
  th:first-child, td:first-child {{ text-align: left; }}
  th {{ color: #8d99b8; font-weight: normal; }}
  .swatch {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%;
            vertical-align: middle; margin: 0 4px 0 10px; }}
</style>
</head>
<body>
<h1>{title}</h1>
<p class="meta">Latitude {lat:.4f}&#176;, longitude {lon:.4f}&#176; &middot; {when} &middot; {sun_note}</p>
<div class="chart">{svg}</div>
{table}
<div class="legend">
  Whole-sky stereographic chart: zenith at the centre, horizon as the outer circle,
  north up and <b>east to the left</b> (as seen looking up).
  <span class="swatch" style="background:#e9edff"></span>Star &mdash; size and
  opacity scale with brightness.
  <span class="swatch" style="background:#ff9e3d"></span>Planet.
  <span class="swatch" style="background:#ffd75e"></span>Sun.
  <span class="swatch" style="background:#5c7bb5;border-radius:0;height:2px"></span>Constellation figure.
  Dashed rings mark 30&#176; and 60&#176; altitude; spokes every 30&#176; of azimuth.
  {refraction_note}
  {n_stars} stars and {n_planets} planets above the horizon.
  Generated by <a href="https://github.com/ColeParsons1/starcart" style="color:#8fb3e8">starcart</a>.
</div>
</body>
</html>
""".format(
        title=title,
        size=size,
        lat=lat,
        lon=lon,
        when=when,
        sun_note=sun_note,
        svg=svg,
        table=table,
        n_stars=info["stars_drawn"],
        n_planets=info["planets_drawn"],
        refraction_note=("Altitudes include atmospheric refraction."
                         if info["refraction"] else
                         "Geometric altitudes (no refraction)."),
    )
    return html, info

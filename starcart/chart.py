"""SVG sky-chart rendering for starcart."""

import html as html_lib
import math

from . import catalog, constellations, coords, moon, planets, projections

__all__ = ["render_chart_svg", "render_chart_html", "standalone_svg", "chart_json",
           "moon_glyph"]

SKY_FILL = planets.NIGHT_SKY  # darkens through twilight; see planets.twilight
OUTSIDE_FILL = "#05070f"
GRID_STROKE = "#46527a"
HORIZON_STROKE = "#8fa0c8"
STAR_FILL = "#e9edff"
STAR_LABEL_FILL = "#b9c3dd"
PLANET_FILL = "#ff9e3d"
PLANET_STROKE = "#ffc98f"
COMPASS_FILL = "#a7b6d8"
FIGURE_STROKE = "#5c7bb5"
ECLIPTIC_STROKE = "#c9a64a"
EQUATOR_STROKE = "#4fa3a0"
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


def _text_box(x, y, text, font_size, anchor_end=False):
    """Approximate bounding box (x0, y0, x1, y1) of an SVG text run."""
    width = 0.58 * font_size * len(text)
    x0 = x - width if anchor_end else x
    return (x0, y - 0.8 * font_size, x0 + width, y + 0.2 * font_size)


def _overlap(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return w * h if w > 0 and h > 0 else 0.0


def place_labels(requests, size):
    """Choose a non-overlapping position for each label.

    ``requests`` are ``(x, y, offset, text, font_size, attrs)`` in priority
    order: the marker centre, its radius plus padding, the text and extra
    SVG attributes.  Each label tries the four diagonal corners of its
    marker, then beside it, then one line further out, and takes the first spot that does not
    overlap an earlier label or leave the image, else the least-overlapping
    one.  Returns SVG ``<text>`` elements and the chosen boxes.
    """
    placed, out = [], []
    for x, y, off, text, fs, attrs in requests:
        spots = [(x + off, y - off, False), (x + off, y + off + 0.8 * fs, False),
                 (x - off, y - off, True), (x - off, y + off + 0.8 * fs, True),
                 (x + off, y + 0.3 * fs, False), (x - off, y + 0.3 * fs, True),
                 (x + off, y - off - fs, False), (x - off, y - off - fs, True),
                 (x + off, y + off + 1.8 * fs, False),
                 (x - off, y + off + 1.8 * fs, True)]
        best = None
        for tx, ty, end in spots:
            box = _text_box(tx, ty, text, fs, end)
            cost = sum(_overlap(box, b) for b in placed)
            if box[0] < 0 or box[2] > size or box[1] < 0 or box[3] > size:
                cost += 1e6
            if best is None or cost < best[0]:
                best = (cost, tx, ty, end, box)
            if cost == 0:
                break
        _cost, tx, ty, end, box = best
        placed.append(box)
        out.append('<text x="%.1f" y="%.1f" font-size="%d"%s%s>%s</text>'
                   % (tx, ty, fs, ' text-anchor="end"' if end else "", attrs, text))
    return out, placed


MOON_LIT = "#f3f0dc"
MOON_DARK = "#2a3150"


def moon_glyph(x, y, r, fraction, waxing_angle_deg):
    """SVG for a Moon disk of radius ``r`` at (x, y) showing its phase.

    ``fraction`` is the illuminated fraction (0..1) and
    ``waxing_angle_deg`` the screen direction of the bright limb (degrees,
    0 = +x, measured clockwise because SVG y points down), i.e. toward
    the Sun.
    """
    f = max(0.0, min(1.0, fraction))
    rx = abs(1.0 - 2.0 * f) * r
    sweep = 1 if f > 0.5 else 0
    lit = ('<path d="M 0 %.2f A %.2f %.2f 0 0 1 0 %.2f '
           'A %.2f %.2f 0 0 %d 0 %.2f Z" fill="%s"/>'
           % (-r, r, r, r, rx, r, sweep, -r, MOON_LIT))
    return ('<g transform="translate(%.1f %.1f) rotate(%.1f)">'
            '<circle r="%.2f" fill="%s" stroke="%s" stroke-width="0.8"/>%s</g>'
            % (x, y, waxing_angle_deg, r, MOON_DARK, MOON_LIT, lit))


def great_circle_paths(points, project_fn):
    """Split a closed sky curve into SVG path strings above the horizon.

    ``points`` are (alt, az) pairs around the curve; runs of points with
    altitude >= 0 become separate ``M ... L ...`` paths.
    """
    paths, run = [], []
    n = len(points)
    # Start at a point below the horizon so no run wraps the seam.
    start = next((i for i, (alt, _az) in enumerate(points) if alt < 0.0), 0)
    for k in range(n + 1):
        alt, az = points[(start + k) % n]
        if alt >= 0.0:
            run.append(project_fn(alt, az))
        else:
            if len(run) > 1:
                paths.append(run)
            run = []
    if len(run) > 1:
        paths.append(run)
    return ["M " + " L ".join("%.1f %.1f" % p for p in path) for path in paths]


def render_chart_svg(lat, lon, utc, size=820, label_mag=1.6, figures=True,
                     refraction=True, guides=True, mag_limit=None):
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

    def shown(star):
        return mag_limit is None or star.mag <= mag_limit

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
    sun_ra, sun_dec, _ = planets.sun_radec(jd)
    sun_alt, sun_az = geometric(sun_ra, sun_dec)  # twilight uses true alt
    phase, sky_fill = planets.twilight(sun_alt)
    add('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s"/>' % (cx, cy, edge, sky_fill))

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

    # Ecliptic and celestial equator (equator and equinox of date).
    if guides:
        eps = math.radians(coords.mean_obliquity_deg(jd))
        ecl, equ = [], []
        for k in range(180):
            lam = math.radians(2.0 * k)
            ra = math.degrees(math.atan2(math.sin(lam) * math.cos(eps),
                                         math.cos(lam))) % 360.0
            dec = math.degrees(math.asin(math.sin(eps) * math.sin(lam)))
            ecl.append(coords.alt_az(ra, dec, lat, last))
            equ.append(coords.alt_az(2.0 * k, 0.0, lat, last))
        project_px = lambda alt, az: px(*projections.project(alt, az))
        for gid, pts, colour in (("ecliptic", ecl, ECLIPTIC_STROKE),
                                 ("equator", equ, EQUATOR_STROKE)):
            add('<g id="%s" fill="none" stroke="%s" stroke-width="1.2" '
                'stroke-dasharray="6 4" opacity="0.6">' % (gid, colour))
            for d in great_circle_paths(pts, project_px):
                add('<path d="%s"/>' % d)
            add('</g>')

    # Constellation stick figures (segments with both ends above the
    # horizon only, so lines never cross the horizon circle).
    n_segments = 0
    if figures:
        add('<g id="figures" stroke="%s" stroke-width="1" opacity="0.55">'
            % FIGURE_STROKE)
        for _fig, a, b in constellations.segments():
            if not (shown(a) and shown(b)):
                continue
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

    # Stars.  Labels are collected and placed last, by priority.
    drawn = 0
    visible_stars = []
    star_labels = []
    body_labels = []
    for star in catalog.STARS:
        if not shown(star):
            continue
        alt, az = star_altaz[star.name]
        if alt < 0.3:
            continue  # clipped by the horizon
        x, y = px(*projections.project(alt, az))
        r = _star_radius(star.mag)
        add('<circle cx="%.1f" cy="%.1f" r="%.2f" fill="%s" opacity="%.2f">'
            '<title>%s (mag %.2f)</title></circle>'
            % (x, y, r, STAR_FILL, _star_opacity(star.mag), star.name, star.mag))
        if star.mag <= label_mag:
            star_labels.append((star.mag, (x, y, r + 2.5, star.name, 12,
                                           ' fill="%s"' % STAR_LABEL_FILL)))
        visible_stars.append({"name": star.name, "mag": star.mag,
                              "alt": alt, "az": az})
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
        body_labels.append((x, y, 8.0, name, 13,
                            ' font-weight="bold" fill="%s"' % PLANET_FILL))
        bodies_drawn += 1

    # The Moon: of-date position, nutated, then lowered by diurnal parallax.
    m_ra, m_dec, m_dist = moon.moon_radec(jd)
    m_ra, m_dec = coords.nutate(m_ra, m_dec, jd)
    m_alt, m_az = coords.alt_az(m_ra, m_dec, lat, last)
    _lon, _lat, m_par = moon.moon_ecliptic(jd)
    m_alt = moon.topocentric_altitude(m_alt, m_par)
    if refraction:
        m_alt = coords.apparent_altitude(m_alt)
    fraction, elong, waxing = moon.moon_phase(jd)
    moon_info = {"alt": m_alt, "az": m_az, "ra": m_ra, "dec": m_dec,
                 "dist_km": m_dist, "fraction": fraction,
                 "phase": moon.phase_name(fraction, waxing),
                 "elongation": elong, "visible": m_alt >= 0.0}

    sun_seen, _ = horizontal(sun_ra, sun_dec)
    if sun_seen >= 0.0:
        x, y = px(*projections.project(sun_seen, sun_az))
        add('<circle cx="%.1f" cy="%.1f" r="8" fill="#ffd75e" opacity="0.95">'
            '<title>Sun</title></circle>' % (x, y))
        body_labels.insert(0, (x, y, 10.0, "Sun", 13,
                               ' font-weight="bold" fill="#ffd75e"'))

    if moon_info["visible"]:
        mx, my = px(*projections.project(m_alt, m_az))
        # Bright limb points toward the Sun's (possibly sub-horizon) spot.
        sx, sy = px(*projections.project(sun_seen, sun_az,
                                          clip_to_horizon=False))
        angle = math.degrees(math.atan2(sy - my, sx - mx))
        add('<g id="moon"><title>Moon: %s, %d%% lit</title>%s</g>'
            % (moon_info["phase"], round(fraction * 100),
               moon_glyph(mx, my, 9.0, fraction, angle)))
        body_labels.insert(0, (mx, my, 10.0, "Moon", 13,
                               ' font-weight="bold" fill="%s"' % MOON_LIT))

    star_labels.sort(key=lambda item: item[0])
    texts, label_boxes = place_labels(
        body_labels + [req for _mag, req in star_labels], size)
    add('<g id="labels">%s</g>' % "".join(texts))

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
        "twilight": phase,
        "segments_drawn": n_segments,
        "label_boxes": label_boxes,
        "refraction": bool(refraction),
        "planets": visible_planets,
        "stars": visible_stars,
        "moon": moon_info,
    }
    return "".join(parts), info


def chart_json(lat, lon, info):
    """Machine-readable summary of a rendered chart (a JSON string).

    Lists every star, planet and the Moon drawn above the horizon with its
    altitude and azimuth (degrees, rounded to 0.01), plus the observing
    instant and the Sun's altitude and twilight phase.
    """
    import json

    def r2(v):
        return round(v, 2)

    m = info["moon"]
    doc = {
        "observer": {"lat": lat, "lon": lon},
        "utc": info["utc"].strftime("%Y-%m-%dT%H:%M:%SZ"),
        "julian_date": round(info["julian_date"], 6),
        "sun": {"alt": r2(info["sun_alt"]), "twilight": info["twilight"]},
        "refraction": info["refraction"],
        "moon": {"alt": r2(m["alt"]), "az": r2(m["az"]),
                 "visible": m["visible"], "phase": m["phase"],
                 "illuminated": round(m["fraction"], 3),
                 "distance_km": round(m["dist_km"])},
        "planets": [{"name": p["name"], "alt": r2(p["alt"]), "az": r2(p["az"]),
                     "distance_au": round(p["dist_au"], 4)}
                    for p in info["planets"]],
        "stars": [{"name": s["name"], "mag": s["mag"], "alt": r2(s["alt"]),
                   "az": r2(s["az"])} for s in info["stars"]],
    }
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def standalone_svg(svg):
    """Wrap chart SVG as a standalone ``.svg`` file (XML prolog, font)."""
    body = svg.replace("<svg ", '<svg font-family="Georgia, \'Times New Roman\', serif" ', 1)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + body + "\n"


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
                      refraction=True, guides=True, mag_limit=None):
    """Render a self-contained HTML page wrapping the chart SVG."""
    svg, info = render_chart_svg(lat, lon, utc, size=size,
                                 label_mag=label_mag, figures=figures,
                                 refraction=refraction, guides=guides,
                                 mag_limit=mag_limit)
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
    m = info["moon"]
    moon_note = "Moon: %s, %d%% lit, %s." % (
        m["phase"], round(m["fraction"] * 100),
        "altitude %.1f&#176; azimuth %.1f&#176; %s" % (m["alt"], m["az"], _compass(m["az"]))
        if m["visible"] else "below the horizon")
    phase = info["twilight"]
    if phase == "day":
        sun_note = ("Sun is up (%.1f&#176;); only the brightest stars "
                    "would show." % info["sun_alt"])
    else:
        sun_note = ("Sun is %.1f&#176; below the horizon (%s)."
                    % (-info["sun_alt"], phase))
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
<p class="meta" style="text-align:center;margin-top:10px">{moon_note}</p>
<div class="legend">
  Whole-sky stereographic chart: zenith at the centre, horizon as the outer circle,
  north up and <b>east to the left</b> (as seen looking up).
  <span class="swatch" style="background:#e9edff"></span>Star &mdash; size and
  opacity scale with brightness.
  <span class="swatch" style="background:#ff9e3d"></span>Planet.
  <span class="swatch" style="background:#ffd75e"></span>Sun.
  <span class="swatch" style="background:#f3f0dc"></span>Moon, drawn in its phase with the lit limb toward the Sun.
  <span class="swatch" style="background:#5c7bb5;border-radius:0;height:2px"></span>Constellation figure.
  <span class="swatch" style="background:#c9a64a;border-radius:0;height:2px"></span>Ecliptic.
  <span class="swatch" style="background:#4fa3a0;border-radius:0;height:2px"></span>Celestial equator.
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
        moon_note=moon_note,
        svg=svg,
        table=table,
        n_stars=info["stars_drawn"],
        n_planets=info["planets_drawn"],
        refraction_note=("Altitudes include atmospheric refraction."
                         if info["refraction"] else
                         "Geometric altitudes (no refraction)."),
    )
    return html, info

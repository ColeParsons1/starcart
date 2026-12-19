# starcart

Star chart engine: an embedded bright-star catalog, sidereal time and
alt-az transforms, precession, a low-precision planetary ephemeris and
stereographic projection, rendered as a self-contained SVG sky chart in a
single HTML page. Pure Python 3, standard library only.

The committed [`sky.html`](sky.html) is the sky over Charlotte, NC on
2026-12-18 at 21:00 EST (02:00 UTC on Dec 19): Orion climbing in the
south-east, Sirius just risen, the Pegasus square sinking in the west,
Cassiopeia near the zenith, and a 69%-lit waxing gibbous Moon just
above Saturn in the south-west.

## The hard system

The core engine is the **coordinate-and-ephemeris pipeline**
(`starcart/coords.py`, `starcart/planets.py`,
`starcart/projections.py`): Julian Date, sidereal time, IAU 1976
precession, equatorial-to-horizontal conversion, mean-element planetary
positions and the stereographic dome projection with its exact inverse.
The hard problem it must get right is **positional-astronomy accuracy**:
computed altitudes must match known sky geometry (Polaris at the
observer's latitude), planet positions must match published events, and
the projection must round-trip to machine precision. One arcsecond of
slop anywhere in the chain shows up as a misplaced star.

How it is scored, with the measured values as of 2026-12-18:

- **Polaris altitude = observer latitude** (the classic naked-eye
  check). The bar is within 1 degree. Measured: worst error **0.62
  deg** across four latitudes (10 to 64 deg N) sampled eight times
  through a night, precessed to date — i.e. exactly Polaris's 2026
  polar distance, the physical floor; without precession the residual
  is the full 0.7 deg catalog epoch offset.
- **Precession** against Meeus, *Astronomical Algorithms*, example
  21.b (theta Persei, J2000 -> 2028.9): RA and Dec match to
  **0.001 arcsec** (bar 0.07 arcsec).
- **Apparent places** against Meeus example 23.a (theta Persei,
  2028 Nov 13): annual aberration matches to **0.001 arcsec**, and the
  full J2000 -> apparent reduction (precession + four-term nutation +
  aberration) lands within **0.17 arcsec in RA and 0.02 arcsec in
  Dec**; apparent sidereal time matches Meeus example 12.a to 0.005 s.
- **Stereographic projection round trip**: bar 1e-6 deg; measured
  worst (alt, az) error over 2000 random sky points is **5.7e-14
  deg** — machine precision.
- **Planets from mean elements** vs published events: elongation at
  the published opposition dates — Jupiter 2026-01-10 **179.52 deg**,
  Saturn 2025-09-21 **177.47 deg**, Mars 2025-01-16 **175.71 deg**
  (180.0 is exact opposition; the shortfall is the planet's latitude
  off the ecliptic). Venus's 2026-08-15 greatest eastern elongation
  computes to **45.89 deg vs 45.9 published (0.01 deg error)**.
  Mercury stays under 28 deg and Venus under 47 deg of solar
  elongation at all sampled dates in 2026-2027.
- **Catalog positions**: all 185 entries agree with the Hipparcos
  J2000 coordinates quoted in each star's Wikipedia infobox to within
  **0.25 arcmin** (checked 2026-12-18; eight bad entries, up to 7 deg
  off, were corrected).
- **Moon** against eclipses: longitude within **0.3 deg** of new Moon
  at the 2024-04-08 and 2026-08-12 solar eclipses and of full Moon at
  three total lunar eclipses (2025-03-14, 2025-09-07, 2026-03-03).
- **Scale and speed**: 185 catalog stars, the Moon and Mercury..Saturn,
  any time and place; a full chart page (apparent places, labels,
  guide lines) renders in **~9 ms** (best of 5).

The scoreboard is fully runnable:

```sh
python3 -m unittest discover -s tests -v   # 105 tests, ~0.7 s — see "Tests"
python3 -m starcart chart --lat 35.2 --lon -80.8 --when "2026-12-18 21:00" --out sky.html
```

## Overview

Given a latitude, longitude and local time, `starcart`:

1. converts the time to UTC, a Julian Date and local mean sidereal time;
2. reduces every catalog position from J2000.0 to its apparent place of
   date: IAU 1976 precession, the leading IAU 1980 nutation terms and
   annual aberration;
3. computes geocentric positions of Mercury, Venus, Mars, Jupiter, Saturn
   and the Sun from mean Keplerian elements;
4. transforms everything to altitude / azimuth for the observer and
   adds atmospheric refraction;
5. projects the visible hemisphere stereographically (zenith at the centre,
   horizon as the rim, north up, east on the left as seen looking up); and
6. writes an SVG chart with magnitude-scaled stars, constellation stick
   figures, planet markers, altitude rings, azimuth spokes and a compass
   horizon, wrapped in an HTML page with a legend and a planet table.

## Features

- **Bright-star catalog** (`starcart/catalog.py`) - 185 of the brightest
  naked-eye stars (to about magnitude 3, plus a few figure stars) with
  J2000 RA/Dec and visual magnitude, name lookup, prefix search and
  brightness ordering.
- **Time and coordinates** (`starcart/coords.py`) - Julian Date from naive
  or timezone-aware datetimes, GMST / LMST, hour angle, equatorial to
  horizontal and back, J2000 to date precession, nutation, annual
  aberration and apparent sidereal time (verified against Meeus examples
  12.a, 21.b, 22.a and 23.a), and atmospheric refraction with pressure and
  temperature scaling.
- **Stereographic projection** (`starcart/projections.py`) - conformal
  `r = tan((90 - alt) / 2)` dome projection with an exact inverse.
- **Planets** (`starcart/planets.py`) - JPL mean orbital elements with
  century rates, Newton-iterated Kepler equation, heliocentric to
  geocentric equatorial conversion; Sun position and altitude. Checked
  against published 2025-2026 opposition and elongation dates.
- **Moon** (`starcart/moon.py`) - Astronomical Almanac low-precision
  series for longitude, latitude and parallax (~0.3 deg), phase name and
  illuminated fraction, and topocentric (diurnal parallax) altitude. The
  chart draws it in its phase with the bright limb toward the Sun. Checked
  against the 2024 and 2026 solar eclipses and three total lunar eclipses.
- **Constellation figures** (`starcart/constellations.py`) - 22 stick
  figures (Orion, the Big Dipper, Cassiopeia, Scorpius, Crux, ...) built
  only from catalog stars.
- **SVG / HTML chart** (`starcart/chart.py`) - deterministic output, star
  tooltips with names and magnitudes, collision-free labels for the
  brightest stars and every planet, dashed ecliptic and celestial-equator
  guide lines, a sky tint that follows twilight, a
  table of visible planets with alt/az, RA/Dec and distance.
- **CLI** - `python3 -m starcart chart ...`.

## Requirements

- Python 3.9+ (tested on 3.9.6)
- No third-party packages

## Usage

```sh
python3 -m starcart chart --lat 35.2 --lon -80.8 --when "2026-12-18 21:00" --out sky.html
```

`--when` is local time. `--tz` names an IANA time zone (daylight saving
time is applied for the date); otherwise `--tz-hours` gives a fixed offset
from UTC, defaulting to `-5` (US Eastern standard time). The committed sample was made with an
extra `--title`:

```text
$ python3 -m starcart chart --lat 35.2 --lon -80.8 --when "2026-12-18 21:00" \
      --title "Charlotte, NC - 2026-12-18 21:00 EST" --out sky.html
observing 2026-12-19 02:00:00 UTC (JD 2461393.5833, LST 36.89 deg)
sun altitude: -45.3 deg (night)
84 stars, 1 planets and 55 constellation segments above the horizon
  Saturn   alt  46.7  az 224.0
  Moon     alt  59.5  az 223.5  (Waxing Gibbous, 69% lit)
wrote sky.html
```

More examples:

```sh
# London, midnight UTC on New Year's Day
python3 -m starcart chart --lat 51.48 --lon 0.0 --when "2027-01-01 00:00" --tz-hours 0 --out out/london.html

# Sydney (UTC+11 in summer), southern sky with Crux and the Pointers
python3 -m starcart chart --lat -33.87 --lon 151.21 --when "2026-12-18 23:00" --tz-hours 11 --out out/sydney.html

# Independence Day fireworks sky, with US Eastern daylight time applied
python3 -m starcart chart --lat 35.2 --lon -80.8 --when "2026-07-04 21:30" --tz America/New_York --out out/july4.html

# Just the image, for slides or printing (any name ending in .svg)
python3 -m starcart chart --lat 35.2 --lon -80.8 --when "2026-12-18 21:00" --out out/sky.svg

# Page plus a JSON list of everything above the horizon, for other tools
python3 -m starcart chart --lat 35.2 --lon -80.8 --when "2026-12-18 21:00" --out out/sky.html --json out/sky.json

# What a light-polluted city sky shows: only stars to magnitude 2
# (prints "23 stars, 1 planets and 6 constellation segments above the horizon")
python3 -m starcart chart --lat 35.2 --lon -80.8 --when "2026-12-18 21:00" --mag-limit 2.0 --out out/city.html

# Right now, bigger chart, more labels, no stick figures
python3 -m starcart chart --lat 35.2 --lon -80.8 --size 1000 --label-mag 2.2 --no-figures --out out/now.html
```

| option | default | meaning |
| --- | --- | --- |
| `--lat`, `--lon` | required | observer position, degrees (north / east positive) |
| `--when` | now | local date and time, `YYYY-MM-DD HH:MM` (also `T` separator, seconds, or date only) |
| `--tz` | none | IANA zone for `--when` (e.g. `America/New_York`), DST-aware; overrides `--tz-hours` |
| `--tz-hours` | -5 | fixed offset of `--when` from UTC |
| `--out` | `sky.html` | output file; a name ending in `.svg` writes a bare SVG image instead of a page |
| `--json FILE` | none | also write visible stars, planets and the Moon (alt/az, phase, distances) as JSON |
| `--size` | 820 | chart size in pixels |
| `--label-mag` | 1.6 | label stars brighter than this magnitude |
| `--mag-limit` | none | hide stars fainter than this magnitude (and figure lines touching them) |
| `--title` | "Starcart sky chart" | page title |
| `--no-figures` | off | omit constellation lines |
| `--no-guides` | off | omit the ecliptic and celestial-equator lines |
| `--no-refraction` | off | plot geometric altitudes instead of refracted (as-seen) ones |

### Time-lapse

`animate` renders a run of charts and wraps them in one page with
play/pause, step buttons, a time slider and arrow-key/space shortcuts:

```text
$ python3 -m starcart animate --lat 35.2 --lon -80.8 --when "2026-12-18 17:00" --frames 28 --step 30 --out out/night.html
28 frames from 2026-12-18 22:00:00 UTC, 30 min apart; sun +1.6 -> -11.4 deg
wrote out/night.html (544 KB)
```

Serve the repo (`python3 -m http.server 8000`) and open
<http://localhost:8000/out/night.html> to watch the sky turn from sunset
to pre-dawn, with Mars and Jupiter rising in the east around 23:00.

### Where is it?

`where` prints the apparent position of any catalog star, planet, the Sun
or the Moon (names are case-insensitive; typos get suggestions). It takes
the same observer options as `chart`:

```text
$ python3 -m starcart where Sirius saturn Moon Sun Polaris --lat 35.2 --lon -80.8 --when "2026-12-18 21:00"
observing 2026-12-19 02:00:00 UTC from 35.2000, -80.8000
  Sirius       alt  +9.78  az 118.56 SE  RA 06h46.4m  Dec -16°44.6'  mag -1.46
  Saturn       alt +46.66  az 224.01 SW  RA 00h33.6m  Dec +00°53.6'  9.176 AU
  Moon         alt +59.48  az 223.50 SW  RA 01h05.2m  Dec +11°40.0'  378446 km
  Sun          alt -45.31  az 271.25 W   RA 17h47.6m  Dec -23°24.4'  0.984 AU  (below horizon)
  Polaris      alt +35.83  az   0.14 N   RA 03h08.8m  Dec +89°22.9'  mag 1.98
```

`riseset` lists rise, transit and set times (local) over one local day,
using the almanac standard altitudes (-0.57 deg for stars and planets,
-0.83 deg for the Sun and Moon), and flags circumpolar and never-rising
objects:

```text
$ python3 -m starcart riseset Sun Moon Saturn Sirius Polaris Acrux --lat 35.2 --lon -80.8 --when 2026-12-18 --tz America/New_York
2026-12-18 local day from 35.2000, -80.8000 (times are local, UTC-5.0 h)
  Sun          rise 07:26 (az 118 SE)   transit 12:19 (alt 31.4)   set 17:13 (az 242 SW)
  Moon         set 01:19 (az 278 W)   rise 12:55 (az 78 E)   transit 19:34 (alt 65.7)
  Saturn       set 01:14 (az 271 W)   rise 13:02 (az 89 E)   transit 19:06 (alt 55.7)
  Sirius       transit 01:22 (alt 38.1)   set 06:35 (az 250 W)   rise 20:05 (az 110 E)
  Polaris      transit 21:41 (alt 35.8)   always above the horizon
  Acrux        transit 07:02 (alt -8.4)   never rises
```

RA/Dec here are apparent (equator and equinox of date), so they differ
from the J2000 catalog values by precession, nutation and aberration.

### Library use

```python
from datetime import datetime
from starcart import catalog, coords, planets

jd = coords.julian_date(datetime(2026, 12, 19, 2, 0))      # UTC
lst = coords.local_sidereal_time_deg(jd, -80.8)
sirius = catalog.get_star("Sirius")
ra, dec = coords.precess_from_j2000(sirius.ra_deg, sirius.dec_deg, jd)
print(coords.alt_az(ra, dec, 35.2, lst))                    # (alt, az) degrees
print(planets.planet_radec("Saturn", jd))                   # (ra, dec, AU)
```

## Viewing in a browser

`sky.html` is a single self-contained file (inline SVG, no scripts). Open it
directly, or serve the repo:

```sh
python3 -m http.server 8000
```

then visit <http://localhost:8000/sky.html>. Hover a star for its name and
magnitude.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

```text
----------------------------------------------------------------------
Ran 105 tests in 0.664s

OK
```

The suite covers Julian Dates (J2000 and Meeus ex. 7.a), GMST, Polaris
altitude tracking the observer latitude within 1 degree all night (and
within its polar distance once precessed), alt-az round trips, rising and
transit geometry, Meeus ex. 21.b precession, Sirius at RA 6h45m / Dec
-16 43', catalog reference positions and the sign of stars just south of the
equator, the projection inverse round trip to 1e-6 and its conformality,
solstice / equinox Sun positions, planet oppositions and elongation limits,
SVG well-formedness, star markers inside the horizon, compass orientation,
determinism, and the CLI's EST to UTC conversion. Later additions cover
nutation, aberration and apparent places (Meeus 12.a, 22.a, 23.a),
refraction against Bennett's formula, the Moon at five eclipses, twilight
phases, rise/transit/set times (day length, midnight sun, polar night),
non-overlapping labels, the guide lines, southern / equatorial / polar
observers, time zones, JSON and SVG export, the time-lapse page and CLI
input validation.

## Accuracy notes

Positions are good to a few arcminutes for stars and a fraction of a degree
for planets. Chart altitudes include standard atmospheric
refraction (Saemundsson's formula, ~29 arcmin at the true horizon,
checked against Bennett's inverse formula to 0.1 arcmin); the Sun's
altitude reported for twilight is geometric. Star and planet positions
are apparent places (nutation to ~0.5 arcsec, aberration including the
e-terms) placed with apparent sidereal time. The Moon is good to
about 0.3 deg (it is placed topocentrically, which matters: its parallax
is up to 1 deg). Not modelled: proper motion and planetary light-time.

## Roadmap

Pipeline accuracy is the center of gravity, so most of the remaining work
is hard-problem work on the coordinate/ephemeris chain:

- **Proper motion for the catalog stars** — currently zero; the
  brightest stars move up to 1.3 arcsec/yr, which matters for
  multi-decade charts and for precessing the era near 2100.
- **A better Moon** — the current short series is good to ~0.3 deg;
  the full Meeus ch. 47 (ELP-2000/82 truncated) series would bring it to
  ~10 arcsec.
- **A published-ephemeris regression harness** — a checked-in table of
  USNO/JPL RA/Dec values sampled over decades, scored in arcsec, so
  every pipeline change is measured against ground truth rather than
  three hand-picked events.
- Deep-sky objects (Messier list) and the Milky Way band, once a
  verifiable source for their positions is checked in.

## License

MIT - see [LICENSE](LICENSE).

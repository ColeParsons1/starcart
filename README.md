# starcart

Star chart engine: an embedded bright-star catalog, sidereal time and
alt-az transforms, precession, a low-precision planetary ephemeris and
stereographic projection, rendered as a self-contained SVG sky chart in a
single HTML page. Pure Python 3, standard library only.

The committed [`sky.html`](sky.html) is the sky over Charlotte, NC on
2026-12-18 at 21:00 EST (02:00 UTC on Dec 19): Orion climbing in the
south-east, Sirius just risen, the Pegasus square sinking in the west,
Cassiopeia near the zenith and Saturn in the south-west.

## Overview

Given a latitude, longitude and local time, `starcart`:

1. converts the time to UTC, a Julian Date and local mean sidereal time;
2. precesses every catalog position from J2000.0 to the equinox of date
   (IAU 1976 angles);
3. computes geocentric positions of Mercury, Venus, Mars, Jupiter, Saturn
   and the Sun from mean Keplerian elements;
4. transforms everything to altitude / azimuth for the observer;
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
  horizontal and back, and J2000 to date precession (verified against
  Meeus example 21.b).
- **Stereographic projection** (`starcart/projections.py`) - conformal
  `r = tan((90 - alt) / 2)` dome projection with an exact inverse.
- **Planets** (`starcart/planets.py`) - JPL mean orbital elements with
  century rates, Newton-iterated Kepler equation, heliocentric to
  geocentric equatorial conversion; Sun position and altitude. Checked
  against published 2025-2026 opposition and elongation dates.
- **Constellation figures** (`starcart/constellations.py`) - 22 stick
  figures (Orion, the Big Dipper, Cassiopeia, Scorpius, Crux, ...) built
  only from catalog stars.
- **SVG / HTML chart** (`starcart/chart.py`) - deterministic output, star
  tooltips with names and magnitudes, labels for the brightest stars, a
  table of visible planets with alt/az, RA/Dec and distance.
- **CLI** - `python3 -m starcart chart ...`.

## Requirements

- Python 3.9+ (tested on 3.9.6)
- No third-party packages

## Usage

```sh
python3 -m starcart chart --lat 35.2 --lon -80.8 --when "2026-12-18 21:00" --out sky.html
```

`--when` is local time; `--tz-hours` gives its offset from UTC and defaults
to `-5` (US Eastern standard time). The committed sample was made with an
extra `--title`:

```text
$ python3 -m starcart chart --lat 35.2 --lon -80.8 --when "2026-12-18 21:00" \
      --title "Charlotte, NC - 2026-12-18 21:00 EST" --out sky.html
observing 2026-12-19 02:00:00 UTC (JD 2461393.5833, LST 36.89 deg)
sun altitude: -45.3 deg
84 stars, 1 planets and 55 constellation segments above the horizon
  Saturn   alt  46.6  az 224.0
wrote sky.html
```

More examples:

```sh
# London, midnight UTC on New Year's Day
python3 -m starcart chart --lat 51.48 --lon 0.0 --when "2027-01-01 00:00" --tz-hours 0 --out out/london.html

# Sydney (UTC+11 in summer), southern sky with Crux and the Pointers
python3 -m starcart chart --lat -33.87 --lon 151.21 --when "2026-12-18 23:00" --tz-hours 11 --out out/sydney.html

# Right now, bigger chart, more labels, no stick figures
python3 -m starcart chart --lat 35.2 --lon -80.8 --size 1000 --label-mag 2.2 --no-figures --out out/now.html
```

| option | default | meaning |
| --- | --- | --- |
| `--lat`, `--lon` | required | observer position, degrees (north / east positive) |
| `--when` | now | local date and time, `YYYY-MM-DD HH:MM` (also `T` separator, seconds, or date only) |
| `--tz-hours` | -5 | offset of `--when` from UTC |
| `--out` | `sky.html` | output HTML file |
| `--size` | 820 | chart size in pixels |
| `--label-mag` | 1.6 | label stars brighter than this magnitude |
| `--title` | "Starcart sky chart" | page title |
| `--no-figures` | off | omit constellation lines |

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
Ran 46 tests in 0.062s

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
determinism, and the CLI's EST to UTC conversion.

## Accuracy notes

Positions are good to a few arcminutes for stars and a fraction of a degree
for planets. Not modelled: nutation, aberration, atmospheric refraction,
proper motion, and the Moon.

## Roadmap

- The Moon (with phase) and planet magnitudes
- Atmospheric refraction near the horizon
- Deep-sky objects (Messier list) and the Milky Way band
- Named time zones (`--tz America/New_York`) via `zoneinfo` on 3.9+
- Animated "time-lapse" HTML through a night

## License

MIT - see [LICENSE](LICENSE).

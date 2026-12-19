"""Bright-star catalog for starcart.

The table below holds approximate J2000.0 positions and visual magnitudes
for 185 of the brightest naked-eye stars.  Every position was compared
on 2026-12-18 against the Hipparcos-derived J2000 coordinates quoted in
each star's Wikipedia infobox: all agree to within 0.25 arcmin (eight
entries that were off by 0.4 to 433 arcmin were corrected).  Magnitudes
are combined-light values for close doubles and typical values for
variables.  Positions are stored as

    (name, RA hours, RA minutes, RA seconds,
           Dec degrees (signed), Dec minutes, Dec seconds (absolute),
           visual magnitude)

Declination degrees are signed; the minutes and seconds are always
positive quantities.  Stars between 0 and -1 degree use ``-0.0`` so the
sign survives.  Right ascension is converted to degrees on import.
"""

import math
from collections import namedtuple

__all__ = ["Star", "STARS", "get_star", "brightest", "find"]

Star = namedtuple("Star", ["name", "ra_deg", "dec_deg", "mag"])

_RAW = [
    # name,  RAh  RAm   RAs   Decd  Dec'  Dec"   V
    ("Sirius", 6, 45, 8.9, -16, 42, 58, -1.46),
    ("Canopus", 6, 23, 57.1, -52, 41, 44, -0.74),
    ("Rigil Kentaurus", 14, 39, 36.5, -60, 50, 2, -0.27),
    ("Arcturus", 14, 15, 39.7, 19, 10, 57, -0.05),
    ("Vega", 18, 36, 56.3, 38, 47, 1, 0.03),
    ("Capella", 5, 16, 41.4, 45, 59, 53, 0.08),
    ("Rigel", 5, 14, 32.3, -8, 12, 6, 0.13),
    ("Procyon", 7, 39, 18.1, 5, 13, 30, 0.34),
    ("Achernar", 1, 37, 42.8, -57, 14, 12, 0.46),
    ("Betelgeuse", 5, 55, 10.3, 7, 24, 25, 0.50),
    ("Hadar", 14, 3, 49.4, -60, 22, 23, 0.61),
    ("Altair", 19, 50, 47.0, 8, 52, 6, 0.76),
    ("Acrux", 12, 26, 35.9, -63, 5, 57, 0.76),
    ("Aldebaran", 4, 35, 55.2, 16, 30, 33, 0.86),
    ("Spica", 13, 25, 11.6, -11, 9, 41, 1.04),
    ("Antares", 16, 29, 24.5, -26, 25, 55, 1.09),
    ("Pollux", 7, 45, 19.0, 28, 1, 34, 1.14),
    ("Fomalhaut", 22, 57, 39.0, -29, 37, 20, 1.16),
    ("Deneb", 20, 41, 25.9, 45, 16, 49, 1.25),
    ("Mimosa", 12, 47, 43.3, -59, 41, 19, 1.25),
    ("Regulus", 10, 8, 22.3, 11, 58, 2, 1.40),
    ("Adhara", 6, 58, 37.5, -28, 58, 20, 1.50),
    ("Castor", 7, 34, 36.0, 31, 53, 18, 1.58),
    ("Gacrux", 12, 31, 10.0, -57, 6, 48, 1.63),
    ("Shaula", 17, 33, 36.5, -37, 6, 14, 1.63),
    ("Bellatrix", 5, 25, 7.9, 6, 20, 59, 1.64),
    ("Elnath", 5, 26, 17.5, 28, 36, 27, 1.65),
    ("Miaplacidus", 9, 13, 12.0, -69, 43, 2, 1.67),
    ("Alnilam", 5, 36, 12.8, -1, 12, 7, 1.69),
    ("Alnair", 22, 8, 14.3, -46, 57, 40, 1.74),
    ("Alnitak", 5, 40, 45.5, -1, 56, 34, 1.77),
    ("Alioth", 12, 54, 1.7, 55, 57, 35, 1.77),
    ("Dubhe", 11, 3, 43.7, 61, 45, 3, 1.79),
    ("Mirfak", 3, 24, 19.4, 49, 51, 40, 1.80),
    ("Wezen", 7, 8, 23.5, -26, 23, 36, 1.83),
    ("Regor", 8, 9, 32.2, -47, 20, 12, 1.83),
    ("Kaus Australis", 18, 24, 10.3, -34, 23, 5, 1.85),
    ("Avior", 8, 22, 30.8, -59, 30, 34, 1.86),
    ("Alkaid", 13, 47, 32.4, 49, 18, 48, 1.86),
    ("Sargas", 17, 37, 19.1, -42, 59, 52, 1.87),
    ("Menkalinan", 5, 59, 31.7, 44, 56, 51, 1.90),
    ("Atria", 16, 48, 39.9, -69, 1, 40, 1.91),
    ("Alhena", 6, 37, 42.7, 16, 23, 57, 1.93),
    ("Peacock", 20, 25, 38.9, -56, 44, 6, 1.94),
    ("Alsephina", 8, 44, 42.2, -54, 42, 30, 1.96),
    ("Polaris", 2, 31, 49.1, 89, 15, 51, 1.98),
    ("Mirzam", 6, 22, 42.0, -17, 57, 21, 1.98),
    ("Alphard", 9, 27, 35.5, -8, 39, 31, 1.99),
    ("Hamal", 2, 7, 10.4, 23, 27, 45, 2.00),
    ("Diphda", 0, 43, 35.1, -17, 59, 12, 2.04),
    ("Nunki", 18, 55, 15.9, -26, 17, 48, 2.05),
    ("Mirach", 1, 9, 43.9, 35, 37, 14, 2.05),
    ("Menkent", 14, 6, 41.0, -36, 22, 11, 2.06),
    ("Rasalhague", 17, 34, 56.1, 12, 33, 36, 2.07),
    ("Kochab", 14, 50, 42.3, 74, 9, 20, 2.08),
    ("Algieba", 10, 19, 58.1, 19, 50, 29, 2.08),
    ("Saiph", 5, 47, 45.4, -9, 40, 11, 2.09),
    ("Almach", 2, 3, 54.0, 42, 19, 47, 2.10),
    ("Tiaki", 22, 42, 40.1, -46, 53, 5, 2.11),
    ("Algol", 3, 8, 10.1, 40, 57, 20, 2.12),
    ("Denebola", 11, 49, 3.6, 14, 34, 19, 2.14),
    ("Muhlifain", 12, 41, 31.1, -48, 57, 35, 2.17),
    ("Suhail", 9, 7, 59.8, -43, 25, 57, 2.21),
    ("Aspidiske", 9, 17, 5.6, -59, 16, 31, 2.21),
    ("Sadr", 20, 22, 13.7, 40, 15, 24, 2.23),
    ("Eltanin", 17, 56, 36.4, 51, 29, 20, 2.23),
    ("Mintaka", 5, 32, 0.4, -0.0, 17, 57, 2.23),
    ("Alphecca", 15, 34, 41.3, 26, 42, 53, 2.23),
    ("Mizar", 13, 23, 55.5, 54, 55, 31, 2.23),
    ("Caph", 0, 9, 10.7, 59, 8, 59, 2.27),
    ("Larawag", 16, 50, 9.8, -34, 17, 35, 2.29),
    ("Dschubba", 16, 0, 20.0, -22, 37, 18, 2.29),
    ("Alpha Lupi", 14, 41, 55.7, -47, 23, 18, 2.30),
    ("Merak", 11, 1, 50.1, 56, 22, 57, 2.37),
    ("Izar", 14, 44, 59.2, 27, 4, 27, 2.37),
    ("Ankaa", 0, 26, 17.0, -42, 18, 22, 2.39),
    ("Girtab", 17, 42, 29.0, -39, 1, 48, 2.39),
    ("Enif", 21, 44, 11.2, 9, 52, 30, 2.39),
    ("Scheat", 23, 3, 46.5, 28, 4, 58, 2.42),
    ("Sabik", 17, 10, 22.7, -15, 43, 30, 2.43),
    ("Alderamin", 21, 18, 34.8, 62, 35, 8, 2.45),
    ("Aludra", 7, 24, 5.7, -29, 18, 11, 2.45),
    ("Markeb", 9, 22, 7.9, -55, 0, 37, 2.50),
    ("Menkar", 3, 2, 16.8, 4, 5, 23, 2.53),
    ("Markab", 23, 4, 45.7, 15, 12, 19, 2.48),
    ("Navi", 0, 56, 42.5, 60, 43, 0, 2.47),
    ("Aljanah", 20, 46, 12.7, 33, 58, 13, 2.48),
    ("Zosma", 11, 14, 6.5, 20, 31, 25, 2.56),
    ("Zeta Ophiuchi", 16, 37, 9.5, -10, 34, 1, 2.56),
    ("Arneb", 5, 32, 43.8, -17, 49, 20, 2.58),
    ("Gienah", 12, 15, 48.4, -17, 32, 31, 2.59),
    ("Ascella", 19, 2, 36.8, -29, 52, 49, 2.60),
    ("Zubeneschamali", 15, 17, 0.4, -9, 22, 58, 2.61),
    ("Mahasim", 5, 59, 43.3, 37, 12, 45, 2.62),
    ("Acrab", 16, 5, 26.2, -19, 48, 19, 2.62),
    ("Unukalhai", 15, 44, 16.1, 6, 25, 32, 2.63),
    ("Sheratan", 1, 54, 38.4, 20, 48, 29, 2.64),
    ("Kraz", 12, 34, 23.4, -23, 23, 48, 2.65),
    ("Phact", 5, 39, 39.0, -34, 4, 26, 2.65),
    ("Muphrid", 13, 54, 41.1, 18, 23, 51, 2.68),
    ("Hassaleh", 4, 56, 59.6, 33, 9, 58, 2.69),
    ("Lesath", 17, 30, 46.1, -37, 17, 45, 2.69),
    ("Alpha Muscae", 12, 37, 11.0, -69, 8, 8, 2.69),
    ("Mu Velorum", 10, 46, 46.2, -49, 25, 12, 2.69),
    ("Ruchbah", 1, 25, 49.4, 60, 14, 7, 2.68),
    ("Porrima", 12, 41, 39.6, -1, 26, 58, 2.74),
    ("Yed Prior", 16, 14, 21.0, -3, 41, 40, 2.74),
    ("Zubenelgenubi", 14, 50, 52.7, -16, 2, 30, 2.75),
    ("Theta Carinae", 10, 42, 57.2, -64, 23, 46, 2.76),
    ("Cebalrai", 17, 43, 28.4, 4, 34, 3, 2.77),
    ("Cursa", 5, 7, 51.0, -5, 5, 11, 2.78),
    ("Imai", 12, 15, 8.7, -58, 44, 56, 2.79),
    ("Kaus Media", 18, 20, 59.6, -29, 49, 41, 2.70),
    ("Tarazed", 19, 46, 15.6, 10, 36, 48, 2.72),
    ("Kaus Borealis", 18, 27, 58.4, -25, 25, 18, 2.81),
    ("Beta Hydri", 0, 25, 45.1, -77, 15, 15, 2.80),
    ("Nihal", 5, 28, 14.7, -20, 45, 44, 2.84),
    ("Vindemiatrix", 13, 2, 10.6, 10, 57, 33, 2.83),
    ("Algenib", 0, 13, 14.2, 15, 11, 1, 2.83),
    ("Beta Trianguli Australis", 15, 55, 8.6, -63, 25, 51, 2.85),
    ("Zeta Persei", 3, 54, 7.9, 31, 53, 1, 2.85),
    ("Deneb Algedi", 21, 47, 2.4, -16, 7, 38, 2.85),
    ("Alpha Hydri", 1, 58, 46.2, -61, 34, 11, 2.86),
    ("Alpha Tucanae", 22, 18, 30.2, -60, 15, 35, 2.86),
    ("Alcyone", 3, 47, 29.1, 24, 6, 18, 2.87),
    ("Fawaris", 19, 44, 58.5, 45, 7, 51, 2.87),
    ("Mu Geminorum", 6, 22, 57.5, 22, 30, 49, 2.87),
    ("Sadalsuud", 21, 31, 33.5, -5, 34, 16, 2.87),
    ("Acamar", 2, 58, 15.7, -40, 18, 17, 2.88),
    ("Gomeisa", 7, 27, 9.1, 8, 17, 22, 2.89),
    ("Epsilon Persei", 3, 57, 51.2, 40, 0, 37, 2.89),
    ("Cor Caroli", 12, 56, 1.7, 38, 19, 6, 2.89),
    ("Pi Scorpii", 15, 58, 51.1, -26, 6, 51, 2.89),
    ("Gamma Trianguli Australis", 15, 18, 54.6, -68, 40, 47, 2.89),
    ("Algorab", 12, 29, 51.9, -16, 30, 55, 2.95),
    ("Alpha Arae", 17, 31, 50.7, -49, 52, 20, 2.95),
    ("Minkar", 12, 10, 7.5, -22, 37, 11, 3.02),
    ("Epsilon Leonis", 9, 45, 51.1, 23, 46, 27, 2.98),
    ("Mebsuta", 6, 43, 55.9, 25, 7, 52, 2.98),
    ("Xamidimura", 16, 51, 52.2, -38, 2, 39, 2.98),
    ("Gamma Boötis", 14, 32, 4.7, 38, 18, 28, 3.04),
    ("Mira", 2, 19, 20.8, -2, 58, 39, 3.04),
    ("Almaaz", 5, 1, 58.1, 43, 49, 24, 3.03),
    ("Aldhanab", 21, 53, 55.7, -37, 21, 54, 3.00),
    ("Pherkad", 15, 20, 43.7, 71, 50, 2, 3.00),
    ("Delta Persei", 3, 42, 55.4, 47, 47, 15, 3.01),
    ("Albireo", 19, 30, 43.3, 27, 57, 35, 3.05),
    ("Alfirk", 21, 28, 39.6, 70, 33, 38, 3.23),
    ("Sulafat", 18, 58, 56.6, 32, 41, 22, 3.25),
    ("Epsilon Ophiuchi", 16, 18, 19.2, -4, 41, 33, 3.24),
    ("Errai", 23, 39, 20.8, 77, 37, 55, 3.21),
    ("Meissa", 5, 35, 8.3, 9, 56, 3, 3.39),
    ("Segin", 1, 54, 23.8, 63, 40, 22, 3.37),
    ("Chertan", 11, 14, 14.0, 15, 25, 46, 3.32),
    ("Megrez", 12, 15, 25.6, 57, 1, 57, 3.31),
    ("Rasalgethi", 17, 14, 38.9, 14, 23, 25, 3.35),
    ("Sheliak", 18, 50, 4.8, 33, 21, 46, 3.45),
    ("Adhafera", 10, 16, 41.3, 23, 25, 2, 3.43),
    ("Mothallah", 1, 53, 4.9, 29, 34, 44, 3.41),
    ("Gamma Persei", 3, 4, 47.8, 53, 30, 23, 2.93),
    ("Tarf", 8, 16, 30.9, 9, 11, 8, 3.53),
    ("Al Jabhah", 10, 7, 19.6, 16, 45, 46, 3.48),
    ("Alpheratz", 0, 8, 23.3, 29, 5, 26, 2.06),
    ("Schedar", 0, 40, 30.4, 56, 32, 14, 2.24),
    ("Naos", 8, 3, 35.1, -40, 0, 11, 2.25),
    ("Epsilon Centauri", 13, 39, 53.3, -53, 27, 59, 2.30),
    ("Eta Centauri", 14, 35, 30.4, -42, 9, 28, 2.31),
    ("Phecda", 11, 53, 49.8, 53, 41, 41, 2.44),
    ("Zeta Centauri", 13, 55, 32.4, -47, 17, 18, 2.55),
    ("Delta Centauri", 12, 8, 21.5, -50, 43, 21, 2.57),
    ("Beta Lupi", 14, 58, 31.9, -43, 8, 2, 2.68),
    ("Pi Puppis", 7, 17, 8.6, -37, 5, 51, 2.70),
    ("Kornephoros", 16, 30, 13.2, 21, 29, 23, 2.77),
    ("Gamma Lupi", 15, 35, 8.4, -41, 10, 0, 2.78),
    ("Zeta Herculis", 16, 41, 17.2, 31, 36, 10, 2.81),
    ("Tureis", 8, 7, 32.6, -24, 18, 16, 2.81),
    ("Tau Scorpii", 16, 35, 53.0, -28, 12, 58, 2.82),
    ("Beta Arae", 17, 25, 18.0, -55, 31, 48, 2.85),
    ("Alniyat", 16, 21, 11.3, -25, 35, 34, 2.89),
    ("Albaldah", 19, 9, 45.8, -21, 1, 25, 2.89),
    ("Sadalmelik", 22, 5, 47.0, -0.0, 19, 12, 2.95),
    ("Okab", 19, 5, 24.6, 13, 51, 49, 2.99),
    ("Tianguan", 5, 37, 38.7, 21, 8, 33, 3.00),
    ("Skat", 22, 54, 39.0, -15, 49, 15, 3.27),
    ("Wasat", 7, 20, 7.4, 21, 58, 56, 3.53),
]


def _dec_to_deg(d, m, s):
    # copysign keeps the sign of -0.0, used for stars just south of the
    # celestial equator (e.g. Mintaka at -0d 17' 57").
    sign = math.copysign(1.0, d)
    return float(d) + sign * (m / 60.0 + s / 3600.0)


def _ra_to_deg(h, m, s):
    return (h + m / 60.0 + s / 3600.0) * 15.0


STARS = [
    Star(name, _ra_to_deg(h, m, s), _dec_to_deg(d, dm, ds), mag)
    for (name, h, m, s, d, dm, ds, mag) in _RAW
]

_BY_NAME = {s.name: s for s in STARS}


def get_star(name):
    """Return the Star with the given traditional name, or None."""
    return _BY_NAME.get(name)


def brightest(limit=None):
    """Return stars ordered by increasing magnitude (brightest first)."""
    ordered = sorted(STARS, key=lambda s: s.mag)
    return ordered[:limit] if limit is not None else ordered


def find(prefix):
    """Return stars whose name starts with the given prefix (case-insensitive)."""
    p = prefix.lower()
    return [s for s in STARS if s.name.lower().startswith(p)]

"""Constellation stick figures built from catalog star names.

Each figure is a list of polylines; each polyline is a sequence of star
names from :mod:`starcart.catalog`.  Only well-known asterisms whose stars
are all in the bright-star catalog are included, so every name resolves.
"""

from . import catalog

__all__ = ["FIGURES", "segments"]

FIGURES = {
    "Orion": [
        ["Betelgeuse", "Meissa", "Bellatrix"],
        ["Betelgeuse", "Alnitak", "Saiph", "Rigel", "Mintaka", "Bellatrix"],
        ["Alnitak", "Alnilam", "Mintaka"],
    ],
    "Ursa Major": [
        ["Alkaid", "Mizar", "Alioth", "Megrez", "Dubhe", "Merak", "Phecda",
         "Megrez"],
    ],
    "Ursa Minor": [["Polaris", "Kochab", "Pherkad"]],
    "Cassiopeia": [["Caph", "Schedar", "Navi", "Ruchbah", "Segin"]],
    "Cygnus": [
        ["Deneb", "Sadr", "Albireo"],
        ["Aljanah", "Sadr", "Fawaris"],
    ],
    "Lyra": [["Vega", "Sheliak", "Sulafat", "Vega"]],
    "Aquila": [["Tarazed", "Altair", "Okab"]],
    "Taurus": [
        ["Aldebaran", "Elnath"],
        ["Aldebaran", "Tianguan"],
    ],
    "Gemini": [
        ["Castor", "Pollux", "Wasat", "Alhena"],
        ["Castor", "Mebsuta", "Mu Geminorum"],
    ],
    "Auriga": [["Capella", "Menkalinan", "Mahasim", "Elnath", "Hassaleh",
                "Almaaz", "Capella"]],
    "Canis Major": [["Mirzam", "Sirius", "Adhara", "Wezen", "Aludra"],
                    ["Wezen", "Sirius"]],
    "Leo": [
        ["Regulus", "Algieba", "Adhafera"],
        ["Regulus", "Chertan", "Denebola", "Zosma", "Algieba"],
    ],
    "Pegasus / Andromeda": [
        ["Markab", "Scheat", "Alpheratz", "Algenib", "Markab"],
        ["Markab", "Enif"],
        ["Alpheratz", "Mirach", "Almach"],
    ],
    "Perseus": [["Mirfak", "Algol"], ["Mirfak", "Delta Persei",
                                       "Epsilon Persei", "Zeta Persei"],
                ["Mirfak", "Gamma Persei"]],
    "Scorpius": [
        ["Acrab", "Dschubba", "Pi Scorpii"],
        ["Dschubba", "Alniyat", "Antares", "Tau Scorpii", "Larawag",
         "Xamidimura", "Sargas", "Girtab", "Shaula", "Lesath"],
    ],
    "Sagittarius": [
        ["Kaus Australis", "Kaus Media", "Kaus Borealis", "Nunki",
         "Ascella", "Kaus Australis"],
        ["Nunki", "Albaldah"],
    ],
    "Crux": [["Acrux", "Gacrux"], ["Mimosa", "Imai"]],
    "Centaurus": [["Rigil Kentaurus", "Hadar", "Epsilon Centauri",
                   "Zeta Centauri", "Menkent"],
                  ["Epsilon Centauri", "Muhlifain", "Delta Centauri"]],
    "Corvus": [["Minkar", "Gienah", "Algorab", "Kraz", "Minkar"]],
    "Bootes": [["Arcturus", "Izar", "Gamma Bo\u00f6tis"],
               ["Arcturus", "Muphrid"]],
    "Hercules": [["Kornephoros", "Zeta Herculis"]],
    "Aries": [["Hamal", "Sheratan"]],
}


def segments():
    """Yield ``(figure, star_a, star_b)`` for every stick-figure segment."""
    for fig, lines in sorted(FIGURES.items()):
        for line in lines:
            for a, b in zip(line, line[1:]):
                yield fig, catalog.get_star(a), catalog.get_star(b)

#!/usr/bin/env python3
"""
Family History Map Generator
Creates an interactive HTML map showing where ancestors lived over time,
using data from a GEDCOM file.

Usage: python3 generate_map.py <gedcom_file> [root_person_xref]
"""

import hashlib
import json
import math
import os
import re
import sys
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

import folium
from folium.plugins import MarkerCluster

from ged_parser import (
    Individual, Family, parse_gedcom, get_all_ancestors,
    get_parents, extract_year
)
from analyze_ethnicity import classify_country, normalize_place

# ---------------------------------------------------------------------------
# Coordinate lookup — comprehensive built-in dictionary for county/region
# level resolution. No external API calls needed.
# ---------------------------------------------------------------------------

# Country-level centroids
COUNTRY_COORDS = {
    "England": (52.0, -1.5),
    "Scotland": (56.5, -4.0),
    "Ireland": (53.4, -8.2),
    "Wales": (52.1, -3.8),
    "Sweden": (59.0, 15.0),
    "Denmark": (56.0, 10.0),
    "Norway": (62.0, 10.0),
    "Germany": (51.0, 10.0),
    "France": (46.6, 2.2),
    "Netherlands": (52.2, 5.3),
    "Belgium": (50.8, 4.4),
    "Switzerland": (47.0, 8.0),
    "Italy": (43.0, 12.0),
    "Spain": (40.0, -4.0),
    "Portugal": (39.5, -8.0),
    "Bohemia": (49.8, 15.5),
    "Poland": (52.0, 20.0),
    "Finland": (64.0, 26.0),
    "Iceland": (65.0, -18.0),
    "Canada": (56.0, -106.0),
    "United States": (39.0, -98.0),
    "Colonial America (British)": (38.0, -77.0),
    "Colonial America (Dutch)": (40.7, -74.0),
    "Colonial America (Swedish)": (39.7, -75.5),
    "Colonial America (French)": (46.0, -73.0),
}

# County/region-level coordinates for detailed placement
REGION_COORDS = {
    # ---- ENGLISH COUNTIES ----
    "kent": (51.25, 0.7),
    "essex": (51.75, 0.6),
    "suffolk": (52.2, 1.2),
    "norfolk": (52.65, 1.0),
    "devon": (50.7, -3.5),
    "devonshire": (50.7, -3.5),
    "somerset": (51.1, -3.0),
    "dorset": (50.75, -2.3),
    "wiltshire": (51.3, -1.9),
    "wilts": (51.3, -1.9),
    "hampshire": (51.05, -1.3),
    "hants": (51.05, -1.3),
    "sussex": (50.9, -0.3),
    "east sussex": (50.9, 0.2),
    "west sussex": (50.9, -0.5),
    "surrey": (51.25, -0.38),
    "berkshire": (51.45, -1.2),
    "berks": (51.45, -1.2),
    "oxfordshire": (51.75, -1.25),
    "oxon": (51.75, -1.25),
    "buckinghamshire": (51.8, -0.8),
    "bucks": (51.8, -0.8),
    "hertfordshire": (51.8, -0.2),
    "herts": (51.8, -0.2),
    "middlesex": (51.5, -0.35),
    "london": (51.5, -0.12),
    "greater london": (51.5, -0.12),
    "cambridgeshire": (52.2, 0.1),
    "cambs": (52.2, 0.1),
    "bedfordshire": (52.05, -0.45),
    "beds": (52.05, -0.45),
    "huntingdonshire": (52.3, -0.18),
    "hunts": (52.3, -0.18),
    "northamptonshire": (52.25, -0.9),
    "northants": (52.25, -0.9),
    "leicestershire": (52.65, -1.15),
    "leics": (52.65, -1.15),
    "leicester": (52.63, -1.13),
    "rutland": (52.65, -0.7),
    "nottinghamshire": (53.1, -1.1),
    "nottingham": (52.95, -1.15),
    "notts": (53.1, -1.1),
    "lincolnshire": (53.2, -0.3),
    "lincs": (53.2, -0.3),
    "yorkshire": (53.9, -1.5),
    "yorks": (53.9, -1.5),
    "york": (53.96, -1.08),
    "east riding": (53.85, -0.6),
    "west riding": (53.8, -1.8),
    "north riding": (54.3, -1.3),
    "lancashire": (53.8, -2.6),
    "lancs": (53.8, -2.6),
    "lancaster": (54.05, -2.8),
    "cheshire": (53.2, -2.6),
    "shropshire": (52.6, -2.7),
    "salop": (52.6, -2.7),
    "staffordshire": (52.8, -2.0),
    "staffs": (52.8, -2.0),
    "warwickshire": (52.3, -1.6),
    "worcestershire": (52.2, -2.2),
    "worcs": (52.2, -2.2),
    "herefordshire": (52.1, -2.7),
    "gloucestershire": (51.85, -2.2),
    "gloucs": (51.85, -2.2),
    "gloucester": (51.87, -2.24),
    "cornwall": (50.3, -5.0),
    "cumberland": (54.7, -3.1),
    "westmorland": (54.4, -2.7),
    "durham": (54.75, -1.6),
    "northumberland": (55.2, -2.0),
    "derbyshire": (53.1, -1.5),
    "derbys": (53.1, -1.5),
    # ---- SCOTTISH REGIONS ----
    "midlothian": (55.9, -3.1),
    "edinburgh": (55.95, -3.19),
    "fife": (56.3, -3.2),
    "perthshire": (56.6, -3.8),
    "perth": (56.39, -3.43),
    "aberdeenshire": (57.2, -2.5),
    "aberdeen": (57.15, -2.1),
    "inverness": (57.5, -4.2),
    "inverness-shire": (57.5, -4.2),
    "ayrshire": (55.5, -4.6),
    "ayershire": (55.5, -4.6),
    "ayr": (55.46, -4.63),
    "lanarkshire": (55.7, -3.8),
    "renfrewshire": (55.83, -4.5),
    "stirlingshire": (56.1, -3.9),
    "stirling": (56.12, -3.94),
    "dumfriesshire": (55.2, -3.4),
    "dumfries": (55.07, -3.6),
    "roxburghshire": (55.5, -2.7),
    "berwickshire": (55.8, -2.5),
    "angus": (56.7, -2.9),
    "forfar": (56.65, -2.88),
    "forfarshire": (56.7, -2.9),
    "argyll": (56.4, -5.4),
    "argyllshire": (56.4, -5.4),
    "argyle": (56.4, -5.4),
    "banffshire": (57.5, -2.9),
    "caithness": (58.4, -3.3),
    "clackmannanshire": (56.15, -3.75),
    "dunbartonshire": (56.0, -4.5),
    "east lothian": (55.95, -2.75),
    "kinross-shire": (56.2, -3.4),
    "kirkcudbrightshire": (55.0, -4.0),
    "morayshire": (57.5, -3.3),
    "moray": (57.5, -3.3),
    "nairnshire": (57.6, -3.9),
    "orkney": (59.0, -3.0),
    "peeblesshire": (55.6, -3.2),
    "ross and cromarty": (57.7, -5.0),
    "selkirkshire": (55.55, -2.85),
    "shetland": (60.4, -1.2),
    "sutherland": (58.2, -4.8),
    "west lothian": (55.9, -3.5),
    "wigtownshire": (54.9, -4.8),
    # ---- IRISH COUNTIES ----
    "dublin": (53.35, -6.26),
    "cork": (51.9, -8.47),
    "galway": (53.27, -9.05),
    "kerry": (52.05, -9.8),
    "limerick": (52.66, -8.63),
    "tipperary": (52.47, -7.86),
    "waterford": (52.26, -7.1),
    "wexford": (52.33, -6.46),
    "kilkenny": (52.65, -7.25),
    "donegal": (54.65, -8.11),
    "mayo": (53.8, -9.5),
    "clare": (52.84, -8.98),
    "antrim": (54.72, -6.21),
    "armagh": (54.35, -6.65),
    "down": (54.33, -5.72),
    "tyrone": (54.6, -7.3),
    "derry": (55.0, -7.3),
    "londonderry": (55.0, -7.3),
    "fermanagh": (54.35, -7.6),
    "louth": (53.85, -6.5),
    "meath": (53.6, -6.65),
    "westmeath": (53.53, -7.34),
    "offaly": (53.23, -7.7),
    "laois": (52.86, -7.56),
    "carlow": (52.68, -6.83),
    "wicklow": (52.98, -6.37),
    "kildare": (53.16, -6.91),
    "longford": (53.73, -7.79),
    "roscommon": (53.63, -8.19),
    "sligo": (54.27, -8.47),
    "leitrim": (54.11, -8.0),
    "cavan": (53.99, -7.36),
    "monaghan": (54.25, -6.97),
    # ---- WELSH COUNTIES ----
    "glamorgan": (51.5, -3.5),
    "monmouthshire": (51.73, -3.0),
    "carmarthenshire": (51.85, -4.3),
    "pembrokeshire": (51.8, -4.9),
    "montgomeryshire": (52.6, -3.4),
    "denbighshire": (53.1, -3.4),
    "flintshire": (53.2, -3.15),
    "caernarfonshire": (53.0, -4.3),
    "cardiganshire": (52.2, -3.9),
    "breconshire": (51.95, -3.4),
    "radnorshire": (52.25, -3.4),
    "merionethshire": (52.75, -3.9),
    "anglesey": (53.25, -4.35),
    # ---- SWEDISH REGIONS (LÄN) ----
    "skaraborg": (58.4, 13.8),
    "skaraborgs": (58.4, 13.8),
    "gotland": (57.5, 18.5),
    "västmanland": (59.7, 16.2),
    "vasrmanland": (59.7, 16.2),
    "vastmanland": (59.7, 16.2),
    "örebro": (59.3, 15.2),
    "orebro": (59.3, 15.2),
    "malmöhus": (55.6, 13.0),
    "malmohus": (55.6, 13.0),
    "kristianstad": (56.0, 14.2),
    "stockholm": (59.33, 18.07),
    "uppsala": (59.86, 17.64),
    "södermanland": (59.0, 16.5),
    "östergötland": (58.4, 15.6),
    "jönköping": (57.8, 14.2),
    "kronoberg": (56.9, 14.8),
    "kalmar": (56.66, 16.36),
    "blekinge": (56.2, 15.0),
    "halland": (56.9, 12.8),
    "västra götaland": (58.3, 12.8),
    "värmland": (59.7, 13.5),
    "dalarna": (61.0, 14.5),
    "gävleborg": (60.7, 16.5),
    "västernorrland": (63.0, 17.5),
    "jämtland": (63.2, 14.6),
    "västerbotten": (64.5, 19.0),
    "norrbotten": (66.0, 20.0),
    "skåne": (55.9, 13.6),
    "skinnskatteberg": (59.83, 15.7),
    "skinnskatteberg(u)": (59.83, 15.7),
    "kopparberg": (60.5, 15.0),
    "älvsborg": (58.2, 12.5),
    "alvsborg": (58.2, 12.5),
    # ---- DANISH REGIONS ----
    "hjørring": (57.46, 9.98),
    "hjorring": (57.46, 9.98),
    "hjrrng": (57.46, 9.98),
    "viborg": (56.45, 9.4),
    "aalborg": (57.05, 9.92),
    "ribe": (55.33, 8.77),
    "ringkøbing": (56.09, 8.02),
    "randers": (56.46, 10.04),
    "thisted": (56.96, 8.69),
    "aarhus": (56.15, 10.21),
    "vejle": (55.71, 9.54),
    "odense": (55.4, 10.39),
    "svendborg": (55.06, 10.61),
    "soro": (55.43, 11.56),
    "praesto": (55.12, 12.08),
    "copenhagen": (55.68, 12.57),
    "bornholm": (55.15, 14.92),
    "frederiksborg": (55.93, 12.3),
    "holbaek": (55.72, 11.71),
    "maribo": (54.77, 11.5),
    "sindal": (57.47, 10.2),
    "hvetbo herred": (57.2, 9.7),
    "saltum sogn": (57.23, 9.7),
    "børglum herred": (57.3, 10.0),
    "hids herred": (56.3, 9.4),
    # ---- NORWEGIAN REGIONS ----
    "akershus": (59.9, 11.0),
    "østfold": (59.3, 11.3),
    "buskerud": (60.0, 9.5),
    "vestfold": (59.3, 10.4),
    "telemark": (59.4, 8.7),
    "rogaland": (58.8, 5.7),
    "hordaland": (60.3, 6.0),
    "bergen": (60.39, 5.32),
    "sogn og fjordane": (61.5, 6.5),
    "trondheim": (63.43, 10.39),
    "nordland": (67.0, 14.5),
    # ---- GERMAN REGIONS ----
    "bayern": (48.8, 11.5),
    "bavaria": (48.8, 11.5),
    "baden": (48.5, 8.2),
    "baden-württemberg": (48.5, 9.0),
    "baden württemberg": (48.5, 9.0),
    "baden-wuerttemberg": (48.5, 9.0),
    "württemberg": (48.5, 9.2),
    "hessen": (50.7, 9.0),
    "hesse": (50.7, 9.0),
    "niedersachsen": (52.8, 9.8),
    "lower saxony": (52.8, 9.8),
    "nordrhein-westfalen": (51.5, 7.5),
    "rheinland": (50.5, 7.0),
    "rheinland-pfalz": (50.0, 7.5),
    "sachsen": (51.0, 13.5),
    "saxony": (51.0, 13.5),
    "thüringen": (50.9, 11.0),
    "thuringia": (50.9, 11.0),
    "brandenburg": (52.4, 13.0),
    "mecklenburg": (53.7, 12.0),
    "schleswig-holstein": (54.5, 9.5),
    "pommern": (54.0, 15.0),
    "prussia": (52.5, 13.4),
    "preussen": (52.5, 13.4),
    "westfalen": (51.9, 7.6),
    "westphalia": (51.9, 7.6),
    "hannover": (52.37, 9.73),
    "hanover": (52.37, 9.73),
    "palatinate": (49.4, 8.2),
    "pfalz": (49.4, 8.2),
    "deutschland": (51.0, 10.0),
    "bayern lande": (48.8, 11.5),
    # ---- FRENCH REGIONS ----
    "normandie": (49.0, 0.0),
    "normandy": (49.0, 0.0),
    "basse-normandie": (48.8, -0.9),
    "haute-normandie": (49.5, 1.0),
    "bretagne": (48.2, -3.0),
    "brittany": (48.2, -3.0),
    "île-de-france": (48.8, 2.3),
    "picardie": (49.9, 2.8),
    "champagne": (48.8, 4.0),
    "artois": (50.4, 2.7),
    "flanders": (50.8, 2.5),
    "flandre": (50.8, 2.5),
    "aquitaine": (44.5, -0.6),
    "languedoc": (43.6, 3.9),
    "provence": (43.7, 6.0),
    "auvergne": (45.7, 3.1),
    "bourgogne": (47.0, 4.5),
    "burgundy": (47.0, 4.5),
    "alsace": (48.5, 7.5),
    "lorraine": (48.7, 6.2),
    "poitou": (46.6, -0.3),
    "touraine": (47.4, 0.7),
    "ardennes": (49.8, 4.6),
    "allier": (46.4, 3.2),
    "dauphiné": (45.2, 5.7),
    "dauphine": (45.2, 5.7),
    "savoie": (45.5, 6.5),
    "savoy": (45.5, 6.5),
    # ---- DUTCH REGIONS ----
    "south holland": (52.0, 4.4),
    "zuid-holland": (52.0, 4.4),
    "north holland": (52.7, 4.8),
    "noord-holland": (52.7, 4.8),
    "utrecht": (52.1, 5.1),
    "gelderland": (52.0, 5.9),
    "overijssel": (52.4, 6.3),
    "friesland": (53.1, 5.8),
    "groningen": (53.2, 6.6),
    "drenthe": (52.9, 6.6),
    "zeeland": (51.5, 3.8),
    "north brabant": (51.5, 5.1),
    "limburg": (51.2, 5.9),
    "flevoland": (52.5, 5.5),
    # ---- ITALIAN REGIONS ----
    "torino": (45.07, 7.69),
    "turin": (45.07, 7.69),
    "piedmont": (45.1, 7.7),
    "piemonte": (45.1, 7.7),
    "lombardia": (45.5, 9.9),
    "lombardy": (45.5, 9.9),
    "veneto": (45.4, 11.9),
    "toscana": (43.4, 11.2),
    "tuscany": (43.4, 11.2),
    "emilia-romagna": (44.5, 11.3),
    # Specific Vaudois towns
    "angrogna": (44.82, 7.22),
    "angrogne": (44.82, 7.22),
    "pramollo": (44.88, 7.18),
    "prarustin": (44.88, 7.24),
    "prarostino": (44.88, 7.24),
    "torre pellice": (44.82, 7.23),
    "san giovanni": (44.86, 7.23),
    "st. jean": (44.86, 7.23),
    "rora": (44.8, 7.18),
    "villar pellice": (44.8, 7.15),
    "bobbio pellice": (44.78, 7.12),
    "luserna": (44.81, 7.25),
    # ---- BELGIAN REGIONS ----
    "antwerpen": (51.22, 4.4),
    "antwerp": (51.22, 4.4),
    "brabant": (50.85, 4.35),
    # ---- US STATES ----
    "utah": (39.3, -111.7),
    "salt lake": (40.76, -111.89),
    "sanpete": (39.37, -111.58),
    "san juan": (37.62, -109.53),
    "cache": (41.74, -111.74),
    "weber": (41.26, -111.95),
    "davis": (40.99, -111.93),
    "massachusetts": (42.37, -71.1),
    "virginia": (37.43, -79.2),
    "pennsylvania": (41.2, -77.2),
    "new york": (43.0, -75.0),
    "connecticut": (41.6, -72.7),
    "maryland": (39.05, -76.6),
    "new jersey": (40.06, -74.4),
    "rhode island": (41.58, -71.5),
    "new hampshire": (43.2, -71.6),
    "vermont": (44.56, -72.58),
    "maine": (45.25, -69.45),
    "delaware": (39.16, -75.52),
    "north carolina": (35.76, -79.02),
    "south carolina": (34.0, -81.03),
    "georgia": (32.17, -82.9),
    "tennessee": (35.52, -86.58),
    "kentucky": (37.84, -84.27),
    "ohio": (40.42, -82.91),
    "indiana": (40.27, -86.13),
    "illinois": (40.63, -89.4),
    "michigan": (44.31, -84.72),
    "wisconsin": (43.78, -88.79),
    "minnesota": (46.73, -94.69),
    "iowa": (42.01, -93.21),
    "missouri": (38.57, -92.6),
    "idaho": (44.07, -114.74),
    "california": (36.78, -119.42),
    "oregon": (43.8, -120.55),
    "washington": (47.75, -120.74),
    "nebraska": (41.49, -99.9),
    "colorado": (39.55, -105.78),
    "montana": (46.88, -110.36),
    "wyoming": (43.08, -107.29),
    "arizona": (34.05, -111.09),
    "nevada": (38.8, -116.42),
    "texas": (31.97, -99.9),
    "alabama": (32.32, -86.9),
    "mississippi": (32.35, -89.4),
    "arkansas": (35.2, -91.83),
    "louisiana": (30.98, -91.96),
    "florida": (28.11, -81.6),
    "west virginia": (38.6, -80.45),
    # Colonial American regions
    "plymouth": (41.96, -70.67),
    "norfolk": (36.85, -76.29),  # Virginia context
    "essex county": (42.63, -70.79),  # Massachusetts context
    # ---- SWISS REGIONS ----
    "zurich": (47.37, 8.54),
    "bern": (46.95, 7.45),
    "basel": (47.56, 7.59),
    "geneva": (46.2, 6.15),
    # ---- MISC ----
    "jersey": (49.21, -2.13),
    "channel islands": (49.21, -2.13),
    "guernsey": (49.45, -2.54),
    "isle of man": (54.24, -4.55),
    "bermuda": (32.3, -64.78),
    "barbados": (13.19, -59.54),
    "jamaica": (18.1, -77.3),
    "antigua": (17.06, -61.8),
}


def deterministic_jitter(place: str, scale: float = 0.3) -> Tuple[float, float]:
    """
    Generate deterministic jitter for a place string so the same place
    always gets the same offset but different places spread out.
    """
    h = hashlib.md5(place.encode()).hexdigest()
    lat_jitter = (int(h[:8], 16) / 0xFFFFFFFF - 0.5) * scale
    lon_jitter = (int(h[8:16], 16) / 0xFFFFFFFF - 0.5) * scale
    return lat_jitter, lon_jitter


# US state names for context-aware resolution (lowercase)
US_STATE_NAMES = {
    "alabama", "alaska", "arizona", "arkansas", "california", "colorado",
    "connecticut", "delaware", "florida", "georgia", "hawaii", "idaho",
    "illinois", "indiana", "iowa", "kansas", "kentucky", "louisiana",
    "maine", "maryland", "massachusetts", "michigan", "minnesota",
    "mississippi", "missouri", "montana", "nebraska", "nevada",
    "new hampshire", "new jersey", "new mexico", "new york",
    "north carolina", "south carolina", "north dakota", "south dakota",
    "ohio", "oklahoma", "oregon", "pennsylvania", "rhode island",
    "tennessee", "texas", "utah", "vermont", "virginia", "washington",
    "west virginia", "wisconsin", "wyoming",
    # Territories and historical
    "arizona territory", "utah territory", "dakota territory",
    "oregon territory", "indian territory",
}

# Country identifiers that indicate a US place
US_COUNTRY_TAGS = {
    "united states", "united states of america", "usa", "us",
    "u.s.", "u.s.a.",
    "british colonial america", "colonial america", "british america",
    "province of massachusetts bay", "massachusetts bay colony",
    "plymouth colony",
}


def _is_us_place(parts: List[str]) -> bool:
    """Check if a place's last component indicates it's in the US."""
    if not parts:
        return False
    last = parts[-1].lower().strip().rstrip(">").strip()
    if last in US_COUNTRY_TAGS:
        return True
    # Also check if the last component is itself a US state (no country listed)
    if last in US_STATE_NAMES:
        return True
    return False


def _find_us_state(parts: List[str]) -> Optional[str]:
    """
    Find the US state component in a place string.
    For US places formatted as "City, County, State, Country",
    the state is typically the second-to-last component.
    Search from the end, skipping the country tag.
    """
    for part in reversed(parts):
        key = part.lower().strip().rstrip(">").strip()
        if key in US_STATE_NAMES:
            return key
        # Skip country-level tags
        if key in US_COUNTRY_TAGS:
            continue
    return None


def resolve_place(place: str) -> Optional[Tuple[float, float]]:
    """
    Resolve a GEDCOM place string to coordinates using the built-in dictionaries.
    Uses context-aware matching: for US places, resolves at the state level to
    avoid county names (e.g. "Washington" county) colliding with state entries.
    """
    if not place:
        return None

    cleaned = normalize_place(place)
    parts = [p.strip() for p in cleaned.split(",") if p.strip()]

    if not parts:
        return None

    # --- US places: resolve at the state level ---
    if _is_us_place(parts):
        state = _find_us_state(parts)
        if state and state in REGION_COORDS:
            jlat, jlon = deterministic_jitter(cleaned, 0.4)
            return (REGION_COORDS[state][0] + jlat, REGION_COORDS[state][1] + jlon)
        # Check for US county-level entries that are unambiguous (e.g. "salt lake")
        for part in parts:
            key = part.lower().strip().rstrip(">").strip()
            # Only match county-level if it's NOT also a state name
            if key in REGION_COORDS and key not in US_STATE_NAMES:
                jlat, jlon = deterministic_jitter(cleaned, 0.15)
                return (REGION_COORDS[key][0] + jlat, REGION_COORDS[key][1] + jlon)
        # Fall back to country-level US coords
        country = classify_country(place)
        if country and country in COUNTRY_COORDS:
            jlat, jlon = deterministic_jitter(cleaned, 1.5)
            return (COUNTRY_COORDS[country][0] + jlat, COUNTRY_COORDS[country][1] + jlon)
        return None

    # --- Non-US places: match most specific region available ---
    best_coords = None
    best_specificity = 0

    for i, part in enumerate(parts):
        key = part.lower().strip().rstrip(">").strip()
        if key in REGION_COORDS:
            specificity = len(parts) - i  # earlier parts = more specific
            if specificity > best_specificity:
                best_coords = REGION_COORDS[key]
                best_specificity = specificity

    if best_coords:
        jlat, jlon = deterministic_jitter(cleaned, 0.15)
        return (best_coords[0] + jlat, best_coords[1] + jlon)

    # Fall back to country-level resolution
    country = classify_country(place)
    if country and country in COUNTRY_COORDS:
        jlat, jlon = deterministic_jitter(cleaned, 1.5)
        return (COUNTRY_COORDS[country][0] + jlat, COUNTRY_COORDS[country][1] + jlon)

    return None


# ---------------------------------------------------------------------------
# Color scheme by time period
# ---------------------------------------------------------------------------

def get_era_color(year: Optional[int]) -> str:
    if year is None:
        return "#808080"
    if year < 1500:
        return "#8B0000"
    if year < 1600:
        return "#CC3300"
    if year < 1700:
        return "#FF6600"
    if year < 1800:
        return "#FFB300"
    if year < 1850:
        return "#66BB6A"
    if year < 1900:
        return "#2196F3"
    if year < 1950:
        return "#7B1FA2"
    return "#E91E63"


def get_era_label(year: Optional[int]) -> str:
    if year is None:
        return "Unknown date"
    if year < 1500:
        return "Before 1500"
    if year < 1600:
        return "1500-1599"
    if year < 1700:
        return "1600-1699"
    if year < 1800:
        return "1700-1799"
    if year < 1850:
        return "1800-1849"
    if year < 1900:
        return "1850-1899"
    if year < 1950:
        return "1900-1949"
    return "1950+"


# ---------------------------------------------------------------------------
# Main map generation
# ---------------------------------------------------------------------------

def generate_map(ged_path: str, root_xref: str = "@I1@"):
    print(f"Parsing GEDCOM file: {ged_path}", flush=True)
    individuals, families = parse_gedcom(ged_path)
    print(f"  Found {len(individuals)} individuals, {len(families)} families", flush=True)

    root = individuals[root_xref]
    print(f"  Root person: {root.given_name} {root.surname}", flush=True)

    print("Tracing ancestors...", flush=True)
    all_ancestors = get_all_ancestors(root_xref, individuals, families)
    print(f"  Found {len(all_ancestors)} direct ancestors", flush=True)

    # Resolve coordinates for all ancestor places
    print("Resolving place coordinates...", flush=True)
    coords_map = {}
    resolved = 0
    unresolved = 0
    for indi, gen, frac in all_ancestors:
        for place in [indi.birth_place, indi.death_place]:
            if place and place not in coords_map:
                result = resolve_place(place)
                if result:
                    coords_map[place] = result
                    resolved += 1
                else:
                    unresolved += 1

    print(f"  Resolved {resolved} places, {unresolved} unresolvable", flush=True)

    # Build map centered on the Atlantic to show Europe + Americas
    print("Building map...", flush=True)
    m = folium.Map(location=[45, -30], zoom_start=3, tiles="CartoDB positron")

    # Legend
    legend_html = """
    <div style="position: fixed; bottom: 30px; left: 30px; z-index: 9999;
                background-color: white; padding: 12px 16px; border-radius: 8px;
                border: 2px solid #ccc; font-family: Arial, sans-serif; font-size: 12px;
                box-shadow: 0 2px 6px rgba(0,0,0,0.3);">
    <b style="font-size: 14px;">Time Period</b><br>
    <span style="color: #8B0000;">&#9679;</span> Before 1500<br>
    <span style="color: #CC3300;">&#9679;</span> 1500-1599<br>
    <span style="color: #FF6600;">&#9679;</span> 1600-1699<br>
    <span style="color: #FFB300;">&#9679;</span> 1700-1799<br>
    <span style="color: #66BB6A;">&#9679;</span> 1800-1849<br>
    <span style="color: #2196F3;">&#9679;</span> 1850-1899<br>
    <span style="color: #7B1FA2;">&#9679;</span> 1900-1949<br>
    <span style="color: #E91E63;">&#9679;</span> 1950+<br>
    <span style="color: #808080;">&#9679;</span> Unknown date
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    # Feature groups per era (toggleable layers)
    era_groups = {}
    for era_name in ["Before 1500", "1500-1599", "1600-1699", "1700-1799",
                     "1800-1849", "1850-1899", "1900-1949", "1950+", "Unknown date"]:
        era_groups[era_name] = folium.FeatureGroup(name=era_name)

    migration_group = folium.FeatureGroup(name="Migration Lines", show=False)

    # Add ancestor markers
    plotted = 0
    for indi, gen, frac in all_ancestors:
        if gen == 0:
            continue

        year = extract_year(indi.birth_date) or extract_year(indi.death_date)
        place = indi.birth_place or indi.death_place
        if not place or place not in coords_map:
            continue

        lat, lon = coords_map[place]
        color = get_era_color(year)
        era = get_era_label(year)

        name = f"{indi.given_name} {indi.surname}".strip()
        country = classify_country(place) or "unknown"

        popup_text = (
            f"<b>{name}</b><br>"
            f"Generation {gen}<br>"
            f"Born: {indi.birth_date or '?'}<br>"
            f"Place: {indi.birth_place or '?'}<br>"
            f"Died: {indi.death_date or '?'}<br>"
            f"Death place: {indi.death_place or '?'}<br>"
            f"Origin: {country}"
        )

        radius = max(2, 7 - gen * 0.3)

        marker = folium.CircleMarker(
            location=[lat, lon],
            radius=radius,
            popup=folium.Popup(popup_text, max_width=300),
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.5,
            weight=1,
        )
        era_groups.get(era, era_groups["Unknown date"]).add_child(marker)
        plotted += 1

    # Migration lines between parents and children with different locations
    for indi, gen, frac in all_ancestors:
        if gen == 0:
            continue

        child_place = indi.birth_place or indi.death_place
        if not child_place or child_place not in coords_map:
            continue
        child_coords = coords_map[child_place]

        father, mother = get_parents(indi, individuals, families)
        for parent in [father, mother]:
            if parent is None:
                continue
            parent_place = parent.birth_place or parent.death_place
            if not parent_place or parent_place not in coords_map:
                continue
            parent_coords = coords_map[parent_place]

            # Only draw if locations differ noticeably
            if abs(parent_coords[0] - child_coords[0]) > 0.5 or \
               abs(parent_coords[1] - child_coords[1]) > 0.5:
                year = extract_year(indi.birth_date) or extract_year(parent.death_date)
                color = get_era_color(year)
                line = folium.PolyLine(
                    locations=[list(parent_coords), list(child_coords)],
                    color=color,
                    weight=1.5,
                    opacity=0.35,
                )
                migration_group.add_child(line)

    for group in era_groups.values():
        m.add_child(group)
    m.add_child(migration_group)
    folium.LayerControl(collapsed=False).add_to(m)

    # Title
    max_gen = max(gen for _, gen, _ in all_ancestors)
    title_html = f"""
    <div style="position: fixed; top: 10px; left: 50%; transform: translateX(-50%);
                z-index: 9999; background-color: white; padding: 10px 20px;
                border-radius: 8px; border: 2px solid #333;
                font-family: Arial, sans-serif; box-shadow: 0 2px 6px rgba(0,0,0,0.3);">
    <h3 style="margin: 0;">Family History Map: {root.given_name} {root.surname}</h3>
    <p style="margin: 4px 0 0 0; font-size: 12px; color: #666;">
        {plotted} ancestors plotted across {max_gen} generations
    </p>
    </div>
    """
    m.get_root().html.add_child(folium.Element(title_html))

    output_path = "family_map.html"
    m.save(output_path)
    print(f"\nMap saved to {output_path}", flush=True)
    print(f"  {plotted} ancestors plotted on map", flush=True)

    return output_path


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 generate_map.py <gedcom_file> [root_xref]")
        sys.exit(1)

    ged_path = sys.argv[1]
    root_xref = sys.argv[2] if len(sys.argv) > 2 else "@I1@"
    generate_map(ged_path, root_xref)


if __name__ == "__main__":
    main()

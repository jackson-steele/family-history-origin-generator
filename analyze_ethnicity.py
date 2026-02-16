#!/usr/bin/env python3
"""
Ethnicity Analysis Script
Traces ancestors from a GEDCOM file and estimates ethnic makeup based on
the geographic origins of the deepest known ancestors (leaf nodes).

Usage: python3 analyze_ethnicity.py <gedcom_file> [root_person_xref]
"""

import json
import re
import sys
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

from ged_parser import (
    Individual, Family, parse_gedcom, get_leaf_ancestors,
    get_all_ancestors, get_parents
)

# ---------------------------------------------------------------------------
# Place-to-country normalization
# ---------------------------------------------------------------------------

# Map the last component of a GEDCOM place string to a canonical country
COUNTRY_MAP = {
    # England / UK variants
    "england": "England",
    "eng": "England",
    "eng.": "England",
    "engl": "England",
    "engl.": "England",
    "england>": "England",
    "engalnd": "England",
    "englnad": "England",
    "united kingdom": "England",  # Most UK entries in this file are English
    "great britain": "England",
    "uk": "England",
    "britain": "England",
    # Scotland
    "scotland": "Scotland",
    "scot": "Scotland",
    "scot.": "Scotland",
    # Ireland
    "ireland": "Ireland",
    "ire": "Ireland",
    "ire.": "Ireland",
    "northern ireland": "Ireland",
    # Wales
    "wales": "Wales",
    # Sweden
    "sweden": "Sweden",
    "sverige": "Sweden",
    # Denmark
    "denmark": "Denmark",
    "danmark": "Denmark",
    # Norway
    "norway": "Norway",
    "norge": "Norway",
    # Germany and historical German states
    "germany": "Germany",
    "deutschland": "Germany",
    "prussia": "Germany",
    "saxony": "Germany",
    "bavaria": "Germany",
    "hesse": "Germany",
    "hanover": "Germany",
    "hannover": "Germany",
    "westphalia": "Germany",
    "wuerttemberg": "Germany",
    "württemberg": "Germany",
    "baden": "Germany",
    "mecklenburg": "Germany",
    "thuringia": "Germany",
    "palatinate": "Germany",
    "pfalz": "Germany",
    "german empire": "Germany",
    "holy roman empire": "Germany",
    # France
    "france": "France",
    "fr": "France",
    # Netherlands
    "netherlands": "Netherlands",
    "holland": "Netherlands",
    "the netherlands": "Netherlands",
    "nederland": "Netherlands",
    # Belgium
    "belgium": "Belgium",
    "belgique": "Belgium",
    # Switzerland
    "switzerland": "Switzerland",
    "schweiz": "Switzerland",
    "suisse": "Switzerland",
    # Italy
    "italy": "Italy",
    "ital": "Italy",
    "ital.": "Italy",
    "itly": "Italy",
    "itly.": "Italy",
    # Spain
    "spain": "Spain",
    # Portugal
    "portugal": "Portugal",
    # Czech / Bohemia
    "bohemia": "Bohemia",
    "czech republic": "Bohemia",
    "czechia": "Bohemia",
    "moravia": "Bohemia",
    # Poland
    "poland": "Poland",
    # Finland
    "finland": "Finland",
    # Iceland
    "iceland": "Iceland",
    # Canada
    "canada": "Canada",
    # Colonial America - typically British settlers
    "british colonial america": "Colonial America (British)",
    "colonial america": "Colonial America (British)",
    "british america": "Colonial America (British)",
    "province of massachusetts bay": "Colonial America (British)",
    "massachusetts bay colony": "Colonial America (British)",
    "plymouth colony": "Colonial America (British)",
    "new england": "Colonial America (British)",
    "new netherland": "Colonial America (Dutch)",
    "new amsterdam": "Colonial America (Dutch)",
    "new sweden": "Colonial America (Swedish)",
    "new france": "Colonial America (French)",
    # Additional variants found in data
    "swed.": "Sweden",
    "swed": "Sweden",
    "den": "Denmark",
    "den.": "Denmark",
    "dnmr": "Denmark",
    "preussen": "Germany",
    "preußen": "Germany",
    "prss.": "Germany",
    "royaume-uni": "England",
    "reino unido": "England",
    "inglaterra": "England",
    "galles": "Wales",
    "flanders": "Belgium",
    "jersey": "England",
    "channel islands": "England",
    "guernsey": "England",
    "italie": "Italy",
    "ita": "Italy",
    "itl": "Italy",
    "west indies": "England",  # British West Indies typically
    "australia": "England",  # for ethnicity purposes, colonial era
    "new zealand": "England",
    "south africa": "England",
    "virginia colonian america": "Colonial America (British)",
    "colonian america": "Colonial America (British)",
    # Danish administrative units (Amt = county)
    "hjørring amt": "Denmark",
    "hjørring ant": "Denmark",
    "viborg amt": "Denmark",
    "aalborg amt": "Denmark",
    "ribe amt": "Denmark",
    "ringkøbing amt": "Denmark",
    "randers amt": "Denmark",
    "thisted amt": "Denmark",
    "aarhus amt": "Denmark",
    # Scottish/English variants
    "shetland": "Scotland",
    "orkney": "Scotland",
}

# US state names and abbreviations → "United States"
US_STATES = {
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
    # Common abbreviations
    "al", "ak", "az", "ar", "ca", "co", "ct", "de", "fl", "ga",
    "hi", "id", "il", "in", "ia", "ks", "ky", "la", "me", "md",
    "ma", "mi", "mn", "ms", "mo", "mt", "ne", "nv", "nh", "nj",
    "nm", "ny", "nc", "sc", "nd", "sd", "oh", "ok", "or", "pa",
    "ri", "tn", "tx", "ut", "vt", "va", "wa", "wv", "wi", "wy",
    "conn", "conn.", "mass", "mass.", "penn", "penn.",
}

# Known Vaudois (Waldensian) towns in Piedmont, Italy
VAUDOIS_PLACES = {
    "angrogna", "angrogna parish", "bobbio pellice", "luserna",
    "luserna san giovanni", "lusernetta", "massello", "perrero",
    "pinasca", "pomaretto", "prali", "pramollo", "prarostino",
    "prarustin", "rorà", "rora", "roure", "san germano chisone",
    "san giovanni", "st. jean", "torre pellice", "villar pellice",
    "villar perosa",
}

# English counties (for when county is the last component)
ENGLISH_COUNTIES = {
    "bedfordshire", "berkshire", "buckinghamshire", "cambridgeshire",
    "cheshire", "cornwall", "cumberland", "derbyshire", "devon",
    "devonshire", "dorset", "durham", "essex", "gloucestershire",
    "hampshire", "herefordshire", "hertfordshire", "huntingdonshire",
    "kent", "lancashire", "leicestershire", "lincolnshire", "london",
    "middlesex", "norfolk", "northamptonshire", "northumberland",
    "nottinghamshire", "oxfordshire", "rutland", "shropshire",
    "somerset", "staffordshire", "suffolk", "surrey", "sussex",
    "warwickshire", "westmorland", "wiltshire", "worcestershire",
    "yorkshire", "east riding", "north riding", "west riding",
    "greater london", "east sussex", "west sussex",
    # Historical / abbreviated
    "leics", "lincs", "yorks", "hants", "notts", "staffs",
    "beds", "berks", "bucks", "cambs", "derbys", "gloucs",
    "herts", "hunts", "lancs", "northants", "oxon", "salop",
    "wilts", "worcs",
}

# ---------------------------------------------------------------------------
# Ethnicity from place
# ---------------------------------------------------------------------------

def normalize_place(place: str) -> str:
    """Clean up a GEDCOM place string."""
    place = place.strip()
    # Remove angle brackets sometimes found in data
    place = place.strip("<>")
    # Remove "of " prefix
    if place.lower().startswith("of "):
        place = place[3:]
    return place.strip()


def classify_country(place: str) -> Optional[str]:
    """
    Given a GEDCOM place string, try to determine the country.
    Returns a canonical country name or None.
    """
    if not place:
        return None

    place = normalize_place(place)
    parts = [p.strip() for p in place.split(",")]
    # Remove empty parts
    parts = [p for p in parts if p]

    if not parts:
        return None

    # Try last component first, then second-to-last, etc.
    for part in reversed(parts):
        cleaned = part.strip().lower().rstrip(">").strip()

        # Check direct country map
        if cleaned in COUNTRY_MAP:
            return COUNTRY_MAP[cleaned]

        # Check US states
        if cleaned in US_STATES:
            return "United States"

        # Check for "United States" or "USA" anywhere
        if cleaned in ("united states", "united states of america", "usa", "us",
                        "u.s.", "u.s.a."):
            return "United States"

        # Check for English counties as last component
        if cleaned in ENGLISH_COUNTIES:
            return "England"

        # Check for compound suffixes like "Wiltshire.England." or "Essex England"
        if "england" in cleaned or "eng." in cleaned or "eng" == cleaned.split()[-1] if cleaned.split() else False:
            return "England"
        if "scotland" in cleaned:
            return "Scotland"
        if "ireland" in cleaned:
            return "Ireland"
        if "wales" in cleaned:
            return "Wales"
        if "sweden" in cleaned or "swed" in cleaned:
            return "Sweden"
        if "denmark" in cleaned or "denmark" in cleaned:
            return "Denmark"

    # Last resort: check the entire place string for country keywords
    full_lower = place.lower()
    if "england" in full_lower or "eng." in full_lower:
        return "England"
    if "scotland" in full_lower:
        return "Scotland"
    if "ireland" in full_lower:
        return "Ireland"
    if "wales" in full_lower:
        return "Wales"

    return None


def is_vaudois_place(place: str) -> bool:
    """Check if a place is in the Vaudois (Waldensian) valleys of Piedmont."""
    place = normalize_place(place).lower()
    parts = [p.strip() for p in place.split(",")]

    # Check if any part matches known Vaudois towns
    for part in parts:
        if part in VAUDOIS_PLACES:
            return True

    # Check if it mentions Piedmont/Torino/Turin and looks Vaudois
    has_piedmont = any(
        p in ("piedmont", "piemonte", "torino", "turin",
              "piedmont (regione)", "piemonte (regione)")
        for p in parts
    )
    if has_piedmont:
        # Places in the Vaudois valleys near Angrogna/Torre Pellice area
        for part in parts:
            for vp in VAUDOIS_PLACES:
                if vp in part:
                    return True
    return False


def _classify_individual_places(indi: Individual) -> Optional[str]:
    """
    Try to determine ethnicity from an individual's own place data.
    Returns an ethnicity string, or None if no useful non-American place found.
    """
    places_to_check = []
    if indi.birth_place:
        places_to_check.append(indi.birth_place)
    if indi.death_place:
        places_to_check.append(indi.death_place)
    if indi.burial_place:
        places_to_check.append(indi.burial_place)
    places_to_check.extend(indi.other_places)

    for place in places_to_check:
        country = classify_country(place)
        if country and country not in ("United States",):
            if country == "Italy" and is_vaudois_place(place):
                return "French (Vaudois/Waldensian)"
            if country == "Colonial America (British)":
                return "English (Colonial American)"
            if country == "Colonial America (Dutch)":
                return "Dutch (Colonial American)"
            if country == "Colonial America (Swedish)":
                return "Swedish (Colonial American)"
            if country == "Colonial America (French)":
                return "French (Colonial American)"
            return country

    return None


def determine_ethnicity(indi: Optional[Individual],
                        descendant_map: Dict[str, str] = None,
                        individuals: Dict[str, Individual] = None) -> str:
    """
    Determine the ethnicity/origin of a leaf ancestor.

    First checks the leaf's own location data. If no non-American location
    is found, walks down the descendant chain toward root to find the
    farthest ancestor with usable location data. This handles the common
    case where a leaf has no data but several generations of their
    descendants all lived in the same country (e.g. 5 generations in
    Denmark — clearly Danish).
    """
    if indi is None:
        return "Unknown (missing ancestor)"

    # 1. Try the leaf's own places first (best case)
    eth = _classify_individual_places(indi)
    if eth:
        return eth

    # 2. Walk toward root through descendant chain looking for the nearest
    #    ancestor with non-US location data. Because this person is the
    #    closest to the leaf with known origin, they're the best proxy.
    if descendant_map and individuals:
        current_xref = indi.xref
        while current_xref in descendant_map:
            child_xref = descendant_map[current_xref]
            child_indi = individuals.get(child_xref)
            if child_indi:
                child_eth = _classify_individual_places(child_indi)
                if child_eth:
                    return f"{child_eth} (inferred)"
            current_xref = child_xref

    # 3. Fallback: check if the leaf has any American place data at all
    places_to_check = []
    if indi.birth_place:
        places_to_check.append(indi.birth_place)
    if indi.death_place:
        places_to_check.append(indi.death_place)
    if indi.burial_place:
        places_to_check.append(indi.burial_place)
    places_to_check.extend(indi.other_places)

    if not places_to_check:
        return "Unknown (no place data)"

    for place in places_to_check:
        country = classify_country(place)
        if country == "United States":
            return "Unknown (American-born, line ended)"

    return "Unknown (unrecognized places)"


# ---------------------------------------------------------------------------
# Ethnicity roll-up into broader categories for cleaner output
# ---------------------------------------------------------------------------

ETHNICITY_GROUPS = {
    "England": "English",
    "Scotland": "Scottish",
    "Ireland": "Irish",
    "Wales": "Welsh",
    "Sweden": "Swedish",
    "Denmark": "Danish",
    "Norway": "Norwegian",
    "Germany": "German",
    "France": "French",
    "Netherlands": "Dutch",
    "Belgium": "Belgian",
    "Switzerland": "Swiss",
    "Italy": "Italian",
    "Spain": "Spanish",
    "Portugal": "Portuguese",
    "Bohemia": "Bohemian/Czech",
    "Poland": "Polish",
    "Finland": "Finnish",
    "Iceland": "Icelandic",
    "Canada": "Canadian",
    "French (Vaudois/Waldensian)": "French (Vaudois/Waldensian)",
    "English (Colonial American)": "English (Colonial American)",
    "Dutch (Colonial American)": "Dutch (Colonial American)",
    "Swedish (Colonial American)": "Swedish (Colonial American)",
    "French (Colonial American)": "French (Colonial American)",
    "Unknown (American-born, line ended)": "Unknown (American-born, line ended)",
    "Unknown (missing ancestor)": "Unknown (missing ancestor)",
    "Unknown (no place data)": "Unknown (no place data)",
    "Unknown (unrecognized places)": "Unknown (unrecognized places)",
}


def group_ethnicity(eth: str) -> str:
    # Handle inferred ethnicities like "Denmark (inferred)"
    is_inferred = eth.endswith(" (inferred)")
    base = eth.replace(" (inferred)", "") if is_inferred else eth
    grouped = ETHNICITY_GROUPS.get(base, base)
    return grouped


# ---------------------------------------------------------------------------
# Main analysis
# ---------------------------------------------------------------------------

def analyze_ethnicity(ged_path: str, root_xref: str = "@I1@"):
    print(f"Parsing GEDCOM file: {ged_path}")
    individuals, families = parse_gedcom(ged_path)
    print(f"  Found {len(individuals)} individuals, {len(families)} families")

    if root_xref not in individuals:
        print(f"Error: Root person {root_xref} not found in file.")
        sys.exit(1)

    root = individuals[root_xref]
    print(f"  Root person: {root.given_name} {root.surname}")

    print("Tracing ancestors...")
    leaves, descendant_map = get_leaf_ancestors(root_xref, individuals, families)
    print(f"  Found {len(leaves)} leaf ancestors")

    # Calculate ethnicity contributions
    ethnicity_totals = defaultdict(float)
    total_fraction = 0.0
    leaf_details = []
    inferred_count = 0
    inferred_fraction = 0.0

    for indi, gen, frac in leaves:
        eth = determine_ethnicity(indi, descendant_map, individuals)
        if "(inferred)" in eth:
            inferred_count += 1
            inferred_fraction += frac
        grouped = group_ethnicity(eth)
        ethnicity_totals[grouped] += frac
        total_fraction += frac

        if indi:
            leaf_details.append({
                "name": f"{indi.given_name} {indi.surname}".strip(),
                "generation": gen,
                "fraction": frac,
                "birth_place": indi.birth_place,
                "ethnicity": grouped,
            })
        else:
            leaf_details.append({
                "name": "(missing)",
                "generation": gen,
                "fraction": frac,
                "birth_place": "",
                "ethnicity": grouped,
            })

    # Normalize to percentages
    ethnicity_pct = {}
    for eth, total in sorted(ethnicity_totals.items(), key=lambda x: -x[1]):
        pct = (total / total_fraction * 100) if total_fraction > 0 else 0
        ethnicity_pct[eth] = round(pct, 2)

    # Compute unknown percentage
    unknown_keys = [k for k in ethnicity_pct if k.startswith("Unknown")]
    unknown_pct = sum(ethnicity_pct[k] for k in unknown_keys)

    # Merge Colonial American into parent ethnicity for a cleaner summary
    merged = defaultdict(float)
    for eth, pct in ethnicity_pct.items():
        if "(Colonial American)" in eth:
            base = eth.split(" (Colonial")[0]
            merged[base] += pct
        else:
            merged[eth] += pct
    merged_sorted = {k: round(v, 2) for k, v in sorted(merged.items(), key=lambda x: -x[1])}

    # Build summary
    known = {k: v for k, v in merged_sorted.items() if not k.startswith("Unknown")}
    unknown = {k: v for k, v in merged_sorted.items() if k.startswith("Unknown")}

    results = {
        "root_person": f"{root.given_name} {root.surname}",
        "total_leaf_ancestors": len(leaves),
        "ethnicity_percentages": known,
        "unknown_breakdown": unknown,
        "total_unknown_pct": round(unknown_pct, 2),
        "ethnicity_detailed": ethnicity_pct,
        "inferred_from_descendants": {
            "count": inferred_count,
            "pct_of_tree": round(
                (inferred_fraction / total_fraction * 100) if total_fraction > 0 else 0, 2
            ),
            "description": (
                "Leaf ancestors with no location data whose ethnicity was "
                "inferred from the nearest descendant with a known non-US location."
            ),
        },
        "notes": {
            "methodology": (
                "Ethnicity is estimated by tracing all ancestor lines to their "
                "deepest known individuals (leaf ancestors). Each leaf contributes "
                "proportionally based on generation (1/2^n). If a leaf has no "
                "usable location data, the algorithm walks down the descendant "
                "chain toward the root person and uses the farthest ancestor "
                "with non-US location data. This handles cases where, e.g., "
                "5 generations lived in Denmark but the leaf node lacks data."
            ),
            "colonial_american": (
                "Ancestors found in Colonial America with no further lineage data "
                "outside the colonies are classified by the colonial power "
                "(e.g., 'English' for British Colonial America). These are merged "
                "into their parent ethnicity in the main percentages."
            ),
            "vaudois": (
                "Ancestors in the Waldensian/Vaudois valleys of Piedmont, Italy "
                "are classified as 'French (Vaudois/Waldensian)' since these were "
                "historically French-speaking Protestant communities."
            ),
            "unknown_american": (
                f"{round(unknown_pct, 1)}% of the family tree ends with ancestors "
                "born in the United States with no further lineage data, making "
                "their ethnic origin indeterminate from this data."
            ),
        }
    }

    return results


def main():
    if len(sys.argv) < 2:
        print("Usage: python3 analyze_ethnicity.py <gedcom_file> [root_xref]")
        print("  root_xref defaults to @I1@ (the first person in the file)")
        sys.exit(1)

    ged_path = sys.argv[1]
    root_xref = sys.argv[2] if len(sys.argv) > 2 else "@I1@"

    results = analyze_ethnicity(ged_path, root_xref)

    output_path = "ethnicity_results.json"
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\nResults written to {output_path}")
    print(f"\n{'='*60}")
    print(f"ETHNICITY ESTIMATE FOR {results['root_person']}")
    print(f"{'='*60}")
    print(f"Based on {results['total_leaf_ancestors']} leaf ancestors\n")

    print("Known Ethnicities:")
    for eth, pct in results["ethnicity_percentages"].items():
        bar = "█" * int(pct / 2)
        print(f"  {eth:40s} {pct:6.2f}%  {bar}")

    print(f"\nUnknown/Indeterminate: {results['total_unknown_pct']:.2f}%")
    for eth, pct in results["unknown_breakdown"].items():
        print(f"  {eth:40s} {pct:6.2f}%")


if __name__ == "__main__":
    main()

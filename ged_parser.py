"""
GEDCOM parser for family history analysis.
Parses a GEDCOM 5.5.1 file into structured Individual and Family records.
"""

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass
class Individual:
    xref: str
    given_name: str = ""
    surname: str = ""
    sex: str = ""
    birth_date: str = ""
    birth_place: str = ""
    death_date: str = ""
    death_place: str = ""
    burial_place: str = ""
    famc: str = ""  # Family as child
    fams: List[str] = field(default_factory=list)  # Families as spouse
    other_places: List[str] = field(default_factory=list)


@dataclass
class Family:
    xref: str
    husb: str = ""
    wife: str = ""
    children: List[str] = field(default_factory=list)


def parse_gedcom(filepath: str) -> Tuple[Dict[str, Individual], Dict[str, Family]]:
    """Parse a GEDCOM file and return dictionaries of individuals and families."""
    individuals: Dict[str, Individual] = {}
    families: Dict[str, Family] = {}

    current_entity = None
    current_event = None

    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue

            # Parse GEDCOM line: level + optional xref + tag + optional value
            parts = line.split(None, 2)
            if not parts:
                continue

            try:
                level = int(parts[0])
            except ValueError:
                continue

            if level == 0:
                current_event = None
                if len(parts) >= 3:
                    xref = parts[1]
                    record_type = parts[2]
                    if record_type == "INDI" and xref.startswith("@"):
                        indi = Individual(xref=xref)
                        individuals[xref] = indi
                        current_entity = indi
                    elif record_type == "FAM" and xref.startswith("@"):
                        fam = Family(xref=xref)
                        families[xref] = fam
                        current_entity = fam
                    else:
                        current_entity = None
                else:
                    current_entity = None
                continue

            if current_entity is None:
                continue

            tag = parts[1] if len(parts) > 1 else ""
            value = parts[2] if len(parts) > 2 else ""

            if isinstance(current_entity, Individual):
                if level == 1:
                    current_event = tag
                    if tag == "NAME":
                        # Don't overwrite if already set (use first name)
                        pass
                    elif tag == "SEX":
                        current_entity.sex = value
                    elif tag == "FAMC":
                        current_entity.famc = value
                    elif tag == "FAMS":
                        current_entity.fams.append(value)
                    elif tag in ("BIRT", "DEAT", "BURI", "RESI", "IMMI", "EMIG", "EVEN"):
                        current_event = tag
                elif level == 2:
                    if tag == "GIVN":
                        current_entity.given_name = value
                    elif tag == "SURN":
                        current_entity.surname = value
                    elif tag == "DATE" and current_event == "BIRT":
                        current_entity.birth_date = value
                    elif tag == "PLAC" and current_event == "BIRT":
                        current_entity.birth_place = value
                    elif tag == "DATE" and current_event == "DEAT":
                        current_entity.death_date = value
                    elif tag == "PLAC" and current_event == "DEAT":
                        current_entity.death_place = value
                    elif tag == "PLAC" and current_event == "BURI":
                        current_entity.burial_place = value
                    elif tag == "PLAC" and current_event in ("RESI", "IMMI", "EMIG", "EVEN"):
                        current_entity.other_places.append(value)

            elif isinstance(current_entity, Family):
                if level == 1:
                    if tag == "HUSB":
                        current_entity.husb = value
                    elif tag == "WIFE":
                        current_entity.wife = value
                    elif tag == "CHIL":
                        current_entity.children.append(value)


    return individuals, families


def get_parents(indi: Individual, individuals: Dict[str, Individual],
                families: Dict[str, Family]) -> Tuple[Optional[Individual], Optional[Individual]]:
    """Get father and mother of an individual."""
    if not indi.famc or indi.famc not in families:
        return None, None
    fam = families[indi.famc]
    father = individuals.get(fam.husb)
    mother = individuals.get(fam.wife)
    return father, mother


def get_all_ancestors(root_xref: str, individuals: Dict[str, Individual],
                      families: Dict[str, Family]) -> List[Tuple[Individual, int, float]]:
    """
    Get all ancestors of the root person with their generation number and
    genetic contribution fraction.

    Returns list of (individual, generation, fraction) tuples.
    Generation 0 = root person, 1 = parents, etc.
    """
    ancestors = []
    # Queue: (xref, generation, fraction)
    queue = [(root_xref, 0, 1.0)]
    visited = set()

    while queue:
        xref, gen, frac = queue.pop(0)
        if xref in visited or xref not in individuals:
            continue
        visited.add(xref)

        indi = individuals[xref]
        ancestors.append((indi, gen, frac))

        father, mother = get_parents(indi, individuals, families)
        if father:
            queue.append((father.xref, gen + 1, frac / 2))
        if mother:
            queue.append((mother.xref, gen + 1, frac / 2))

    return ancestors


def get_leaf_ancestors(root_xref: str, individuals: Dict[str, Individual],
                       families: Dict[str, Family]) -> Tuple[List[Tuple[Individual, int, float]], Dict[str, str]]:
    """
    Get leaf ancestors (those with no known parents in the tree).
    Returns:
      - list of (individual, generation, fraction) tuples
      - descendant_map: maps each ancestor's xref to the xref of their
        child-in-the-ancestor-tree (i.e. the person through whom they
        are an ancestor of root). Used to walk from a leaf back toward root.
    """
    leaves = []
    descendant_map: Dict[str, str] = {}  # ancestor_xref → child_xref toward root
    # Queue: (xref, generation, fraction)
    queue = [(root_xref, 0, 1.0)]
    visited = set()

    while queue:
        xref, gen, frac = queue.pop(0)
        if xref in visited or xref not in individuals:
            continue
        visited.add(xref)

        indi = individuals[xref]
        father, mother = get_parents(indi, individuals, families)

        if father is None and mother is None and gen > 0:
            # This is a leaf ancestor
            leaves.append((indi, gen, frac))
        else:
            # If only one parent is known, the missing parent's fraction is "lost"
            if father:
                descendant_map[father.xref] = xref
                queue.append((father.xref, gen + 1, frac / 2))
            elif gen > 0:
                # Missing father - this half of the lineage is unknown
                leaves.append((None, gen + 1, frac / 2))

            if mother:
                descendant_map[mother.xref] = xref
                queue.append((mother.xref, gen + 1, frac / 2))
            elif gen > 0:
                # Missing mother - this half of the lineage is unknown
                leaves.append((None, gen + 1, frac / 2))

    return leaves, descendant_map


def extract_year(date_str: str) -> Optional[int]:
    """Extract a year from a GEDCOM date string."""
    if not date_str:
        return None
    match = re.search(r'\b(\d{4})\b', date_str)
    return int(match.group(1)) if match else None

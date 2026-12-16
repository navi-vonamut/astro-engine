from typing import Any, Dict, List, Optional, Tuple

import swisseph as swe

from app.engine.analyzers.house_system_router import determine_house_system
from app.engine.analyzers.synastry_scoring import calculate_synastry_indices
from app.engine.calculators.progression_calc import (
    ALL_ASPECT_ANGLES,
    CORE_ANGLES,
    CORE_PLANETS,
    CORE_POINTS,
    MAJOR_ASPECTS,
    _ANGLE_PREFERENCE,
    _AXIS_SCOPE_TAG,
    _MIRROR_ASPECT_PRIORITY,
    _MIRROR_AXIS_OF_POINT,
    _MIRROR_FAMILY,
    _build_swe_chart,
)
from app.engine.core.constants import SIGNS_SHORT
from app.engine.core.models import BirthInput
from app.engine.core.utils import get_house_for_degree, get_utc_jd_from_input, norm_date

SYNASTRY_ALGO_VERSION = "synastry_v4"

ASPECT_ANGLES = ALL_ASPECT_ANGLES
MINOR_ASPECTS = set(ALL_ASPECT_ANGLES.keys()) - MAJOR_ASPECTS

LUNAR_NODES_SET = {
    "True_North_Lunar_Node",
    "Mean_North_Lunar_Node",
    "True_South_Lunar_Node",
    "Mean_South_Lunar_Node",
}

FICTITIOUS_OR_ASTEROIDS = {
    "Lilith",
    "Mean_Lilith",
    "True_Lilith",
    "Selena",
    "White_Moon",
    "Chiron",
    "Ceres",
    "Pallas",
    "Juno",
    "Vesta",
    "Vertex",
    "Fortune",
}

LUMINARY_PLANETS = {"Sun", "Moon"}
PERSONAL_PLANETS = {"Mercury", "Venus", "Mars"}
SOCIAL_PLANETS = {"Jupiter", "Saturn"}

CARDINAL_SIGNS = {"Ari", "Can", "Lib", "Cap"}
FIXED_SIGNS = {"Tau", "Leo", "Sco", "Aqu"}
MUTABLE_SIGNS = {"Gem", "Vir", "Sag", "Pis"}

FIRE_SIGNS = {"Ari", "Leo", "Sag"}
EARTH_SIGNS = {"Tau", "Vir", "Cap"}
AIR_SIGNS = {"Gem", "Lib", "Aqu"}
WATER_SIGNS = {"Can", "Sco", "Pis"}

TRADITIONAL_RULERS: Dict[str, str] = {
    "Ari": "Mars",
    "Tau": "Venus",
    "Gem": "Mercury",
    "Can": "Moon",
    "Leo": "Sun",
    "Vir": "Mercury",
    "Lib": "Venus",
    "Sco": "Pluto",
    "Sag": "Jupiter",
    "Cap": "Saturn",
    "Aqu": "Uranus",
    "Pis": "Neptune",
}

SYNASTRY_SPHERE_ORDER = ("core_energy", "communication", "resources", "conflicts", "growth", "karma")


def get_orb_limit(p1_name: str, p2_name: str, aspect_name: str) -> float:
    """
    Fixed-order strict orb limits:
    1. Minor aspects -> 1.0 deg
    2. Fictitious points & asteroids -> 2.0 deg (Lunar Nodes -> 3.0 deg) — BEFORE luminaries!
    3. Chart angles (ASC/DSC/MC/IC) -> 3.0 deg — BEFORE luminaries!
    4. Pure 10-planet majors: Sun/Moon -> 6.0, personal -> 4.5, social -> 3.5, outer -> 2.5
    """
    if aspect_name in MINOR_ASPECTS:
        return 1.0

    pair = {p1_name, p2_name}

    if pair & FICTITIOUS_OR_ASTEROIDS:
        return 2.0

    if pair & LUNAR_NODES_SET:
        return 3.0

    if pair & CORE_ANGLES:
        return 3.0

    if pair & LUMINARY_PLANETS:
        return 6.0
    if pair & PERSONAL_PLANETS:
        return 4.5
    if pair & SOCIAL_PLANETS:
        return 3.5
    return 2.5


def compute_synastry_aspect_spheres(p1_name: str, p2_name: str, aspect_name: str) -> List[str]:
    spheres: set[str] = set()
    pair = {p1_name, p2_name}
    is_hard = aspect_name in ("Square", "Opposition")
    is_harm = aspect_name in ("Conjunction", "Trine", "Sextile")

    if pair & {"Venus", "Mars", "Sun", "Moon", "Ascendant", "Descendant"}:
        if not is_hard or (pair == {"Venus", "Mars"} or pair & {"Moon", "Sun"}):
            spheres.add("core_energy")

    if "Mercury" in pair or "Uranus" in pair or "Gemini" in pair:
        spheres.add("communication")

    if pair & {"Venus", "Jupiter", "Saturn", "Medium_Coeli", "Imum_Coeli"} and (is_harm or pair & {"Saturn", "Jupiter"}):
        spheres.add("resources")

    if (pair & {"Mars", "Saturn", "Pluto", "Uranus"}) and (is_hard or aspect_name == "Conjunction"):
        spheres.add("conflicts")

    if pair & {"Jupiter", "Sun", "Medium_Coeli", "Ascendant"} and is_harm:
        spheres.add("growth")

    if (pair & (FICTITIOUS_OR_ASTEROIDS | LUNAR_NODES_SET)) or ("Saturn" in pair or "Pluto" in pair or "Neptune" in pair):
        spheres.add("karma")

    if not spheres:
        spheres.add("conflicts" if is_hard else "core_energy")

    return [s for s in SYNASTRY_SPHERE_ORDER if s in spheres]


def _extract_name_pos(p_raw: Any) -> Tuple[Optional[str], Optional[float]]:
    p = p_raw[1] if isinstance(p_raw, tuple) else p_raw
    if isinstance(p, dict):
        return p.get("name"), p.get("abs_pos")
    return getattr(p, "name", None), getattr(p, "abs_pos", None)


def get_synastry_aspects(planets1: List[Any], planets2: List[Any]) -> List[Dict[str, Any]]:
    """
    Computes synastry aspects with fixed strict orb priority, tier classification ('major'|'minor'),
    sphere_codes, and mirror-axis deduplication (ASC/DSC, MC/IC, Lunar Nodes).
    """
    raw_candidates: List[Dict[str, Any]] = []

    for p1_raw in planets1:
        p1_name, p1_pos = _extract_name_pos(p1_raw)
        if not p1_name or p1_pos is None or "house" in p1_name.lower():
            continue

        for p2_raw in planets2:
            p2_name, p2_pos = _extract_name_pos(p2_raw)
            if not p2_name or p2_pos is None or "house" in p2_name.lower():
                continue

            diff = abs(float(p1_pos) - float(p2_pos)) % 360.0
            if diff > 180.0:
                diff = 360.0 - diff

            for aspect_name, angle in ALL_ASPECT_ANGLES.items():
                limit = get_orb_limit(p1_name, p2_name, aspect_name)
                orb = abs(diff - angle)
                if orb <= limit:
                    is_tier_major = (
                        (aspect_name in MAJOR_ASPECTS)
                        and (p1_name in CORE_POINTS)
                        and (p2_name in CORE_POINTS)
                    )
                    raw_candidates.append(
                        {
                            "person1_object": p1_name,
                            "aspect": aspect_name,
                            "angle": angle,
                            "person2_object": p2_name,
                            "orb": round(orb, 2),
                            "tier": "major" if is_tier_major else "minor",
                            "is_major": is_tier_major,
                            "is_angular": (p1_name in CORE_ANGLES) or (p2_name in CORE_ANGLES),
                            "axis_scope": None,
                            "sphere_codes": compute_synastry_aspect_spheres(p1_name, p2_name, aspect_name),
                        }
                    )

    # Deduplicate mirror axes (ASC/DSC, MC/IC, Lunar Nodes) while preserving true non-mirror contacts
    dedup_buckets: Dict[Tuple[Any, ...], Tuple[Tuple[int, int, float], Dict[str, Any]]] = {}

    for item in raw_candidates:
        p1 = item["person1_object"]
        p2 = item["person2_object"]
        asp = item["aspect"]
        ax1 = _MIRROR_AXIS_OF_POINT.get(p1)
        ax2 = _MIRROR_AXIS_OF_POINT.get(p2)

        if not ax1 and not ax2:
            key: Tuple[Any, ...] = ("PLAIN", p1, p2, asp)
        else:
            g1 = ax1 or p1
            g2 = ax2 or p2
            fam = _MIRROR_FAMILY.get(asp, asp)
            key = ("AXIS", g1, g2, fam)

        if ax1 == "AXIS_ASC_DSC" or ax2 == "AXIS_ASC_DSC":
            item["axis_scope"] = "ASC-DSC" if ax1 != "AXIS_ASC_DSC" or ax2 != "AXIS_ASC_DSC" else "ASC-DSC"
        elif ax1 == "AXIS_MC_IC" or ax2 == "AXIS_MC_IC":
            item["axis_scope"] = "MC-IC"
        elif ax1 or ax2:
            item["axis_scope"] = _AXIS_SCOPE_TAG.get(ax1 or ax2 or "", "AXIS")

        rank = (
            _MIRROR_ASPECT_PRIORITY.get(asp, 99),
            _ANGLE_PREFERENCE.get(p1, 9) + _ANGLE_PREFERENCE.get(p2, 9),
            float(item["orb"]),
        )
        prev = dedup_buckets.get(key)
        if prev is None or rank < prev[0]:
            dedup_buckets[key] = (rank, item)

    deduped = [entry[1] for entry in dedup_buckets.values()]

    # Sort: tier='major' first, core 10 planets before outer/karmic, lowest orb
    def _sort_key(a: Dict[str, Any]) -> Tuple[int, int, float]:
        tier_rank = 0 if a["tier"] == "major" else 1
        lum_bonus = (1 if a["person1_object"] in (LUMINARY_PLANETS | PERSONAL_PLANETS) else 0) + (
            1 if a["person2_object"] in (LUMINARY_PLANETS | PERSONAL_PLANETS) else 0
        )
        return (tier_rank, -lum_bonus, float(a["orb"]))

    deduped.sort(key=_sort_key)
    return deduped


def calculate_house_overlays(planets: List[Dict[str, Any]], partner_houses: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Calculates partner house overlays with layer & sphere_codes metadata."""
    house_to_spheres = {
        1: ["core_energy", "growth"],
        2: ["resources"],
        3: ["communication"],
        4: ["core_energy", "resources"],
        5: ["core_energy", "growth"],
        6: ["resources", "conflicts"],
        7: ["core_energy", "communication"],
        8: ["core_energy", "karma", "resources"],
        9: ["growth", "communication"],
        10: ["resources", "growth"],
        11: ["communication", "growth"],
        12: ["karma", "conflicts"],
    }
    overlays: List[Dict[str, Any]] = []
    for p in planets:
        if p.get("abs_pos") is None:
            continue
        house_in_partner = get_house_for_degree(float(p["abs_pos"]), partner_houses)
        house_sign = ""
        if 1 <= house_in_partner <= len(partner_houses):
            house_sign = str(partner_houses[house_in_partner - 1].get("sign") or "")
        overlays.append(
            {
                "planet": p["name"],
                "layer": p.get("layer") or ("core" if p["name"] in CORE_POINTS else "karmic_extra"),
                "in_partner_house": house_in_partner,
                "partner_house_sign": house_sign,
                "sphere_codes": house_to_spheres.get(house_in_partner, ["core_energy"]),
            }
        )
    return overlays


def _compute_chart_balance(planets: List[Dict[str, Any]]) -> Dict[str, Any]:
    elem_counts = {"fire": 0, "earth": 0, "air": 0, "water": 0}
    qual_counts = {"cardinal": 0, "fixed": 0, "mutable": 0}
    balance_targets = CORE_PLANETS | {"Ascendant", "Medium_Coeli"}

    total = 0
    for p in planets:
        if p.get("name") not in balance_targets:
            continue
        sign = str(p.get("sign") or "")
        if sign in FIRE_SIGNS:
            elem_counts["fire"] += 1
        elif sign in EARTH_SIGNS:
            elem_counts["earth"] += 1
        elif sign in AIR_SIGNS:
            elem_counts["air"] += 1
        elif sign in WATER_SIGNS:
            elem_counts["water"] += 1
        else:
            continue

        if sign in CARDINAL_SIGNS:
            qual_counts["cardinal"] += 1
        elif sign in FIXED_SIGNS:
            qual_counts["fixed"] += 1
        elif sign in MUTABLE_SIGNS:
            qual_counts["mutable"] += 1

        total += 1

    denom = max(1, total)
    elements = {
        "fire_count": elem_counts["fire"],
        "earth_count": elem_counts["earth"],
        "air_count": elem_counts["air"],
        "water_count": elem_counts["water"],
        "fire_percentage": round(elem_counts["fire"] * 100.0 / denom, 1),
        "earth_percentage": round(elem_counts["earth"] * 100.0 / denom, 1),
        "air_percentage": round(elem_counts["air"] * 100.0 / denom, 1),
        "water_percentage": round(elem_counts["water"] * 100.0 / denom, 1),
    }
    qualities = {
        "cardinal_count": qual_counts["cardinal"],
        "fixed_count": qual_counts["fixed"],
        "mutable_count": qual_counts["mutable"],
        "cardinal_percentage": round(qual_counts["cardinal"] * 100.0 / denom, 1),
        "fixed_percentage": round(qual_counts["fixed"] * 100.0 / denom, 1),
        "mutable_percentage": round(qual_counts["mutable"] * 100.0 / denom, 1),
    }
    return {"elements": elements, "qualities": qualities}


def _build_fast_synastry_chart(inp: BirthInput) -> Dict[str, Any]:
    clean_date = norm_date(inp.date)
    clean_time = (inp.time or "12:00").strip() or "12:00"
    lat = float(inp.lat)
    lon = float(inp.lon)
    tz = str(inp.tz or "+00:00")
    node_type = getattr(inp, "node_type", None) or "true"
    req_hs = getattr(inp, "house_system", None) or "P"

    jd_utc = get_utc_jd_from_input(inp)
    hs_config = determine_house_system(latitude=lat, preferred_system=req_hs)
    hsys_code = hs_config.house_system_code

    planets, houses, _ = _build_swe_chart(jd_utc, lat, lon, hsys_code, node_type)
    balance = _compute_chart_balance(planets)

    asc_sign = str((houses[0] if houses else {}).get("sign") or "Ari")
    chart_ruler = TRADITIONAL_RULERS.get(asc_sign, "Mars")

    return {
        "meta": {
            "engine": SYNASTRY_ALGO_VERSION,
            "subject": inp.name or "Partner",
            "datetime": f"{clean_date}T{clean_time[:5]}",
            "location": {"lat": lat, "lon": lon},
            "tz": tz,
            "chart_ruler": chart_ruler,
            "house_system": hsys_code,
            "house_system_used": hs_config.system_name,
            "is_system_auto_switched": hs_config.is_auto_switched,
            "house_system_reason": hs_config.reason,
        },
        "house_system_code": hsys_code,
        "house_system_used": hs_config.system_name,
        "is_system_auto_switched": hs_config.is_auto_switched,
        "house_system_reason": hs_config.reason,
        "planets": planets,
        "houses": houses,
        "balance": balance,
    }


def calculate_fast_synastry_payload(
    p1: BirthInput,
    p2: BirthInput,
    relation_kind: str = "love",
) -> Dict[str, Any]:
    """
    Direct Swiss Ephemeris Synastry calculator (< 15 ms warm) with fixed orbs,
    mirror-axis dedup, northern-latitude Whole Sign support, relation_kind scoring (0..100),
    and Seal of Happiness / Unhappiness / Magnetic Spark markers.
    """
    c1 = _build_fast_synastry_chart(p1)
    c2 = _build_fast_synastry_chart(p2)

    aspects = get_synastry_aspects(c1["planets"], c2["planets"])
    overlays = {
        "owner_planets_in_partner_houses": calculate_house_overlays(c1["planets"], c2["houses"]),
        "partner_planets_in_owner_houses": calculate_house_overlays(c2["planets"], c1["houses"]),
    }

    norm_kind = (relation_kind or "love").strip().lower()
    if norm_kind not in ("love", "business", "friendship", "family", "enemy"):
        norm_kind = "love"

    synastry_analysis = calculate_synastry_indices(
        aspects,
        relation_kind=norm_kind,
        overlays=overlays,
    )

    balance_comparison = {
        "elements": {
            "owner": c1["balance"]["elements"],
            "partner": c2["balance"]["elements"],
        },
        "qualities": {
            "owner": c1["balance"]["qualities"],
            "partner": c2["balance"]["qualities"],
        },
    }

    return {
        "meta": {
            "type": "synastry",
            "algo_version": SYNASTRY_ALGO_VERSION,
            "relation_kind": norm_kind,
            "kind": norm_kind,
            "p1": p1.name or "Owner",
            "p2": p2.name or "Partner",
            "owner_chart_ruler": c1["meta"]["chart_ruler"],
            "partner_chart_ruler": c2["meta"]["chart_ruler"],
        },
        "owner_chart": c1,
        "partner_chart": c2,
        "aspects": aspects,
        "overlays": overlays,
        "balance_comparison": balance_comparison,
        "synastry_analysis": synastry_analysis,
        "seals": synastry_analysis.get("seals", []),
        "key_markers": synastry_analysis.get("key_markers", []),
    }

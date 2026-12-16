import math
from typing import Any, Dict, List, Optional, Tuple

import swisseph as swe

from app.engine.analyzers.house_system_router import determine_house_system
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
    _build_houses_from_cusps,
    _build_swe_chart,
    _hsys_bytes,
)
from app.engine.core.constants import SIGNS_SHORT
from app.engine.core.models import BirthInput
from app.engine.core.utils import get_house_for_degree, get_utc_jd_from_input, norm_date

COMPOSITE_ALGO_VERSION = "composite_v4"

LUMINARY_PLANETS = {"Sun", "Moon"}
PERSONAL_PLANETS = {"Mercury", "Venus", "Mars"}
SOCIAL_OUTER_PLANETS = {"Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"}

MINOR_ASPECTS = set(ALL_ASPECT_ANGLES.keys()) - MAJOR_ASPECTS

COMPOSITE_SPHERE_ORDER = (
    "core_energy",
    "communication",
    "resources",
    "conflicts",
    "growth",
    "karma",
)

HOUSE_TO_SPHERES: Dict[int, List[str]] = {
    1: ["core_energy", "growth"],
    2: ["resources"],
    3: ["communication"],
    4: ["core_energy", "resources"],
    5: ["core_energy", "growth"],
    6: ["resources", "conflicts"],
    7: ["core_energy", "communication"],
    8: ["resources", "conflicts", "karma"],
    9: ["growth", "communication"],
    10: ["growth", "resources"],
    11: ["communication", "growth"],
    12: ["karma", "conflicts"],
}


def _angular_distance(deg1: float, deg2: float) -> float:
    d = abs((deg1 % 360.0) - (deg2 % 360.0)) % 360.0
    return 360.0 - d if d > 180.0 else d


def calculate_midpoint_with_flag(
    pos1: float,
    pos2: float,
    reference_lon: Optional[float] = None,
) -> Tuple[float, bool]:
    """
    Computes short-arc midpoint on 0-360 circle with stability near 180 deg oppositions.
    When abs(pos1 - pos2) is in [178, 182] and reference_lon is given, picks the
    candidate midpoint closest to reference_lon to avoid 180 deg discontinuities.
    """
    a = float(pos1) % 360.0
    b = float(pos2) % 360.0
    diff = abs(a - b)
    circ_diff = 360.0 - diff if diff > 180.0 else diff
    is_near_opp = 178.0 <= circ_diff <= 182.0

    if diff <= 180.0:
        mid = ((a + b) / 2.0) % 360.0
    else:
        mid = ((a + b + 360.0) / 2.0) % 360.0

    if is_near_opp and reference_lon is not None:
        opp_mid = (mid + 180.0) % 360.0
        if _angular_distance(opp_mid, reference_lon) < _angular_distance(mid, reference_lon):
            mid = opp_mid

    return mid % 360.0, is_near_opp


def calculate_midpoint(pos1: float, pos2: float, reference_lon: Optional[float] = None) -> float:
    mid, _ = calculate_midpoint_with_flag(pos1, pos2, reference_lon=reference_lon)
    return mid


def _compute_robert_hand_houses(
    mc1_lon: float,
    mc2_lon: float,
    lat1: float,
    lat2: float,
    jd1: float,
    jd2: float,
    preferred_house_system: str = "P",
    sun_mid_anchor: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Robert Hand method:
    1) Composite MC = midpoint(MC1, MC2)
    2) RAMC = atan2(sin(MC)*cos(eps), cos(MC)) mod 360
    3) Build 12 houses + ASC via swe.houses_armc(RAMC, mean_lat, eps, hsys)
    """
    comp_mc, mc_near_opp = calculate_midpoint_with_flag(mc1_lon, mc2_lon, reference_lon=sun_mid_anchor)
    jd_mean = (float(jd1) + float(jd2)) / 2.0
    eps_deg = float(swe.calc_ut(jd_mean, swe.ECL_NUT, 0)[0][0])

    mc_rad = math.radians(comp_mc)
    eps_rad = math.radians(eps_deg)
    comp_armc = math.degrees(math.atan2(math.sin(mc_rad) * math.cos(eps_rad), math.cos(mc_rad))) % 360.0

    mean_lat = (float(lat1) + float(lat2)) / 2.0
    hs_config = determine_house_system(latitude=mean_lat, preferred_system=preferred_house_system or "P")
    hsys_code = hs_config.house_system_code
    h_bytes = _hsys_bytes(hsys_code)

    cusps, ascmc = swe.houses_armc(comp_armc, mean_lat, eps_deg, h_bytes)
    houses = _build_houses_from_cusps(cusps)

    comp_asc = float(ascmc[0]) % 360.0
    comp_mc_exact = float(ascmc[1]) % 360.0
    comp_dsc = (comp_asc + 180.0) % 360.0
    comp_ic = (comp_mc_exact + 180.0) % 360.0

    return {
        "houses": houses,
        "asc": comp_asc,
        "dsc": comp_dsc,
        "mc": comp_mc_exact,
        "ic": comp_ic,
        "mc_near_opp": mc_near_opp,
        "comp_armc": round(comp_armc, 4),
        "mean_lat": round(mean_lat, 4),
        "hs_config": hs_config,
    }


def _compute_composite_aspect_spheres(p1_name: str, p2_name: str, aspect_name: str) -> List[str]:
    spheres: set[str] = set()
    pair = {p1_name, p2_name}
    is_hard = aspect_name in ("Square", "Opposition")
    is_harm = aspect_name in ("Conjunction", "Trine", "Sextile")

    if pair & {"Sun", "Moon", "Venus", "Mars", "Ascendant", "Descendant"}:
        if not is_hard or (pair & {"Sun", "Moon", "Venus"}):
            spheres.add("core_energy")

    if pair & {"Mercury", "Uranus"}:
        spheres.add("communication")

    if pair & {"Venus", "Jupiter", "Saturn", "Medium_Coeli", "Imum_Coeli"} and (
        is_harm or bool(pair & {"Jupiter", "Saturn"})
    ):
        spheres.add("resources")

    if (pair & {"Mars", "Saturn", "Pluto", "Uranus"}) and (is_hard or aspect_name == "Conjunction"):
        spheres.add("conflicts")

    if pair & {"Jupiter", "Sun", "Medium_Coeli", "Ascendant"} and (is_harm or aspect_name == "Conjunction"):
        spheres.add("growth")

    if (pair - CORE_POINTS) or (pair & {"Saturn", "Neptune", "Pluto"}):
        spheres.add("karma")

    if not spheres:
        spheres.add("conflicts" if is_hard else "core_energy")

    return [s for s in COMPOSITE_SPHERE_ORDER if s in spheres]


def get_composite_orb_limit(p1_name: str, p2_name: str, aspect_name: str) -> float:
    """
    Fixed-order strict composite orb rules:
    1) Minor aspects (30, 45, 72, 135, 144, 150) -> 1.0 deg
    2) Karmic/extra points (nodes, Chiron, Lilith, Selena, asteroids, Vertex, Fortune) -> 2.0 deg
    3) Chart angles (ASC/DSC/MC/IC) -> 3.0 deg
    4) Luminaries (Sun/Moon) -> 6.0 deg
    5) Personal (Mercury/Venus/Mars) -> 4.5 deg
    6) Social & Outer (Jupiter..Pluto) -> 3.5 deg
    """
    if aspect_name in MINOR_ASPECTS:
        return 1.0

    pair = {p1_name, p2_name}

    if (p1_name not in CORE_POINTS) or (p2_name not in CORE_POINTS):
        return 2.0

    if pair & CORE_ANGLES:
        return 3.0
    if pair & LUMINARY_PLANETS:
        return 6.0
    if pair & PERSONAL_PLANETS:
        return 4.5
    return 3.5


def calculate_composite_aspects(comp_planets: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Computes pure longitudinal aspects within the composite chart.
    Zero declinations (no fake jd_ref parallel/contraparallel), strict tier separation,
    and mirror-axis deduplication (ASC/DSC, MC/IC, Lunar Nodes).
    """
    raw_candidates: List[Dict[str, Any]] = []

    for i in range(len(comp_planets)):
        p1 = comp_planets[i]
        n1 = p1.get("name")
        pos1 = p1.get("abs_pos")
        if not n1 or pos1 is None:
            continue

        for j in range(i + 1, len(comp_planets)):
            p2 = comp_planets[j]
            n2 = p2.get("name")
            pos2 = p2.get("abs_pos")
            if not n2 or pos2 is None:
                continue

            # Skip self-axis trivial 180 oppositions
            if {n1, n2} == {"Ascendant", "Descendant"}:
                continue
            if {n1, n2} == {"Medium_Coeli", "Imum_Coeli"}:
                continue
            if "North_Lunar_Node" in n1 and "South_Lunar_Node" in n2:
                continue
            if "South_Lunar_Node" in n1 and "North_Lunar_Node" in n2:
                continue

            diff = _angular_distance(float(pos1), float(pos2))

            for aspect_name, angle in ALL_ASPECT_ANGLES.items():
                limit = get_composite_orb_limit(n1, n2, aspect_name)
                orb = abs(diff - angle)
                if orb <= limit:
                    is_tier_major = (
                        (aspect_name in MAJOR_ASPECTS)
                        and (n1 in CORE_POINTS)
                        and (n2 in CORE_POINTS)
                    )
                    raw_candidates.append(
                        {
                            "p1": n1,
                            "p2": n2,
                            "type": aspect_name.lower(),
                            "aspect": aspect_name,
                            "angle": angle,
                            "orb": round(orb, 2),
                            "tier": "major" if is_tier_major else "minor",
                            "is_major": is_tier_major,
                            "is_angular": (n1 in CORE_ANGLES) or (n2 in CORE_ANGLES),
                            "axis_scope": None,
                            "sphere_codes": _compute_composite_aspect_spheres(n1, n2, aspect_name),
                        }
                    )

    # Deduplicate mirror axes
    dedup_buckets: Dict[Tuple[Any, ...], Tuple[Tuple[int, int, float], Dict[str, Any]]] = {}

    for item in raw_candidates:
        n1 = item["p1"]
        n2 = item["p2"]
        asp = item["aspect"]
        ax1 = _MIRROR_AXIS_OF_POINT.get(n1)
        ax2 = _MIRROR_AXIS_OF_POINT.get(n2)

        if not ax1 and not ax2:
            key: Tuple[Any, ...] = ("PLAIN", n1, n2, asp)
        else:
            g1 = ax1 or n1
            g2 = ax2 or n2
            # Canonical pair order when mirroring involves single axes
            if g1 > g2:
                g1, g2 = g2, g1
            fam = _MIRROR_FAMILY.get(asp, asp)
            key = ("AXIS", g1, g2, fam)

        if ax1 == "AXIS_ASC_DSC" or ax2 == "AXIS_ASC_DSC":
            item["axis_scope"] = "ASC-DSC"
        elif ax1 == "AXIS_MC_IC" or ax2 == "AXIS_MC_IC":
            item["axis_scope"] = "MC-IC"
        elif ax1 or ax2:
            item["axis_scope"] = _AXIS_SCOPE_TAG.get(ax1 or ax2 or "", "AXIS")

        rank = (
            _MIRROR_ASPECT_PRIORITY.get(asp, 99),
            _ANGLE_PREFERENCE.get(n1, 9) + _ANGLE_PREFERENCE.get(n2, 9),
            float(item["orb"]),
        )
        prev = dedup_buckets.get(key)
        if prev is None or rank < prev[0]:
            dedup_buckets[key] = (rank, item)

    deduped = [entry[1] for entry in dedup_buckets.values()]

    def _sort_key(a: Dict[str, Any]) -> Tuple[int, int, int, float]:
        tier_rank = 0 if a["tier"] == "major" else 1
        ang_rank = 0 if a["is_angular"] else 1
        lum_bonus = (1 if a["p1"] in (LUMINARY_PLANETS | PERSONAL_PLANETS) else 0) + (
            1 if a["p2"] in (LUMINARY_PLANETS | PERSONAL_PLANETS) else 0
        )
        return (tier_rank, ang_rank, -lum_bonus, float(a["orb"]))

    deduped.sort(key=_sort_key)
    return deduped


def detect_composite_markers(
    comp_planets: List[Dict[str, Any]],
    comp_houses: List[Dict[str, Any]],
    comp_aspects: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Identifies composite house stelliums (3+ core planets), angular planets (<=5 deg), and key luminary contacts."""
    by_house: Dict[int, List[str]] = {}
    for p in comp_planets:
        name = p.get("name")
        if name in CORE_PLANETS and p.get("house"):
            h = int(p["house"])
            by_house.setdefault(h, []).append(str(name))

    stelliums: List[Dict[str, Any]] = []
    for h, plist in sorted(by_house.items()):
        if len(plist) >= 3:
            sign = comp_houses[h - 1].get("sign") if 1 <= h <= len(comp_houses) else ""
            stelliums.append(
                {
                    "kind": "stellium",
                    "house": h,
                    "sign": sign,
                    "planets": plist,
                    "count": len(plist),
                    "sphere_codes": HOUSE_TO_SPHERES.get(h, ["core_energy"]),
                }
            )
    stelliums.sort(key=lambda s: s["count"], reverse=True)

    angles_map = {p["name"]: float(p["abs_pos"]) for p in comp_planets if p.get("name") in CORE_ANGLES}
    angular_planets: List[Dict[str, Any]] = []
    for p in comp_planets:
        name = p.get("name")
        if name not in CORE_PLANETS or p.get("abs_pos") is None:
            continue
        pos = float(p["abs_pos"])
        best_angle = None
        best_orb = 99.0
        for ang_name, ang_pos in angles_map.items():
            d = _angular_distance(pos, ang_pos)
            if d <= 5.0 and d < best_orb:
                best_orb = d
                best_angle = ang_name
        if best_angle:
            angular_planets.append(
                {
                    "kind": "angular_planet",
                    "planet": name,
                    "angle": best_angle,
                    "orb": round(best_orb, 2),
                    "house": p.get("house"),
                    "sign": p.get("sign"),
                    "sphere_codes": p.get("sphere_codes") or ["core_energy"],
                }
            )
    angular_planets.sort(key=lambda x: x["orb"])

    key_luminary_signatures: List[Dict[str, Any]] = []
    for a in comp_aspects:
        if a.get("tier") != "major":
            continue
        pair = {a.get("p1"), a.get("p2")}
        is_sig = (
            pair == {"Sun", "Moon"}
            or (pair == {"Sun", "Venus"} and a.get("aspect") in ("Conjunction", "Opposition"))
            or (pair == {"Venus", "Mars"} and a.get("aspect") in ("Conjunction", "Square", "Opposition", "Trine"))
            or (bool(pair & {"Saturn", "Pluto"}) and bool(pair & {"Sun", "Moon", "Venus"}))
        )
        if is_sig:
            key_luminary_signatures.append(
                {
                    "kind": "signature_aspect",
                    "p1": a["p1"],
                    "p2": a["p2"],
                    "aspect": a["aspect"],
                    "orb": a["orb"],
                    "sphere_codes": a.get("sphere_codes") or ["core_energy"],
                }
            )

    main_marker = None
    if stelliums:
        main_marker = stelliums[0]
    elif angular_planets:
        main_marker = angular_planets[0]
    elif key_luminary_signatures:
        main_marker = key_luminary_signatures[0]

    return {
        "stelliums": stelliums,
        "angular_planets": angular_planets,
        "key_luminary_signatures": key_luminary_signatures[:8],
        "main_marker": main_marker,
    }


def get_composite_planets(
    planets1: List[Dict[str, Any]],
    planets2: List[Dict[str, Any]],
    houses_info: Optional[Dict[str, Any]] = None,
    sun_anchor: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """Generates composite midpoint planets with optional Robert Hand angles & opposition stability."""
    composite_planets: List[Dict[str, Any]] = []
    p2_map = {p["name"]: p for p in planets2 if p.get("name")}

    angles_override = {}
    if houses_info:
        angles_override = {
            "Ascendant": houses_info["asc"],
            "Descendant": houses_info["dsc"],
            "Medium_Coeli": houses_info["mc"],
            "Imum_Coeli": houses_info["ic"],
        }

    for p1 in planets1:
        name = p1.get("name")
        if not name:
            continue
        if name in angles_override:
            mid_pos = float(angles_override[name]) % 360.0
            is_near_opp = bool(houses_info.get("mc_near_opp")) if name in ("Medium_Coeli", "Imum_Coeli") else False
        elif name in p2_map and p1.get("abs_pos") is not None and p2_map[name].get("abs_pos") is not None:
            ref = None if name == "Sun" else sun_anchor
            mid_pos, is_near_opp = calculate_midpoint_with_flag(
                float(p1["abs_pos"]),
                float(p2_map[name]["abs_pos"]),
                reference_lon=ref,
            )
        else:
            continue

        sign_id = int(mid_pos // 30.0) % 12
        layer = "core" if name in CORE_POINTS else "karmic_extra"

        composite_planets.append(
            {
                "name": name,
                "layer": layer,
                "abs_pos": round(mid_pos, 4),
                "degree": round(mid_pos % 30.0, 4),
                "sign_id": sign_id,
                "sign": SIGNS_SHORT[sign_id],
                "is_near_opposition_midpoint": is_near_opp,
            }
        )

    return composite_planets


def get_composite_houses(
    houses1: List[Dict[str, Any]],
    houses2: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Legacy fallback helper when only raw cusp lists are available."""
    composite_houses: List[Dict[str, Any]] = []
    for h1, h2 in zip(houses1, houses2):
        mid_pos = calculate_midpoint(h1["abs_pos"], h2["abs_pos"])
        sign_id = int(mid_pos // 30.0) % 12
        composite_houses.append(
            {
                "house": h1["house"],
                "name": f"House_{h1['house']}",
                "abs_pos": round(mid_pos, 4),
                "degree": round(mid_pos % 30.0, 4),
                "sign_id": sign_id,
                "sign": SIGNS_SHORT[sign_id],
            }
        )
    return composite_houses


def calculate_composite_balance(planets: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Computes elemental and modality balance using weighted core planets + ASC/MC."""
    WEIGHTS = {
        "Sun": 4,
        "Moon": 4,
        "Mercury": 2,
        "Venus": 2,
        "Mars": 2,
        "Ascendant": 3,
        "Medium_Coeli": 2,
        "Jupiter": 1,
        "Saturn": 1,
        "Uranus": 1,
        "Neptune": 1,
        "Pluto": 1,
    }
    ELEMENT_MAP = ["fire", "earth", "air", "water"] * 3
    QUALITY_MAP = ["cardinal", "fixed", "mutable"] * 4

    elements = {"fire": 0.0, "earth": 0.0, "air": 0.0, "water": 0.0}
    qualities = {"cardinal": 0.0, "fixed": 0.0, "mutable": 0.0}
    total_points = 0.0

    for p in planets:
        name = p.get("name")
        if name in WEIGHTS and p.get("sign_id") is not None:
            w = WEIGHTS[name]
            sid = int(p["sign_id"]) % 12
            elements[ELEMENT_MAP[sid]] += w
            qualities[QUALITY_MAP[sid]] += w
            total_points += w

    def to_percent(data: Dict[str, float], total: float) -> Dict[str, Any]:
        if total == 0:
            return dict(data)
        res: Dict[str, Any] = dict(data)
        for k, v in data.items():
            res[f"{k}_percentage"] = round((v / total) * 100)
        return res

    return {
        "elements": to_percent(elements, total_points),
        "qualities": to_percent(qualities, total_points),
    }


def calculate_composite_fast(
    p1: BirthInput,
    p2: BirthInput,
    relation_kind: str = "love",
) -> Dict[str, Any]:
    """
    Fast pure-swisseph composite chart calculation (< 35 ms):
    - Robert Hand houses via MC midpoint -> RAMC -> swe.houses_armc(comp_armc, mean_lat, eps, hsys)
    - Whole Sign (W) auto-switch at |mean_lat| >= 60 deg
    - Opposition-stable midpoints anchored to Sun/MC
    - Zero partner-1 declinations (no fake parallel/contraparallel)
    - Strict composite orb rules, core vs karmic_extra layers, and axis deduplication
    """
    jd1 = get_utc_jd_from_input(p1)
    jd2 = get_utc_jd_from_input(p2)

    lat1, lon1 = float(p1.lat), float(p1.lon)
    lat2, lon2 = float(p2.lat), float(p2.lon)
    mean_lat = (lat1 + lat2) / 2.0

    req_hs = getattr(p1, "house_system", None) or getattr(p2, "house_system", None) or "P"
    node_type = getattr(p1, "node_type", None) or "true"

    hs1 = determine_house_system(latitude=lat1, preferred_system=req_hs).house_system_code
    hs2 = determine_house_system(latitude=lat2, preferred_system=req_hs).house_system_code

    p1_planets, p1_houses, _ = _build_swe_chart(jd1, lat1, lon1, hs1, node_type)
    p2_planets, p2_houses, _ = _build_swe_chart(jd2, lat2, lon2, hs2, node_type)

    mc1 = next((float(p["abs_pos"]) for p in p1_planets if p["name"] == "Medium_Coeli"), float(p1_houses[9]["abs_pos"]))
    mc2 = next((float(p["abs_pos"]) for p in p2_planets if p["name"] == "Medium_Coeli"), float(p2_houses[9]["abs_pos"]))
    sun1 = next((float(p["abs_pos"]) for p in p1_planets if p["name"] == "Sun"), 0.0)
    sun2 = next((float(p["abs_pos"]) for p in p2_planets if p["name"] == "Sun"), 0.0)

    prelim_mc = calculate_midpoint(mc1, mc2)
    comp_sun_pos, _ = calculate_midpoint_with_flag(sun1, sun2, reference_lon=prelim_mc)

    houses_info = _compute_robert_hand_houses(
        mc1_lon=mc1,
        mc2_lon=mc2,
        lat1=lat1,
        lat2=lat2,
        jd1=jd1,
        jd2=jd2,
        preferred_house_system=req_hs,
        sun_mid_anchor=comp_sun_pos,
    )
    comp_houses = houses_info["houses"]

    comp_planets = get_composite_planets(
        p1_planets,
        p2_planets,
        houses_info=houses_info,
        sun_anchor=comp_sun_pos,
    )

    for p in comp_planets:
        h_num = get_house_for_degree(float(p["abs_pos"]), comp_houses)
        p["house"] = h_num
        base_spheres = set(HOUSE_TO_SPHERES.get(h_num, ["core_energy"]))
        if p["name"] in ("Mercury", "Uranus"):
            base_spheres.add("communication")
        elif p["name"] in ("Venus", "Jupiter"):
            base_spheres.add("resources")
        elif p["name"] in ("Saturn", "Pluto") or p["layer"] == "karmic_extra":
            base_spheres.add("karma")
        p["sphere_codes"] = [s for s in COMPOSITE_SPHERE_ORDER if s in base_spheres]

    comp_aspects = calculate_composite_aspects(comp_planets)
    balance_data = calculate_composite_balance(comp_planets)
    markers = detect_composite_markers(comp_planets, comp_houses, comp_aspects)

    sphere_focus: Dict[str, Dict[str, Any]] = {}
    for sp in COMPOSITE_SPHERE_ORDER:
        sp_aspects = [a for a in comp_aspects if a["tier"] == "major" and sp in (a.get("sphere_codes") or [])]
        sp_planets = [p for p in comp_planets if p["layer"] == "core" and p["name"] in CORE_PLANETS and sp in (p.get("sphere_codes") or [])]
        sphere_focus[sp] = {
            "major_aspects_count": len(sp_aspects),
            "planets": [p["name"] for p in sp_planets],
        }

    hs_cfg = houses_info["hs_config"]
    return {
        "meta": {
            "type": "composite",
            "algo_version": COMPOSITE_ALGO_VERSION,
            "p1": p1.name or "Person A",
            "p2": p2.name or "Person B",
            "relation_kind": (relation_kind or "love").strip().lower(),
            "house_system": hs_cfg.house_system_code,
            "house_system_used": hs_cfg.system_name,
            "is_auto_switched": hs_cfg.is_auto_switched,
            "house_method": "robert_hand_ramc",
            "mean_lat": houses_info["mean_lat"],
            "comp_armc": houses_info["comp_armc"],
            "p1_datetime": f"{norm_date(p1.date)}T{(p1.time or '12:00')[:5]}",
            "p2_datetime": f"{norm_date(p2.date)}T{(p2.time or '12:00')[:5]}",
            "near_opposition_points": [
                p["name"] for p in comp_planets if p.get("is_near_opposition_midpoint")
            ],
        },
        "planets": comp_planets,
        "houses": comp_houses,
        "aspects": comp_aspects,
        "balance": balance_data,
        "composite_markers": markers,
        "sphere_focus": sphere_focus,
    }

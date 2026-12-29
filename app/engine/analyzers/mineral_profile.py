"""Unified deterministic natal diagnostics for mineral scoring and RPG loadouts.

Zero LLM calls. Operates directly on the output dict of KerykeionEngine.natal().
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

CORE_PLANETS: Tuple[str, ...] = (
    "sun", "moon", "mercury", "venus", "mars",
    "jupiter", "saturn", "uranus", "neptune", "pluto",
)
CORE_PLANET_SET: Set[str] = set(CORE_PLANETS)
PERSONAL_PLANETS: Tuple[str, ...] = ("sun", "moon", "mercury", "venus", "mars")
PERSONAL_SET: Set[str] = set(PERSONAL_PLANETS)
RETRO_DEFICIENCY_PLANETS: Set[str] = {"mercury", "venus", "mars"}
HARD_CONJ_SOURCES: Set[str] = {"mars", "saturn", "uranus", "neptune", "pluto"}
HEAVY_SOURCES: Set[str] = {"pluto", "saturn", "mars", "uranus", "neptune"}
FICTITIOUS_SOURCES: Set[str] = {
    "lilith", "mean_lilith", "true_lilith",
    "north_node", "south_node",
    "true_north_lunar_node", "true_south_lunar_node",
    "mean_north_lunar_node", "mean_south_lunar_node",
    "chiron",
}
ANGULAR_HOUSES: Set[int] = {1, 4, 7, 10}
MAJOR_ASPECTS: Set[str] = {"conjunction", "sextile", "square", "trine", "opposition"}
HARD_STRESS_ASPECTS: Set[str] = {"square", "opposition"}
MINOR_STRESS_ASPECTS: Set[str] = {"semisquare", "sesquiquadrate", "quincunx"}
HARMONIC_ASPECTS: Set[str] = {"trine", "sextile"}

SIGN_TO_ID: Dict[str, int] = {
    "ari": 0, "aries": 0,
    "tau": 1, "taurus": 1,
    "gem": 2, "gemini": 2,
    "can": 3, "cancer": 3,
    "leo": 4,
    "vir": 5, "virgo": 5,
    "lib": 6, "libra": 6,
    "sco": 7, "scorpio": 7,
    "sag": 8, "sagittarius": 8,
    "cap": 9, "capricorn": 9,
    "aqu": 10, "aquarius": 10,
    "pis": 11, "pisces": 11,
}

SIGN_ELEMENT: Dict[int, str] = {
    0: "fire", 4: "fire", 8: "fire",
    1: "earth", 5: "earth", 9: "earth",
    2: "air", 6: "air", 10: "air",
    3: "water", 7: "water", 11: "water",
}

SIGN_MODALITY: Dict[int, str] = {
    0: "cardinal", 3: "cardinal", 6: "cardinal", 9: "cardinal",
    1: "fixed", 4: "fixed", 7: "fixed", 10: "fixed",
    2: "mutable", 5: "mutable", 8: "mutable", 11: "mutable",
}

# Unified essential dignities table for the 10 modern planets (sign_id 0..11).
# Does NOT alter horary Lilly dignities in calculators/dignities_calc.py.
UNIFIED_DIGNITIES: Dict[str, Dict[str, Set[int]]] = {
    "sun": {"domicile": {4}, "exaltation": {0}, "detriment": {10}, "fall": {6}},
    "moon": {"domicile": {3}, "exaltation": {1}, "detriment": {9}, "fall": {7}},
    "mercury": {"domicile": {2, 5}, "exaltation": {5}, "detriment": {8, 11}, "fall": {11}},
    "venus": {"domicile": {1, 6}, "exaltation": {11}, "detriment": {0, 7}, "fall": {5}},
    "mars": {"domicile": {0, 7}, "exaltation": {9}, "detriment": {1, 6}, "fall": {3}},
    "jupiter": {"domicile": {8, 11}, "exaltation": {3}, "detriment": {2, 5}, "fall": {9}},
    "saturn": {"domicile": {9, 10}, "exaltation": {6}, "detriment": {3, 4}, "fall": {0}},
    "uranus": {"domicile": {10}, "exaltation": {7}, "detriment": {4}, "fall": {1}},
    "neptune": {"domicile": {11}, "exaltation": {3}, "detriment": {5}, "fall": {9}},
    "pluto": {"domicile": {7}, "exaltation": {4}, "detriment": {1}, "fall": {10}},
}

HOUSE_NAME_MAP: Dict[str, int] = {
    "first_house": 1, "second_house": 2, "third_house": 3, "fourth_house": 4,
    "fifth_house": 5, "sixth_house": 6, "seventh_house": 7, "eighth_house": 8,
    "ninth_house": 9, "tenth_house": 10, "eleventh_house": 11, "twelfth_house": 12,
}


def norm_planet(name: Any) -> str:
    s = str(name or "").strip().lower().replace(" ", "_").replace("-", "_")
    if s in ("true_north_lunar_node", "mean_north_lunar_node", "true_node", "mean_node", "north_node"):
        return "north_node"
    if s in ("true_south_lunar_node", "mean_south_lunar_node", "south_node"):
        return "south_node"
    if s in ("mean_lilith", "true_lilith", "lilith"):
        return "lilith"
    return s


def _norm_house(val: Any) -> Optional[int]:
    if isinstance(val, int) and 1 <= val <= 12:
        return val
    if isinstance(val, str):
        low = val.strip().lower()
        if low in HOUSE_NAME_MAP:
            return HOUSE_NAME_MAP[low]
        digits = "".join(ch for ch in low if ch.isdigit())
        if digits:
            n = int(digits)
            if 1 <= n <= 12:
                return n
    return None


def _resolve_sign_id(obj: Dict[str, Any]) -> Optional[int]:
    if obj.get("sign_id") is not None:
        try:
            return int(obj["sign_id"]) % 12
        except (TypeError, ValueError):
            pass
    raw = str(obj.get("sign") or "").strip().lower()
    if raw in SIGN_TO_ID:
        return SIGN_TO_ID[raw]
    if len(raw) >= 3 and raw[:3] in SIGN_TO_ID:
        return SIGN_TO_ID[raw[:3]]
    return None


def get_unified_dignity(planet_slug: str, sign_id: Optional[int]) -> str:
    if sign_id is None:
        return "neutral"
    tbl = UNIFIED_DIGNITIES.get(planet_slug)
    if not tbl:
        return "neutral"
    if sign_id in tbl["domicile"]:
        return "domicile"
    if sign_id in tbl["exaltation"]:
        return "exaltation"
    if sign_id in tbl["fall"]:
        return "fall"
    if sign_id in tbl["detriment"]:
        return "detriment"
    return "neutral"


def _compute_balances(
    natal_data: Dict[str, Any],
    planets_by_slug: Dict[str, Dict[str, Any]],
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    balance = natal_data.get("balance") or {}
    raw_elem = balance.get("elements") or {}
    raw_qual = balance.get("qualities") or {}

    elem_pct: Dict[str, int] = {}
    has_elem = any((raw_elem.get(k) or 0) > 0 for k in ("fire", "earth", "air", "water"))
    if has_elem:
        for k in ("fire", "earth", "air", "water"):
            elem_pct[k] = int(round(float(raw_elem.get(f"{k}_percentage") or 0)))
    else:
        counts = {"fire": 0, "earth": 0, "air": 0, "water": 0}
        total = 0
        for slug in CORE_PLANETS:
            p = planets_by_slug.get(slug)
            if not p:
                continue
            sid = _resolve_sign_id(p)
            if sid is None:
                continue
            w = 2 if slug in ("sun", "moon") else 1
            counts[SIGN_ELEMENT[sid]] += w
            total += w
        for k in counts:
            elem_pct[k] = int(round((counts[k] / total) * 100)) if total else 25

    mod_pct: Dict[str, int] = {}
    has_qual = any((raw_qual.get(k) or 0) > 0 for k in ("cardinal", "fixed", "mutable"))
    if has_qual:
        for k in ("cardinal", "fixed", "mutable"):
            mod_pct[k] = int(round(float(raw_qual.get(f"{k}_percentage") or 0)))
    else:
        counts = {"cardinal": 0, "fixed": 0, "mutable": 0}
        total = 0
        for slug in CORE_PLANETS:
            p = planets_by_slug.get(slug)
            if not p:
                continue
            sid = _resolve_sign_id(p)
            if sid is None:
                continue
            w = 2 if slug in ("sun", "moon") else 1
            counts[SIGN_MODALITY[sid]] += w
            total += w
        for k in counts:
            mod_pct[k] = int(round((counts[k] / total) * 100)) if total else 33

    elements_status = {
        k: {
            "percent": elem_pct[k],
            "status": "deficiency" if elem_pct[k] <= 12 else ("excess" if elem_pct[k] >= 38 else "norm"),
        }
        for k in ("fire", "earth", "air", "water")
    }
    modalities_status = {
        k: {
            "percent": mod_pct[k],
            "status": "deficiency" if mod_pct[k] <= 15 else ("excess" if mod_pct[k] >= 45 else "norm"),
        }
        for k in ("cardinal", "fixed", "mutable")
    }
    return elements_status, modalities_status


def _source_weight(other_slug: str) -> float:
    if other_slug in HEAVY_SOURCES:
        return 1.5
    if other_slug in PERSONAL_SET:
        return 1.0
    if other_slug in FICTITIOUS_SOURCES:
        return 0.4
    if other_slug == "jupiter":
        return 0.6
    return 0.4


def _aspect_max_orb(asp_type: str) -> float:
    if asp_type in ("conjunction", "square", "opposition"):
        return 8.0
    if asp_type == "sextile":
        return 6.0
    if asp_type == "contraparallel":
        return 1.2
    if asp_type == "quincunx":
        return 2.0
    if asp_type in ("semisquare", "sesquiquadrate"):
        return 1.5
    return 8.0


def build_chart_mineral_profile(natal_data: Dict[str, Any]) -> Dict[str, Any]:
    """Build unified mineral diagnostic profile from KerykeionEngine.natal() payload."""
    planets_list = [p for p in (natal_data.get("planets") or []) if isinstance(p, dict)]
    aspects_list = [a for a in (natal_data.get("aspects") or []) if isinstance(a, dict)]
    comp_patterns = [c for c in (natal_data.get("compensatory_patterns") or []) if isinstance(c, dict)]
    meta = natal_data.get("meta") or {}

    planets_by_slug: Dict[str, Dict[str, Any]] = {}
    for p in planets_list:
        slug = norm_planet(p.get("name"))
        if slug and slug not in planets_by_slug:
            planets_by_slug[slug] = p

    chart_ruler = norm_planet(meta.get("chart_ruler"))
    if chart_ruler not in CORE_PLANET_SET:
        chart_ruler = ""

    elements_status, modalities_status = _compute_balances(natal_data, planets_by_slug)

    # Pre-compute dignity / house / element for all 10 core planets
    core_meta: Dict[str, Dict[str, Any]] = {}
    for slug in CORE_PLANETS:
        p = planets_by_slug.get(slug)
        if not p:
            continue
        sid = _resolve_sign_id(p)
        house = _norm_house(p.get("house"))
        dignity = get_unified_dignity(slug, sid)
        element = SIGN_ELEMENT.get(sid) if sid is not None else None
        is_combust = bool(p.get("is_combust")) and not bool(p.get("is_cazimi"))
        is_cazimi = bool(p.get("is_cazimi"))
        is_retro = bool(p.get("is_retro"))
        core_meta[slug] = {
            "planet": slug,
            "sign": p.get("sign"),
            "sign_id": sid,
            "house": house,
            "element": element,
            "dignity": dignity,
            "is_chart_ruler": slug == chart_ruler,
            "is_angular": house in ANGULAR_HOUSES,
            "is_combust": is_combust,
            "is_cazimi": is_cazimi,
            "is_retro": is_retro,
        }

    # Count major aspects to the 10 core planets (for "unaspected / в шахте" check)
    major_aspect_counts: Dict[str, int] = {slug: 0 for slug in CORE_PLANETS}
    for a in aspects_list:
        p1 = norm_planet(a.get("p1") or a.get("planet1"))
        p2 = norm_planet(a.get("p2") or a.get("planet2"))
        asp = str(a.get("type") or a.get("aspect") or "").lower().strip()
        if asp in MAJOR_ASPECTS and p1 in CORE_PLANET_SET and p2 in CORE_PLANET_SET:
            major_aspect_counts[p1] += 1
            major_aspect_counts[p2] += 1

    # Target planets: 5 personal + chart_ruler (if social/outer)
    target_planets: List[str] = list(PERSONAL_PLANETS)
    if chart_ruler and chart_ruler not in target_planets and chart_ruler in core_meta:
        target_planets.append(chart_ruler)

    # Evaluate Axis A (deficiency_score) and Axis B (stress_score) for all 10 core planets
    # (calculating for all 10 lets grounding_planets check whether outer/social planets are unburdened).
    planet_scores: Dict[str, Dict[str, Any]] = {}
    for slug in CORE_PLANETS:
        info = core_meta.get(slug)
        if not info:
            continue

        deficiency = 0.0
        stress = 0.0
        reasons: List[Dict[str, Any]] = []

        # --- Axis A: deficiency_score ---
        if info["dignity"] in ("detriment", "fall"):
            deficiency += 4.0
            reasons.append({
                "axis": "deficiency",
                "code": f"dignity_{info['dignity']}",
                "planet": slug,
                "sign": info["sign"],
                "points": 4.0,
            })

        if info["is_combust"]:
            deficiency += 4.0
            reasons.append({
                "axis": "deficiency",
                "code": "combust",
                "planet": slug,
                "points": 4.0,
            })

        if info["house"] == 12:
            deficiency += 3.0
            reasons.append({
                "axis": "deficiency",
                "code": "house_12",
                "planet": slug,
                "house": 12,
                "points": 3.0,
            })
        elif info["house"] == 8:
            deficiency += 1.0
            reasons.append({
                "axis": "deficiency",
                "code": "house_8",
                "planet": slug,
                "house": 8,
                "points": 1.0,
            })

        is_unaspected = major_aspect_counts.get(slug, 0) == 0
        if is_unaspected:
            deficiency += 3.0
            reasons.append({
                "axis": "deficiency",
                "code": "unaspected",
                "planet": slug,
                "points": 3.0,
            })

        if info["is_retro"] and slug in RETRO_DEFICIENCY_PLANETS:
            deficiency += 2.0
            reasons.append({
                "axis": "deficiency",
                "code": "retrograde",
                "planet": slug,
                "points": 2.0,
            })

        el = info["element"]
        if el and elements_status.get(el, {}).get("status") == "deficiency":
            deficiency += 2.0
            reasons.append({
                "axis": "deficiency",
                "code": "element_deficiency",
                "planet": slug,
                "element": el,
                "percent": elements_status[el]["percent"],
                "points": 2.0,
            })

        # --- Axis B: stress_score ---
        stress_aspects: List[Dict[str, Any]] = []
        for a in aspects_list:
            p1 = norm_planet(a.get("p1") or a.get("planet1"))
            p2 = norm_planet(a.get("p2") or a.get("planet2"))
            if slug not in (p1, p2):
                continue
            other = p2 if p1 == slug else p1
            if not other:
                continue
            asp = str(a.get("type") or a.get("aspect") or "").lower().strip()
            try:
                orb = float(a.get("orb", 99.0))
            except (TypeError, ValueError):
                orb = 99.0

            w_aspect = 0.0
            if asp in HARD_STRESS_ASPECTS:
                w_aspect = 3.0
            elif asp == "conjunction" and other in HARD_CONJ_SOURCES:
                w_aspect = 2.5
            elif asp == "contraparallel" and orb <= 1.2:
                w_aspect = 2.0
            elif asp in MINOR_STRESS_ASPECTS:
                w_aspect = 1.0

            if w_aspect <= 0.0:
                continue

            max_orb = _aspect_max_orb(asp)
            if orb > max_orb and asp != "contraparallel":
                continue

            w_src = _source_weight(other)
            orb_factor = max(0.3, 1.0 - (orb / max_orb)) if max_orb > 0 else 0.5
            aw = round(w_aspect * w_src * orb_factor, 2)
            stress += aw
            stress_aspects.append({
                "other": other,
                "aspect": asp,
                "orb": round(orb, 2),
                "weight": aw,
            })

        stress_aspects.sort(key=lambda x: x["weight"], reverse=True)
        for sa in stress_aspects[:3]:
            reasons.append({
                "axis": "stress",
                "code": "stress_aspect",
                "planet": slug,
                "other": sa["other"],
                "aspect": sa["aspect"],
                "orb": sa["orb"],
                "points": sa["weight"],
            })

        multiplier = 1.35 if (info["is_chart_ruler"] or info["is_angular"]) else 1.0
        deficiency_final = round(deficiency * multiplier, 2)
        stress_final = round(stress * multiplier, 2)

        if info["is_chart_ruler"]:
            reasons.append({"axis": "multiplier", "code": "chart_ruler", "planet": slug, "multiplier": 1.35})
        elif info["is_angular"]:
            reasons.append({"axis": "multiplier", "code": "angular_house", "planet": slug, "house": info["house"], "multiplier": 1.35})

        primary_issue = "deficiency" if deficiency_final >= stress_final else "stress"
        total_score = round(max(deficiency_final, stress_final) + 0.35 * (deficiency_final + stress_final), 2)

        planet_scores[slug] = {
            **info,
            "is_unaspected": is_unaspected,
            "multiplier": multiplier,
            "deficiency_score": deficiency_final,
            "stress_score": stress_final,
            "total_score": total_score,
            "primary_issue": primary_issue,
            "reasons": reasons,
        }

    # --- Top vulnerable planets (5 personal + chart_ruler) ---
    top_vulnerable = sorted(
        (planet_scores[s] for s in target_planets if s in planet_scores),
        key=lambda x: (x["total_score"], x["deficiency_score"] + x["stress_score"]),
        reverse=True,
    )

    # --- Strict Aggressors (NO Nodes / Lilith / Chiron!) ---
    target_set = set(target_planets)
    aggressors: List[Dict[str, Any]] = []
    for slug in sorted(HEAVY_SOURCES):
        info = core_meta.get(slug)
        if not info:
            continue
        is_strong = info["dignity"] in ("domicile", "exaltation") or info["is_angular"]
        if not is_strong:
            continue
        hits: List[Dict[str, Any]] = []
        for a in aspects_list:
            p1 = norm_planet(a.get("p1") or a.get("planet1"))
            p2 = norm_planet(a.get("p2") or a.get("planet2"))
            if slug not in (p1, p2):
                continue
            other = p2 if p1 == slug else p1
            if other not in target_set or other == slug:
                continue
            asp = str(a.get("type") or a.get("aspect") or "").lower().strip()
            try:
                orb = float(a.get("orb", 99.0))
            except (TypeError, ValueError):
                orb = 99.0
            is_hard = asp in HARD_STRESS_ASPECTS or (asp == "conjunction" and slug in HARD_CONJ_SOURCES)
            if is_hard and orb <= 5.0:
                hits.append({"target": other, "aspect": asp, "orb": round(orb, 2)})
        if hits:
            hits.sort(key=lambda h: h["orb"])
            aggressors.append({
                "planet": slug,
                "sign": info["sign"],
                "house": info["house"],
                "dignity": info["dignity"],
                "is_angular": info["is_angular"],
                "hits": hits,
            })

    # --- Grounding planets (discharge nodes / lightning rods + harmonious supports to top-2 stressed) ---
    grounding_map: Dict[str, Dict[str, Any]] = {}

    # 1. From compensatory_node_finder patterns (apex / discharge point)
    for pat in comp_patterns:
        apex = norm_planet(
            pat.get("lightning_rod") or pat.get("apex") or pat.get("discharge_planet") or ""
        )
        if apex in CORE_PLANET_SET and apex not in {ag["planet"] for ag in aggressors}:
            entry = grounding_map.setdefault(apex, {"planet": apex, "sources": []})
            pat_type = str(pat.get("pattern_type") or pat.get("type") or "pattern")
            entry["sources"].append({"kind": "pattern_discharge", "pattern": pat_type})

    # 2. Harmonious planets (no heavy stress_score) making trine/sextile <= 5.0° to top-2 stressed personal planets
    top2_stressed = sorted(
        (planet_scores[s] for s in PERSONAL_PLANETS if s in planet_scores and planet_scores[s]["stress_score"] > 0),
        key=lambda x: x["stress_score"],
        reverse=True,
    )[:2]
    top2_stressed_slugs = {x["planet"] for x in top2_stressed}
    aggressor_slugs = {ag["planet"] for ag in aggressors}

    for a in aspects_list:
        asp = str(a.get("type") or a.get("aspect") or "").lower().strip()
        if asp not in HARMONIC_ASPECTS:
            continue
        try:
            orb = float(a.get("orb", 99.0))
        except (TypeError, ValueError):
            orb = 99.0
        if orb > 5.0:
            continue
        p1 = norm_planet(a.get("p1") or a.get("planet1"))
        p2 = norm_planet(a.get("p2") or a.get("planet2"))
        for stressed, helper in ((p1, p2), (p2, p1)):
            if stressed in top2_stressed_slugs and helper in CORE_PLANET_SET and helper != stressed:
                helper_score = planet_scores.get(helper)
                if not helper_score:
                    continue
                if helper in aggressor_slugs or helper_score["stress_score"] >= 6.0:
                    continue
                entry = grounding_map.setdefault(helper, {"planet": helper, "sources": []})
                entry["sources"].append({
                    "kind": "harmonic_support",
                    "target": stressed,
                    "aspect": asp,
                    "orb": round(orb, 2),
                })

    grounding_planets = list(grounding_map.values())

    return {
        "chart_ruler": chart_ruler or None,
        "elements_status": elements_status,
        "modalities_status": modalities_status,
        "deficit_elements": [k for k, v in elements_status.items() if v["status"] == "deficiency"],
        "excess_elements": [k for k, v in elements_status.items() if v["status"] == "excess"],
        "top_vulnerable_planets": top_vulnerable,
        "aggressors": aggressors,
        "grounding_planets": grounding_planets,
        "planet_scores": planet_scores,
    }

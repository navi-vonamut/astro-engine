import math
from typing import Any, Dict, List, Optional, Tuple

_MODE_NORMALIZE = {
    "love": "love",
    "romance": "love",
    "business": "business",
    "friendship": "friendship",
    "family": "family",
    "enemy": "conflict",
    "conflict": "conflict",
}

_MODE_CALIBRATION: Dict[str, Dict[str, float]] = {
    # K values tune smooth diminishing normalization: 100 * (1 - exp(-raw / K))
    "love": {"passion": 28.0, "mental": 20.0, "support": 26.0, "conflict": 24.0},
    "business": {"passion": 24.0, "mental": 24.0, "support": 26.0, "conflict": 24.0},
    "friendship": {"passion": 24.0, "mental": 24.0, "support": 24.0, "conflict": 22.0},
    "family": {"passion": 24.0, "mental": 20.0, "support": 28.0, "conflict": 24.0},
    "conflict": {"passion": 22.0, "mental": 20.0, "support": 22.0, "conflict": 22.0},
}


def _norm_100(raw_val: float, scale_k: float, floor: int = 8) -> int:
    if raw_val <= 0.0:
        return floor
    pct = int(round(100.0 * (1.0 - math.exp(-raw_val / max(1.0, scale_k)))))
    return max(floor, min(98, pct))


def detect_synastry_seals(
    aspects: List[Dict[str, Any]],
    overlays: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Deterministic detector for classic synastry signatures & seals:
    - Seal of Happiness (Jupiter 0/120/60 Sun/Moon <= 5 deg)
    - Seal of Unhappiness / Saturn Test (Saturn 0/90/180 Sun/Moon <= 5 deg)
    - Magnetic Spark (Venus 0/120/60/180 Mars <= 5 deg)
    - Conflict Seal (hard 0/90/180 among Mars/Saturn/Pluto <= 4 deg)
    - Attraction Axis (personal planets Sun/Moon/Venus/Mars in partner H1/H5/H7/H8 or 0 deg ASC/DSC <= 3 deg)
    """
    markers: List[Dict[str, Any]] = []
    seen_ids: set[Tuple[str, str, str]] = set()

    major_aspects = [a for a in aspects if a.get("tier") == "major"]
    sorted_majors = sorted(major_aspects, key=lambda x: float(x.get("orb", 99.0)))

    for a in sorted_majors:
        p1 = str(a.get("person1_object") or "")
        p2 = str(a.get("person2_object") or "")
        asp = str(a.get("aspect") or "").lower()
        orb = float(a.get("orb") or 99.0)
        pair = {p1, p2}

        # 1. Seal of Happiness (Shestopalov): Jupiter harmonious to Sun/Moon <= 5°
        if "Jupiter" in pair and pair & {"Sun", "Moon"} and asp in ("conjunction", "trine", "sextile") and orb <= 5.0:
            sig = ("seal_of_happiness", p1, p2)
            if sig not in seen_ids:
                seen_ids.add(sig)
                markers.append({
                    "id": "seal_of_happiness",
                    "kind": "seal_of_happiness",
                    "polarity": "positive",
                    "p1": p1,
                    "p2": p2,
                    "aspect": a.get("aspect"),
                    "orb": round(orb, 2),
                })

        # 2. Seal of Unhappiness / Saturn Test: Saturn hard to Sun/Moon <= 5°
        if "Saturn" in pair and pair & {"Sun", "Moon"} and asp in ("conjunction", "square", "opposition") and orb <= 5.0:
            sig = ("seal_of_unhappiness", p1, p2)
            if sig not in seen_ids:
                seen_ids.add(sig)
                markers.append({
                    "id": "seal_of_unhappiness",
                    "kind": "seal_of_unhappiness",
                    "polarity": "challenging",
                    "p1": p1,
                    "p2": p2,
                    "aspect": a.get("aspect"),
                    "orb": round(orb, 2),
                })

        # 3. Magnetic Spark: Venus-Mars <= 5°
        if pair == {"Venus", "Mars"} and asp in ("conjunction", "trine", "sextile", "opposition", "square") and orb <= 5.0:
            sig = ("magnetic_spark", p1, p2)
            if sig not in seen_ids:
                seen_ids.add(sig)
                markers.append({
                    "id": "magnetic_spark",
                    "kind": "magnetic_spark",
                    "polarity": "passionate",
                    "p1": p1,
                    "p2": p2,
                    "aspect": a.get("aspect"),
                    "orb": round(orb, 2),
                })

        # 4. Conflict Seal: hard Mars/Saturn/Pluto <= 4°
        malefics = {"Mars", "Saturn", "Pluto"}
        if p1 in malefics and p2 in malefics and asp in ("conjunction", "square", "opposition") and orb <= 4.0:
            sig = ("conflict_seal", p1, p2)
            if sig not in seen_ids:
                seen_ids.add(sig)
                markers.append({
                    "id": "conflict_seal",
                    "kind": "conflict_seal",
                    "polarity": "challenging",
                    "p1": p1,
                    "p2": p2,
                    "aspect": a.get("aspect"),
                    "orb": round(orb, 2),
                })

        # 5a. Attraction Axis via Ascendant/Descendant conjunction <= 3°
        personal = {"Sun", "Moon", "Venus", "Mars"}
        if (pair & personal) and (pair & {"Ascendant", "Descendant"}) and asp == "conjunction" and orb <= 3.0:
            sig = ("attraction_axis", p1, p2)
            if sig not in seen_ids:
                seen_ids.add(sig)
                markers.append({
                    "id": "attraction_axis",
                    "kind": "attraction_axis",
                    "polarity": "magnetic",
                    "p1": p1,
                    "p2": p2,
                    "aspect": a.get("aspect"),
                    "orb": round(orb, 2),
                })

    # 5b. Attraction Axis via House Overlays (Sun/Moon/Venus/Mars in partner houses 1, 5, 7, 8)
    if isinstance(overlays, dict):
        attraction_houses = {1, 5, 7, 8}
        personal_set = {"Sun", "Moon", "Venus", "Mars"}
        best_overlay: Optional[Dict[str, Any]] = None
        for side_key, dir_tag in (
            ("owner_planets_in_partner_houses", "p1_in_p2"),
            ("partner_planets_in_owner_houses", "p2_in_p1"),
        ):
            for ov in (overlays.get(side_key) or []):
                pl = str(ov.get("planet") or "")
                hs = ov.get("in_partner_house")
                if pl in personal_set and hs in attraction_houses:
                    cand = {
                        "id": "attraction_axis",
                        "kind": "attraction_axis",
                        "polarity": "magnetic",
                        "p1": pl if dir_tag == "p1_in_p2" else f"House_{hs}",
                        "p2": f"House_{hs}" if dir_tag == "p1_in_p2" else pl,
                        "aspect": "HouseOverlay",
                        "orb": 0.0,
                        "in_partner_house": int(hs),
                        "direction": dir_tag,
                    }
                    if best_overlay is None or pl in ("Venus", "Sun"):
                        best_overlay = cand
        if best_overlay and not any(m["id"] == "attraction_axis" for m in markers):
            markers.append(best_overlay)

    priority_order = {
        "seal_of_happiness": 0,
        "magnetic_spark": 1,
        "attraction_axis": 2,
        "seal_of_unhappiness": 3,
        "conflict_seal": 4,
    }
    markers.sort(key=lambda m: (priority_order.get(m["kind"], 9), float(m.get("orb", 9.0))))
    return markers


def calculate_synastry_indices(
    aspects: List[Dict[str, Any]],
    relation_kind: str = "love",
    overlays: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Mode-aware normalized (0..100) synastry scoring computed STRICTLY on tier='major' aspects
    (zero asteroid/fictitious noise) + deterministic Seals & Key Markers detector.
    """
    mode = _MODE_NORMALIZE.get((relation_kind or "love").strip().lower(), "love")

    raw_passion = 0.0
    raw_mental = 0.0
    raw_support = 0.0
    raw_conflict = 0.0

    # Strict tier=='major' filter (10 planets + 4 angles with major Ptolemaic aspects)
    major_aspects = [a for a in aspects if a.get("tier") == "major"]
    # Backward compat if someone calls directly on synthetic aspect dicts without tier
    if not major_aspects and aspects and all("tier" not in a for a in aspects):
        core_set = {
            "Sun", "Moon", "Mercury", "Venus", "Mars",
            "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto",
            "Ascendant", "Descendant", "Medium_Coeli", "Imum_Coeli",
        }
        major_aspects = [
            a for a in aspects
            if a.get("person1_object") in core_set
            and a.get("person2_object") in core_set
            and str(a.get("aspect", "")).lower() in ("conjunction", "opposition", "trine", "square", "sextile")
        ]

    for a in major_aspects:
        p1 = str(a.get("person1_object") or "")
        p2 = str(a.get("person2_object") or "")
        asp = str(a.get("aspect") or "").lower()
        orb = float(a.get("orb") if a.get("orb") is not None else 2.0)
        pair = {p1, p2}
        is_harm = asp in ("conjunction", "trine", "sextile")
        is_hard = asp in ("square", "opposition")
        is_conj_or_hard = asp in ("conjunction", "square", "opposition")

        # Gaussian-like proximity factor: orb 0° -> 1.6, orb 3° -> 1.0, orb 6° -> 0.35
        weight = max(0.30, 1.65 - (orb / 4.2))

        if mode == "business":
            # 1) Financial / Growth drive (Sun/Jupiter/Venus/Pluto/MC)
            if (pair & {"Jupiter", "Pluto", "Venus"}) and (pair & {"Sun", "Jupiter", "Venus", "Medium_Coeli", "Saturn"}):
                if is_harm:
                    raw_passion += 5.5 * weight
                elif is_hard:
                    raw_passion += 2.2 * weight

            # 2) Negotiations & Intellect (Mercury + Sun/Jupiter/Saturn/Uranus)
            if "Mercury" in pair:
                if is_harm:
                    raw_mental += 5.0 * weight
                elif is_hard:
                    raw_conflict += 2.2 * weight

            # 3) System & Reliability (Saturn/Jupiter + Sun/Mercury/MC/Mars)
            if pair & {"Saturn", "Jupiter"}:
                if is_harm:
                    raw_support += 5.0 * weight
                elif asp == "conjunction":
                    raw_support += 3.5 * weight

            # 4) Business Friction (Mars/Saturn/Pluto/Mercury tensions)
            if (pair & {"Mars", "Pluto", "Saturn"}) and is_hard:
                raw_conflict += 4.5 * weight
            elif p1 in {"Mars", "Saturn", "Pluto"} and p2 in {"Mars", "Saturn", "Pluto"} and is_conj_or_hard:
                raw_conflict += 5.0 * weight

        elif mode == "friendship":
            # 1) Shared Spark / Adventures (Sun/Venus/Uranus/Jupiter/Mars)
            if pair & {"Sun", "Venus", "Uranus", "Jupiter"} and (pair & {"Sun", "Moon", "Venus", "Mars", "Jupiter", "Uranus"}):
                if is_harm:
                    raw_passion += 4.8 * weight
                elif is_hard:
                    raw_passion += 1.8 * weight

            # 2) Mutual Understanding (Mercury + Sun/Moon/Uranus/Jupiter)
            if ("Mercury" in pair or "Uranus" in pair) and (pair & {"Mercury", "Sun", "Moon", "Jupiter"}):
                if is_harm:
                    raw_mental += 5.2 * weight
                elif is_hard:
                    raw_conflict += 1.8 * weight

            # 3) Loyalty & Support (Moon/Jupiter/Saturn/Venus)
            if (pair & {"Moon", "Jupiter", "Saturn"}) and is_harm:
                raw_support += 4.5 * weight

            # 4) Drama & Friction
            if p1 in {"Mars", "Saturn", "Pluto"} and p2 in {"Mars", "Saturn", "Pluto", "Moon"} and is_hard:
                raw_conflict += 4.2 * weight

        elif mode == "family":
            # 1) Warmth & Emotional Closeness (Moon/Venus/Sun/IC)
            if (pair & {"Moon", "Venus"}) and (pair & {"Sun", "Moon", "Venus", "Imum_Coeli"}):
                if is_harm:
                    raw_passion += 5.4 * weight
                elif is_hard:
                    raw_passion += 1.6 * weight

            # 2) Hearing Each Other (Moon/Mercury/Sun)
            if ("Mercury" in pair or "Moon" in pair) and (pair & {"Sun", "Moon", "Mercury"}):
                if is_harm:
                    raw_mental += 4.6 * weight
                elif is_hard:
                    raw_conflict += 2.0 * weight

            # 3) Domestic Stability & Roots (Saturn/Jupiter/Moon/Venus/IC)
            if (pair & {"Saturn", "Jupiter", "Moon", "Imum_Coeli"}) and is_harm:
                raw_support += 5.2 * weight

            # 4) Household Tension (Mars/Saturn/Pluto/Moon/Uranus)
            if (pair & {"Mars", "Saturn", "Pluto", "Uranus"}) and (pair & {"Moon", "Sun", "Mars", "Saturn"}) and is_hard:
                raw_conflict += 4.6 * weight

        else:
            # Default: "love" (and "conflict")
            if pair in ({"Venus", "Mars"}, {"Sun", "Moon"}, {"Venus", "Venus"}, {"Moon", "Venus"}, {"Sun", "Venus"}):
                if is_harm:
                    raw_passion += 6.2 * weight
                elif is_hard:
                    raw_passion += 3.6 * weight
            elif (pair & {"Venus", "Mars", "Pluto"}) and (pair & {"Ascendant", "Descendant", "Sun", "Moon"}):
                if is_harm:
                    raw_passion += 4.2 * weight
                elif is_hard:
                    raw_passion += 2.5 * weight

            if "Mercury" in pair:
                if is_harm:
                    raw_mental += 4.8 * weight
                elif is_hard:
                    raw_conflict += 1.8 * weight
            elif pair in ({"Sun", "Moon"}, {"Moon", "Moon"}) and is_harm:
                raw_mental += 3.0 * weight

            if pair & {"Jupiter", "Saturn"} and is_harm:
                raw_support += (4.8 if "Jupiter" in pair else 3.8) * weight
            elif pair & {"Moon", "Sun"} and (pair & {"Venus", "Jupiter"}) and is_harm:
                raw_support += 3.2 * weight

            if p1 in {"Mars", "Saturn", "Pluto"} and p2 in {"Mars", "Saturn", "Pluto"} and is_conj_or_hard:
                raw_conflict += 5.2 * weight
            elif ("Saturn" in pair or "Pluto" in pair or "Mars" in pair) and (pair & {"Sun", "Moon", "Venus"}) and is_hard:
                raw_conflict += 3.6 * weight

    # Small House Overlay boost for attraction / shared infrastructure
    if isinstance(overlays, dict):
        for ov in (overlays.get("owner_planets_in_partner_houses") or []) + (overlays.get("partner_planets_in_owner_houses") or []):
            pl = str(ov.get("planet") or "")
            hs = ov.get("in_partner_house")
            if pl in ("Sun", "Moon", "Venus", "Mars") and hs in (1, 5, 7, 8):
                raw_passion += 1.8 if mode in ("love", "family") else 1.0
            if pl in ("Sun", "Mercury", "Jupiter", "Saturn") and hs in (2, 6, 10, 11):
                raw_support += 2.0 if mode == "business" else 1.2
            if pl in ("Mercury", "Jupiter") and hs in (3, 9, 11):
                raw_mental += 1.6

    calib = _MODE_CALIBRATION.get(mode, _MODE_CALIBRATION["love"])
    love_idx = _norm_100(raw_passion, calib["passion"], floor=12)
    mental_idx = _norm_100(raw_mental, calib["mental"], floor=15)
    support_idx = _norm_100(raw_support, calib["support"], floor=15)
    conflict_idx = _norm_100(raw_conflict, calib["conflict"], floor=8)

    seals = detect_synastry_seals(aspects, overlays=overlays)
    has_unhappiness_or_conflict = any(m["kind"] in ("seal_of_unhappiness", "conflict_seal") for m in seals)
    avg_pos = (love_idx + mental_idx + support_idx) / 3.0

    if conflict_idx >= 68 and avg_pos < 60:
        summary_verdict = "tense"
    elif love_idx >= 72 and conflict_idx >= 45:
        summary_verdict = "passionate"
    elif has_unhappiness_or_conflict and avg_pos >= 55:
        summary_verdict = "karmic"
    elif avg_pos >= 62 and conflict_idx <= 52:
        summary_verdict = "harmonious"
    else:
        summary_verdict = "balanced"

    scoring = {
        "love_passion_index": love_idx,
        "mental_index": mental_idx,
        "support_index": support_idx,
        "conflict_index": conflict_idx,
    }

    return {
        "relation_kind": mode,
        "scoring": scoring,
        "summary_verdict": summary_verdict,
        "seals": seals,
        "key_markers": seals,
    }

import datetime
import math
import os
from typing import Any, Dict, List, Optional, Tuple

import swisseph as swe

from app.engine.calculators.solar_calc import get_utc_jd
from app.engine.core.constants import SIGNS_SHORT
from app.engine.core.models import BirthInput
from app.engine.core.utils import get_house_for_degree, get_utc_jd_from_input

if os.path.exists("/usr/share/swisseph"):
    swe.set_ephe_path("/usr/share/swisseph")

TROPICAL_YEAR = 365.242199

DIRECTION_ASPECT_ANGLES: Dict[str, float] = {
    "Conjunction": 0.0,
    "Opposition": 180.0,
    "Trine": 120.0,
    "Square": 90.0,
    "Sextile": 60.0,
    "Quincunx": 150.0,
    "Sesquiquadrate": 135.0,
    "Semisquare": 45.0,
    "Semisextile": 30.0,
    "Quintile": 72.0,
    "Biquintile": 144.0,
}

MAJOR_ASPECT_ANGLES: Dict[str, float] = {
    "Conjunction": 0.0,
    "Opposition": 180.0,
    "Trine": 120.0,
    "Square": 90.0,
    "Sextile": 60.0,
}

MAJOR_ASPECTS = {"Conjunction", "Opposition", "Trine", "Square", "Sextile"}

KEY_PLANETS = {
    "Sun",
    "Moon",
    "Mercury",
    "Venus",
    "Mars",
    "Jupiter",
    "Saturn",
    "Uranus",
    "Neptune",
    "Pluto",
}

KEY_ANGLES = {
    "Ascendant",
    "Descendant",
    "Medium_Coeli",
    "Imum_Coeli",
}

KEY_POINTS = KEY_PLANETS | KEY_ANGLES
LUMINARY_PLANETS = {"Sun", "Moon"}
PERSONAL_PLANETS = {"Mercury", "Venus", "Mars"}
INGRESS_BODIES = (
    "Sun",
    "Moon",
    "Mercury",
    "Venus",
    "Mars",
    "Jupiter",
    "Saturn",
    "Ascendant",
    "Medium_Coeli",
)
HOUSE_INGRESS_BODIES = ("Sun", "Moon", "Venus", "Mars", "Ascendant", "Medium_Coeli")

ASPECT_PRIORITY_BONUS = {
    "Conjunction": 40.0,
    "Opposition": 32.0,
    "Square": 30.0,
    "Trine": 22.0,
    "Sextile": 16.0,
}

SPHERE_ORDER = ("finance", "career", "education", "love", "family", "health")

_AXIS_OF_ANGLE: Dict[str, str] = {
    "Ascendant": "AXIS_ASC_DSC",
    "Descendant": "AXIS_ASC_DSC",
    "Medium_Coeli": "AXIS_MC_IC",
    "Imum_Coeli": "AXIS_MC_IC",
}

_MIRROR_AXIS_OF_POINT: Dict[str, str] = {
    **_AXIS_OF_ANGLE,
    "House_2": "AXIS_H2_H8",
    "House_8": "AXIS_H2_H8",
    "House_3": "AXIS_H3_H9",
    "House_9": "AXIS_H3_H9",
    "House_5": "AXIS_H5_H11",
    "House_11": "AXIS_H5_H11",
    "House_6": "AXIS_H6_H12",
    "House_12": "AXIS_H6_H12",
    "True_North_Lunar_Node": "AXIS_TRUE_NODES",
    "True_South_Lunar_Node": "AXIS_TRUE_NODES",
    "Mean_North_Lunar_Node": "AXIS_MEAN_NODES",
    "Mean_South_Lunar_Node": "AXIS_MEAN_NODES",
    "North_Node": "AXIS_SIMPLE_NODES",
    "South_Node": "AXIS_SIMPLE_NODES",
}

_AXIS_SCOPE_TAG: Dict[str, str] = {
    "AXIS_ASC_DSC": "ASC_DSC",
    "AXIS_MC_IC": "MC_IC",
    "AXIS_H2_H8": "H2_H8",
    "AXIS_H3_H9": "H3_H9",
    "AXIS_H5_H11": "H5_H11",
    "AXIS_H6_H12": "H6_H12",
    "AXIS_TRUE_NODES": "NODES",
    "AXIS_MEAN_NODES": "NODES",
    "AXIS_SIMPLE_NODES": "NODES",
}

_MIRROR_FAMILY: Dict[str, str] = {
    "Conjunction": "0_180",
    "Opposition": "0_180",
    "Trine": "60_120",
    "Sextile": "60_120",
    "Square": "90",
    "Semisextile": "30_150",
    "Quincunx": "30_150",
    "Semisquare": "45_135",
    "Sesquiquadrate": "45_135",
    "Quintile": "72_144",
    "Biquintile": "72_144",
}

_MIRROR_ASPECT_PRIORITY: Dict[str, int] = {
    "Conjunction": 0,
    "Trine": 1,
    "Sextile": 2,
    "Square": 3,
    "Opposition": 4,
    "Semisextile": 5,
    "Quincunx": 6,
    "Semisquare": 7,
    "Sesquiquadrate": 8,
    "Quintile": 9,
    "Biquintile": 10,
}

_ANGLE_PREFERENCE: Dict[str, int] = {
    "Ascendant": 0,
    "Medium_Coeli": 1,
    "Descendant": 2,
    "Imum_Coeli": 3,
    "House_2": 4,
    "House_3": 5,
    "House_5": 6,
    "House_6": 7,
    "House_8": 8,
    "House_9": 9,
    "House_11": 10,
    "House_12": 11,
    "True_North_Lunar_Node": 12,
    "True_South_Lunar_Node": 13,
    "Mean_North_Lunar_Node": 14,
    "Mean_South_Lunar_Node": 15,
    "North_Node": 16,
    "South_Node": 17,
}


def _mirror_axis_sort_tuple(dp_norm: str, np_norm: str, aspect_name: str, val: float) -> Tuple[int, int, int, float]:
    return (
        _MIRROR_ASPECT_PRIORITY.get(aspect_name, 99),
        _ANGLE_PREFERENCE.get(np_norm, 99),
        _ANGLE_PREFERENCE.get(dp_norm, 99),
        round(float(val), 6),
    )


def _axis_scope_for_hit(dp_norm: str, np_norm: str, aspect_name: str) -> Optional[str]:
    if aspect_name != "Square":
        return None
    if np_norm in _MIRROR_AXIS_OF_POINT:
        return _AXIS_SCOPE_TAG.get(_MIRROR_AXIS_OF_POINT[np_norm])
    if dp_norm in _MIRROR_AXIS_OF_POINT:
        return _AXIS_SCOPE_TAG.get(_MIRROR_AXIS_OF_POINT[dp_norm])
    return None


def _norm_point(name: str) -> str:
    s = (name or "").strip()
    low = s.lower()
    if low in ("asc", "ascendant", "house_1"):
        return "Ascendant"
    if low in ("dsc", "desc", "descendant", "house_7"):
        return "Descendant"
    if low in ("mc", "medium_coeli", "house_10"):
        return "Medium_Coeli"
    if low in ("ic", "imum_coeli", "house_4"):
        return "Imum_Coeli"
    return s


def _swe_sun_lon(jd_utc: float) -> float:
    try:
        res, _ = swe.calc_ut(jd_utc, swe.SUN, swe.FLG_SWIEPH)
    except Exception:
        res, _ = swe.calc_ut(jd_utc, swe.SUN, swe.FLG_MOSEPH)
    return float(res[0]) % 360.0


def _jd_to_ymd(jd_utc: float) -> str:
    y, m, d, hour_f = swe.revjul(jd_utc)
    # Handle rounding cleanly and always format 4-digit year (glibc strftime("%Y") omits leading zeros for y < 1000)
    safe_y = max(1, min(9999, int(y)))
    base = datetime.datetime(safe_y, int(m), int(d)) + datetime.timedelta(hours=float(hour_f))
    return f"{base.year:04d}-{base.month:02d}-{base.day:02d}"


def _parse_year(ymd: str) -> int:
    return int(str(ymd).split("-", 1)[0])


def get_natal_jd_utc(natal_inp: BirthInput) -> float:
    return (
        get_utc_jd_from_input(natal_inp)
        if (natal_inp.tz and "/" in str(natal_inp.tz))
        else get_utc_jd(natal_inp)
    )


def _solar_arc_at_age(natal_jd_utc: float, sun_natal: float, age_in_years: float) -> float:
    progressed_jd_utc = natal_jd_utc + age_in_years
    sun_prog = _swe_sun_lon(progressed_jd_utc)
    raw_diff = (sun_prog - sun_natal) % 360.0
    expected_deg = age_in_years * (360.0 / TROPICAL_YEAR)
    full_cycles = round((expected_deg - raw_diff) / 360.0)
    return raw_diff + 360.0 * full_cycles


class _ArcTimeConverter:
    """Fast bidirectional arc <-> JD/date converter for symbolic and solar_arc modes."""

    def __init__(self, natal_jd_utc: float, mode: str, age_min: float, age_max: float):
        self.natal_jd_utc = float(natal_jd_utc)
        self.mode = "solar_arc" if (mode or "symbolic").lower() == "solar_arc" else "symbolic"
        self.knots: List[Tuple[float, float]] = []

        if self.mode == "solar_arc":
            sun_natal = _swe_sun_lon(self.natal_jd_utc)
            lo = math.floor(age_min) - 1
            hi = math.ceil(age_max) + 1
            for age_k in range(int(lo), int(hi) + 1):
                arc_k = _solar_arc_at_age(self.natal_jd_utc, sun_natal, float(age_k))
                self.knots.append((arc_k, float(age_k)))

    def arc_for_age(self, age_years: float) -> float:
        if self.mode == "symbolic":
            return float(age_years)
        knots = self.knots
        if not knots:
            return float(age_years)
        if age_years <= knots[0][1]:
            a0, t0 = knots[0]
            a1, t1 = knots[min(1, len(knots) - 1)]
            slope = (a1 - a0) / max(1e-6, t1 - t0)
            return a0 + (age_years - t0) * slope
        for i in range(len(knots) - 1):
            a0, t0 = knots[i]
            a1, t1 = knots[i + 1]
            if t0 <= age_years <= t1:
                frac = (age_years - t0) / max(1e-6, t1 - t0)
                return a0 + frac * (a1 - a0)
        a0, t0 = knots[-2]
        a1, t1 = knots[-1]
        slope = (a1 - a0) / max(1e-6, t1 - t0)
        return a1 + (age_years - t1) * slope

    def age_for_arc(self, arc_deg: float) -> float:
        if self.mode == "symbolic":
            return float(arc_deg)
        knots = self.knots
        if not knots:
            return float(arc_deg)
        if arc_deg <= knots[0][0]:
            a0, t0 = knots[0]
            a1, t1 = knots[min(1, len(knots) - 1)]
            slope = (t1 - t0) / max(1e-6, a1 - a0)
            return t0 + (arc_deg - a0) * slope
        for i in range(len(knots) - 1):
            a0, t0 = knots[i]
            a1, t1 = knots[i + 1]
            if a0 <= arc_deg <= a1:
                frac = (arc_deg - a0) / max(1e-6, a1 - a0)
                return t0 + frac * (t1 - t0)
        a0, t0 = knots[-2]
        a1, t1 = knots[-1]
        slope = (t1 - t0) / max(1e-6, a1 - a0)
        return t1 + (arc_deg - a1) * slope

    def jd_for_arc(self, arc_deg: float) -> float:
        age = self.age_for_arc(arc_deg)
        return self.natal_jd_utc + age * TROPICAL_YEAR

    def date_for_arc(self, arc_deg: float) -> Tuple[str, float]:
        age = self.age_for_arc(arc_deg)
        jd = self.natal_jd_utc + age * TROPICAL_YEAR
        return _jd_to_ymd(jd), round(age, 2)


def calculate_direction_arc(natal_inp: BirthInput, target_date: str, mode: str = "symbolic") -> Tuple[float, float]:
    """
    Calculates direction arc in degrees and age in tropical years.
    mode: 'symbolic' (1° = 1 tropical year) or 'solar_arc' (secondary Sun progression: 1 day = 1 year).
    """
    natal_jd_utc = get_natal_jd_utc(natal_inp)

    y_t, m_t, d_t = map(int, str(target_date)[:10].split("-"))
    target_jd_utc = swe.julday(y_t, m_t, d_t, 12.0)

    age_in_years = (target_jd_utc - natal_jd_utc) / TROPICAL_YEAR

    if (mode or "symbolic").lower() == "solar_arc":
        sun_natal = _swe_sun_lon(natal_jd_utc)
        arc_degrees = _solar_arc_at_age(natal_jd_utc, sun_natal, age_in_years)
    else:
        arc_degrees = age_in_years

    return arc_degrees, age_in_years


def calculate_directed_chart(
    natal_planets: List[Dict[str, Any]],
    natal_houses: List[Dict[str, Any]],
    arc_degrees: float,
) -> Dict[str, Any]:
    """Shifts all natal planets and house cusps by arc_degrees."""
    directed_planets = []
    for p in natal_planets:
        dir_pos = (p["abs_pos"] + arc_degrees) % 360.0
        sign_num = int(dir_pos // 30) % 12
        deg_in_sign = dir_pos % 30.0
        house_num = get_house_for_degree(dir_pos, natal_houses)

        directed_planets.append(
            {
                "name": p["name"],
                "layer": "core" if _norm_point(str(p.get("name", ""))) in KEY_POINTS else "karmic_extra",
                "sign": SIGNS_SHORT[sign_num] if sign_num < len(SIGNS_SHORT) else "",
                "sign_id": sign_num,
                "degree": deg_in_sign,
                "abs_pos": round(dir_pos, 4),
                "house": house_num,
                "is_retro": p.get("is_retro", False),
                "speed": p.get("speed", 0.0),
            }
        )

    directed_houses = []
    for h in natal_houses:
        dir_pos = (h["abs_pos"] + arc_degrees) % 360.0
        sign_num = int(dir_pos // 30) % 12
        deg_in_sign = dir_pos % 30.0

        directed_houses.append(
            {
                "house": h["house"],
                "name": h.get("name", f"House_{h['house']}"),
                "sign": SIGNS_SHORT[sign_num] if sign_num < len(SIGNS_SHORT) else "",
                "sign_id": sign_num,
                "degree": deg_in_sign,
                "abs_pos": round(dir_pos, 4),
            }
        )

    return {
        "planets": directed_planets,
        "houses": directed_houses,
    }


def compute_sphere_codes(
    dp_norm: str,
    np_norm: str,
    aspect_name: str,
    natal_houses_map: Optional[Dict[str, int]] = None,
) -> List[str]:
    """
    Tags a directional aspect with language-independent life-sphere codes synchronized with UniversalAIDossier:
    'finance', 'career', 'education', 'love', 'family', 'health'.
    """
    codes = set()
    pts = {dp_norm, np_norm}
    h_map = natal_houses_map or {}
    houses_involved = {
        h_map.get(dp_norm),
        h_map.get(np_norm),
    }
    if dp_norm.startswith("House_"):
        try:
            houses_involved.add(int(dp_norm.split("_")[1]))
        except Exception:
            pass
    if np_norm.startswith("House_"):
        try:
            houses_involved.add(int(np_norm.split("_")[1]))
        except Exception:
            pass

    if 2 in houses_involved or 8 in houses_involved:
        codes.add("finance")
    if (pts & {"Jupiter", "Venus", "Pluto"}) and (
        pts & {"Sun", "Pluto", "Jupiter", "Venus", "Medium_Coeli"} or 2 in houses_involved or 8 in houses_involved
    ):
        codes.add("finance")

    if "Medium_Coeli" in pts or 10 in houses_involved:
        codes.add("career")
    if pts & {"Saturn", "Jupiter", "Sun"} and (10 in houses_involved or "Medium_Coeli" in pts or "Ascendant" in pts):
        codes.add("career")

    if 3 in houses_involved or 9 in houses_involved:
        codes.add("education")
    if (pts & {"Mercury", "Jupiter", "Uranus"}) and (
        3 in houses_involved or 9 in houses_involved or (pts & {"Mercury", "Uranus"})
    ):
        codes.add("education")

    if "Descendant" in pts or 7 in houses_involved or 5 in houses_involved:
        codes.add("love")
    if "Venus" in pts and (
        pts & {"Ascendant", "Descendant", "Sun", "Moon", "Jupiter", "Mars"} or 7 in houses_involved or 5 in houses_involved
    ):
        codes.add("love")

    if "Imum_Coeli" in pts or 4 in houses_involved:
        codes.add("family")
    if "Moon" in pts and (pts & {"Ascendant", "Imum_Coeli", "Saturn", "Venus"} or 4 in houses_involved):
        codes.add("family")

    if 6 in houses_involved or 12 in houses_involved or 1 in houses_involved:
        codes.add("health")
    if (pts & {"Mars", "Saturn", "Pluto", "Neptune"}) and (
        6 in houses_involved
        or 12 in houses_involved
        or (aspect_name in ("Conjunction", "Opposition", "Square") and (pts & {"Ascendant", "Sun", "Moon"}))
    ):
        codes.add("health")

    if not codes:
        if pts & {"Sun", "Saturn"}:
            codes.add("career")
        elif pts & {"Mercury", "Uranus"}:
            codes.add("education")
        elif "Venus" in pts:
            codes.add("love")
        elif "Moon" in pts:
            codes.add("family")
        elif "Jupiter" in pts:
            codes.add("finance")
        elif pts & {"Mars", "Pluto", "Neptune"}:
            codes.add("health")
        else:
            codes.add("career")

    return [c for c in SPHERE_ORDER if c in codes][:3]


def _compute_priority_score(
    dp_norm: str,
    np_norm: str,
    aspect_name: str,
    orb: float,
    max_orb: float,
    tier: str,
) -> float:
    score = 1000.0 if tier == "major" else 0.0

    dp_is_angle = dp_norm in KEY_ANGLES
    np_is_angle = np_norm in KEY_ANGLES
    is_angular = dp_is_angle or np_is_angle

    if is_angular:
        score += 400.0
        if dp_is_angle and np_norm in LUMINARY_PLANETS or np_is_angle and dp_norm in LUMINARY_PLANETS:
            score += 90.0
        elif dp_is_angle and np_norm in PERSONAL_PLANETS or np_is_angle and dp_norm in PERSONAL_PLANETS:
            score += 65.0
        elif dp_is_angle and np_is_angle:
            score += 45.0

    if dp_norm in LUMINARY_PLANETS or np_norm in LUMINARY_PLANETS:
        score += 220.0
        if dp_norm in LUMINARY_PLANETS and np_norm in LUMINARY_PLANETS:
            score += 40.0

    if dp_norm in PERSONAL_PLANETS or np_norm in PERSONAL_PLANETS:
        score += 110.0

    score += ASPECT_PRIORITY_BONUS.get(aspect_name, 4.0)

    denom = max(float(max_orb), 1e-6)
    exactness_ratio = max(0.0, 1.0 - (orb / denom))
    score += exactness_ratio * 50.0
    return round(score, 2)


def _signed_mod_diff(a: float, b: float) -> float:
    d = (a - b) % 360.0
    return d - 360.0 if d > 180.0 else d


def _exact_timing_for_aspect(
    dp_pos: float,
    np_pos: float,
    target_angle: float,
    arc_degrees: Optional[float],
    conv: Optional[_ArcTimeConverter],
) -> Tuple[Optional[str], Optional[str]]:
    if conv is None or arc_degrees is None:
        return None, None
    delta = _signed_mod_diff(dp_pos, np_pos)
    candidates = (
        (0.0,)
        if target_angle == 0.0
        else ((180.0,) if target_angle == 180.0 else (target_angle, -target_angle))
    )
    signed_err = min((_signed_mod_diff(sa, delta) for sa in candidates), key=abs)
    exact_date, _ = conv.date_for_arc(float(arc_degrees) + signed_err)
    return exact_date, exact_date[:7]


def calculate_directional_aspects(
    directed_planets: List[Dict[str, Any]],
    directed_houses: List[Dict[str, Any]],
    natal_planets: List[Dict[str, Any]],
    natal_houses: List[Dict[str, Any]],
    max_orb: float = 1.0,
    arc_degrees: Optional[float] = None,
    conv: Optional[_ArcTimeConverter] = None,
    target_date: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Calculates directional aspects and classifies them cleanly:
    - tier='major': strictly 10 planets + 4 axes (ASC/DSC/MC/IC) & 5 major Ptolemaic aspects with orb <= 1.0 deg.
    - tier='minor': intermediate cusps (2,3,5,6,8,9,11,12), nodes/asteroids/fictitious points, or minor aspects.
    Sorted by priority_score DESC (angular major hits first, minor hits never displace major ones).
    """
    aspects: List[Dict[str, Any]] = []
    ref_date = str(target_date)[:10] if target_date else None
    if not ref_date and conv is not None and arc_degrees is not None:
        ref_date, _ = conv.date_for_arc(float(arc_degrees))

    natal_houses_map = {
        _norm_point(str(p.get("name", ""))): int(p["house"])
        for p in natal_planets
        if p.get("house")
    }

    # 1. Directed points -> Natal points
    for dp in directed_planets:
        for np in natal_planets:
            diff = abs(dp["abs_pos"] - np["abs_pos"]) % 360.0
            if diff > 180.0:
                diff = 360.0 - diff

            for aspect_name, target_angle in DIRECTION_ASPECT_ANGLES.items():
                orb = abs(diff - target_angle)
                if orb <= max_orb:
                    ex_date, ex_month = _exact_timing_for_aspect(
                        dp["abs_pos"], np["abs_pos"], target_angle, arc_degrees, conv
                    )
                    aspects.append(
                        {
                            "directed_point": dp["name"],
                            "directed_type": "house" if _norm_point(dp["name"]) in KEY_ANGLES else "planet",
                            "natal_point": np["name"],
                            "natal_type": "house" if _norm_point(np["name"]) in KEY_ANGLES else "planet",
                            "aspect": aspect_name,
                            "angle": target_angle,
                            "orb": round(orb, 4),
                            "exactness": round(1.0 - (orb / max_orb), 2) if max_orb > 0 else 1.0,
                            "is_major": aspect_name in MAJOR_ASPECTS,
                            "exact_date": ex_date,
                            "exact_month": ex_month,
                            "is_applying": bool(ex_date and ref_date and ex_date >= ref_date),
                        }
                    )

    intermediate_houses = {2, 3, 5, 6, 8, 9, 11, 12}
    natal_intermediate = [nh for nh in natal_houses if nh.get("house") in intermediate_houses]
    directed_intermediate = [dh for dh in directed_houses if dh.get("house") in intermediate_houses]

    # 2. Directed points -> Natal intermediate house cusps
    for dp in directed_planets:
        for nh in natal_intermediate:
            diff = abs(dp["abs_pos"] - nh["abs_pos"]) % 360.0
            if diff > 180.0:
                diff = 360.0 - diff
            h_name = f"House_{nh['house']}"
            for aspect_name, target_angle in DIRECTION_ASPECT_ANGLES.items():
                orb = abs(diff - target_angle)
                if orb <= max_orb:
                    ex_date, ex_month = _exact_timing_for_aspect(
                        dp["abs_pos"], nh["abs_pos"], target_angle, arc_degrees, conv
                    )
                    aspects.append(
                        {
                            "directed_point": dp["name"],
                            "directed_type": "house" if _norm_point(dp["name"]) in KEY_ANGLES else "planet",
                            "natal_point": h_name,
                            "natal_type": "house",
                            "aspect": aspect_name,
                            "angle": target_angle,
                            "orb": round(orb, 4),
                            "exactness": round(1.0 - (orb / max_orb), 2) if max_orb > 0 else 1.0,
                            "is_major": aspect_name in MAJOR_ASPECTS,
                            "exact_date": ex_date,
                            "exact_month": ex_month,
                            "is_applying": bool(ex_date and ref_date and ex_date >= ref_date),
                        }
                    )

    # 3. Directed intermediate house cusps -> Natal points
    for dh in directed_intermediate:
        h_name = f"House_{dh['house']}"
        for np in natal_planets:
            diff = abs(dh["abs_pos"] - np["abs_pos"]) % 360.0
            if diff > 180.0:
                diff = 360.0 - diff
            for aspect_name, target_angle in DIRECTION_ASPECT_ANGLES.items():
                orb = abs(diff - target_angle)
                if orb <= max_orb:
                    ex_date, ex_month = _exact_timing_for_aspect(
                        dh["abs_pos"], np["abs_pos"], target_angle, arc_degrees, conv
                    )
                    aspects.append(
                        {
                            "directed_point": h_name,
                            "directed_type": "house",
                            "natal_point": np["name"],
                            "natal_type": "house" if _norm_point(np["name"]) in KEY_ANGLES else "planet",
                            "aspect": aspect_name,
                            "angle": target_angle,
                            "orb": round(orb, 4),
                            "exactness": round(1.0 - (orb / max_orb), 2) if max_orb > 0 else 1.0,
                            "is_major": aspect_name in MAJOR_ASPECTS,
                            "exact_date": ex_date,
                            "exact_month": ex_month,
                            "is_applying": bool(ex_date and ref_date and ex_date >= ref_date),
                        }
                    )

    # Deduplicate by normalized endpoints AND mirror axis pairs:
    # - Major & minor: ASC/DSC, MC/IC, House_2/8, House_3/9, House_5/11, House_6/12, North/South Nodes
    # - 0°/180° keeps the Conjunction (0°) side
    # - 90° keeps 1 axis row tagged with axis_scope ('ASC_DSC', 'MC_IC', 'H2_H8', 'H6_H12', 'NODES', ...)
    # - 60°/120° and minor mirror pairs keep the priority harmonic (primary pole preferred)
    aspects.sort(
        key=lambda a: (
            _MIRROR_ASPECT_PRIORITY.get(a["aspect"], 99),
            _ANGLE_PREFERENCE.get(_norm_point(a["natal_point"]), 99),
            _ANGLE_PREFERENCE.get(_norm_point(a["directed_point"]), 99),
            a["orb"],
        )
    )
    deduped: List[Dict[str, Any]] = []
    seen_keys = set()
    seen_mirror_groups = set()

    for a in aspects:
        dp_norm = _norm_point(a["directed_point"])
        np_norm = _norm_point(a["natal_point"])
        key = (dp_norm, a["aspect"], np_norm)
        if key in seen_keys:
            continue
        seen_keys.add(key)

        dp_axis = _MIRROR_AXIS_OF_POINT.get(dp_norm, dp_norm)
        np_axis = _MIRROR_AXIS_OF_POINT.get(np_norm, np_norm)
        if dp_norm in _MIRROR_AXIS_OF_POINT or np_norm in _MIRROR_AXIS_OF_POINT:
            mirror_key = (dp_axis, np_axis, _MIRROR_FAMILY.get(a["aspect"], a["aspect"]))
            if mirror_key in seen_mirror_groups:
                continue
            seen_mirror_groups.add(mirror_key)

        is_major_pts = (dp_norm in KEY_POINTS) and (np_norm in KEY_POINTS)
        is_major_asp = a["aspect"] in MAJOR_ASPECTS
        is_tier_major = is_major_pts and is_major_asp and (a["orb"] <= 1.0)
        tier = "major" if is_tier_major else "minor"
        is_angular = (dp_norm in KEY_ANGLES) or (np_norm in KEY_ANGLES)
        p_score = _compute_priority_score(dp_norm, np_norm, a["aspect"], a["orb"], max_orb, tier)
        spheres = compute_sphere_codes(dp_norm, np_norm, a["aspect"], natal_houses_map)
        axis_scope = _axis_scope_for_hit(dp_norm, np_norm, a["aspect"])

        enriched = {
            **a,
            "directed_point": dp_norm if dp_norm in KEY_POINTS else a["directed_point"],
            "natal_point": np_norm if np_norm in KEY_POINTS else a["natal_point"],
            "tier": tier,
            "is_angular": is_angular,
            "axis_scope": axis_scope,
            "priority_score": p_score,
            "sphere_codes": spheres,
        }
        deduped.append(enriched)

    deduped.sort(key=lambda item: (-item["priority_score"], item["orb"]))
    return deduped


def compute_sign_ingresses(
    natal_planets: List[Dict[str, Any]],
    natal_jd_utc: float,
    target_date: str,
    mode: str = "symbolic",
    converter: Optional[_ArcTimeConverter] = None,
) -> List[Dict[str, Any]]:
    """
    Detects sign ingresses of directed Sun, Moon, Mercury, Venus, Mars, ASC, MC
    across the 5-year timeline window [target_year - 1 .. target_year + 3],
    highlighting ingresses that fall in target_year.
    """
    target_year = _parse_year(str(target_date)[:10])
    jd_start = swe.julday(target_year - 1, 1, 1, 0.0)
    jd_end = swe.julday(target_year + 3, 12, 31, 23.9)
    age_lo = (jd_start - natal_jd_utc) / TROPICAL_YEAR
    age_hi = (jd_end - natal_jd_utc) / TROPICAL_YEAR

    conv = converter or _ArcTimeConverter(natal_jd_utc, mode, age_lo, age_hi)
    arc_lo = conv.arc_for_age(age_lo)
    arc_hi = conv.arc_for_age(age_hi)
    if arc_hi < arc_lo:
        arc_lo, arc_hi = arc_hi, arc_lo

    ingresses: List[Dict[str, Any]] = []
    pos_map = {_norm_point(str(p.get("name", ""))): float(p["abs_pos"]) for p in natal_planets if p.get("abs_pos") is not None}

    for body in INGRESS_BODIES:
        natal_lon = pos_map.get(body)
        if natal_lon is None:
            continue
        u0 = natal_lon + arc_lo
        u1 = natal_lon + arc_hi
        k_start = math.ceil(u0 / 30.0)
        k_end = math.floor(u1 / 30.0)
        for k in range(int(k_start), int(k_end) + 1):
            cross_lon = 30.0 * k
            arc_cross = cross_lon - natal_lon
            if not (arc_lo <= arc_cross <= arc_hi):
                continue
            exact_date, exact_age = conv.date_for_arc(arc_cross)
            ing_year = int(exact_date[:4])
            if ing_year < target_year - 1 or ing_year > target_year + 3:
                continue
            from_sign = SIGNS_SHORT[(k - 1) % 12]
            to_sign = SIGNS_SHORT[k % 12]
            ingresses.append(
                {
                    "planet": body,
                    "from_sign": from_sign,
                    "to_sign": to_sign,
                    "exact_date": exact_date,
                    "exact_month": exact_date[:7],
                    "year": ing_year,
                    "is_current_year": ing_year == target_year,
                    "age_years": exact_age,
                }
            )

    ingresses.sort(key=lambda item: item["exact_date"])
    return ingresses


def compute_house_ingresses(
    natal_planets: List[Dict[str, Any]],
    natal_houses: List[Dict[str, Any]],
    natal_jd_utc: float,
    target_date: str,
    mode: str = "symbolic",
    converter: Optional[_ArcTimeConverter] = None,
) -> List[Dict[str, Any]]:
    """
    Detects natal house cusp crossings for directed Sun, Moon, Venus, Mars, Ascendant, and Medium_Coeli
    across the 5-year timeline window [target_year - 1 .. target_year + 3].
    """
    target_str = str(target_date)[:10]
    target_year = int(target_str[:4])
    jd_start = swe.julday(target_year - 1, 1, 1, 0.0)
    jd_end = swe.julday(target_year + 3, 12, 31, 23.9)
    age_lo = (jd_start - natal_jd_utc) / TROPICAL_YEAR
    age_hi = (jd_end - natal_jd_utc) / TROPICAL_YEAR

    conv = converter or _ArcTimeConverter(natal_jd_utc, mode, age_lo, age_hi)
    arc_lo = conv.arc_for_age(age_lo)
    arc_hi = conv.arc_for_age(age_hi)
    if arc_hi < arc_lo:
        arc_lo, arc_hi = arc_hi, arc_lo

    pos_map = {_norm_point(str(p.get("name", ""))): float(p["abs_pos"]) for p in natal_planets if p.get("abs_pos") is not None}
    cusps: List[Tuple[int, float, str]] = []
    for h in natal_houses or []:
        if h.get("abs_pos") is None or not h.get("house"):
            continue
        cusps.append((int(h["house"]), float(h["abs_pos"]) % 360.0, str(h.get("sign") or "")))

    house_ingresses: List[Dict[str, Any]] = []
    seen_events = set()

    for body in HOUSE_INGRESS_BODIES:
        natal_lon = pos_map.get(body)
        if natal_lon is None:
            continue
        u0 = natal_lon + arc_lo
        u1 = natal_lon + arc_hi
        for h_num, cusp_pos, cusp_sign in cusps:
            k_start = math.ceil((u0 - cusp_pos) / 360.0)
            k_end = math.floor((u1 - cusp_pos) / 360.0)
            for k in range(int(k_start), int(k_end) + 1):
                arc_cross = cusp_pos + 360.0 * k - natal_lon
                if not (arc_lo <= arc_cross <= arc_hi) or abs(arc_cross) < 0.05:
                    continue
                exact_date, exact_age = conv.date_for_arc(arc_cross)
                ing_year = int(exact_date[:4])
                if ing_year < target_year - 1 or ing_year > target_year + 3:
                    continue
                from_house = get_house_for_degree((cusp_pos - 0.05) % 360.0, natal_houses)
                to_house = get_house_for_degree((cusp_pos + 0.05) % 360.0, natal_houses)
                if from_house == to_house:
                    continue
                ev_key = (body, from_house, to_house, exact_date)
                if ev_key in seen_events:
                    continue
                seen_events.add(ev_key)
                house_ingresses.append(
                    {
                        "planet": body,
                        "from_house": from_house,
                        "to_house": to_house,
                        "cusp_sign": cusp_sign,
                        "exact_date": exact_date,
                        "exact_month": exact_date[:7],
                        "year": ing_year,
                        "is_current_year": ing_year == target_year,
                        "is_applying": bool(exact_date >= target_str),
                        "age_years": exact_age,
                    }
                )

    house_ingresses.sort(key=lambda item: item["exact_date"])
    return house_ingresses


def find_nearest_sign_ingress(
    natal_planets: List[Dict[str, Any]],
    natal_jd_utc: float,
    target_date: str,
    mode: str = "symbolic",
) -> Optional[Dict[str, Any]]:
    """
    Finds the earliest upcoming sign ingress after target_date (within +35 years),
    so the UI can always surface the next zodiac transition even when the 5-year window has none.
    """
    y_t, m_t, d_t = map(int, str(target_date)[:10].split("-"))
    target_jd = swe.julday(y_t, m_t, d_t, 12.0)
    age_now = (target_jd - natal_jd_utc) / TROPICAL_YEAR
    age_horizon = age_now + 35.0
    conv = _ArcTimeConverter(natal_jd_utc, mode, age_now, age_horizon)
    arc_now = conv.arc_for_age(age_now)
    arc_horizon = conv.arc_for_age(age_horizon)
    if arc_horizon < arc_now:
        arc_now, arc_horizon = arc_horizon, arc_now

    pos_map = {_norm_point(str(p.get("name", ""))): float(p["abs_pos"]) for p in natal_planets if p.get("abs_pos") is not None}
    best: Optional[Dict[str, Any]] = None

    for body in INGRESS_BODIES:
        natal_lon = pos_map.get(body)
        if natal_lon is None:
            continue
        k_next = math.floor((natal_lon + arc_now) / 30.0) + 1
        arc_cross = 30.0 * k_next - natal_lon
        if arc_cross <= arc_now or arc_cross > arc_horizon:
            continue
        exact_date, exact_age = conv.date_for_arc(arc_cross)
        cand = {
            "planet": body,
            "from_sign": SIGNS_SHORT[(k_next - 1) % 12],
            "to_sign": SIGNS_SHORT[k_next % 12],
            "exact_date": exact_date,
            "exact_month": exact_date[:7],
            "year": _parse_year(exact_date),
            "is_current_year": False,
            "age_years": exact_age,
        }
        if best is None or cand["exact_date"] < best["exact_date"]:
            best = cand

    return best


def scan_five_year_timeline(
    natal_planets: List[Dict[str, Any]],
    natal_jd_utc: float,
    target_date: str,
    mode: str = "symbolic",
    converter: Optional[_ArcTimeConverter] = None,
) -> Tuple[List[Dict[str, Any]], _ArcTimeConverter]:
    """
    Ultra-fast (< 10ms) pure-math + SwissEph scan across 5 calendar years [target_year - 1 .. target_year + 3].
    Finds all exact 0.00-orb major aspects among 10 planets + 4 angles and builds yearly intensity bars.
    """
    target_year = _parse_year(str(target_date)[:10])
    years = list(range(target_year - 1, target_year + 4))

    jd_start = swe.julday(years[0], 1, 1, 0.0)
    jd_end = swe.julday(years[-1], 12, 31, 23.9)
    age_start = (jd_start - natal_jd_utc) / TROPICAL_YEAR
    age_end = (jd_end - natal_jd_utc) / TROPICAL_YEAR

    conv = converter or _ArcTimeConverter(natal_jd_utc, mode, age_start, age_end)
    arc_min = conv.arc_for_age(age_start)
    arc_max = conv.arc_for_age(age_end)
    if arc_max < arc_min:
        arc_min, arc_max = arc_max, arc_min

    pts: List[Tuple[str, float, int]] = []
    natal_houses_map: Dict[str, int] = {}
    seen_pts = set()
    for p in natal_planets:
        pname = _norm_point(str(p.get("name", "")))
        if pname in KEY_POINTS and pname not in seen_pts and p.get("abs_pos") is not None:
            seen_pts.add(pname)
            h_num = int(p.get("house") or 0)
            if h_num:
                natal_houses_map[pname] = h_num
            pts.append((pname, float(p["abs_pos"]) % 360.0, h_num))

    raw_candidates: List[Dict[str, Any]] = []
    seen_hits = set()

    # Exact solutions of ((dp_lon + arc) - np_lon) = +-angle (mod 360) for arc in [arc_min, arc_max]
    k_lo = math.floor(arc_min / 360.0) - 1
    k_hi = math.ceil(arc_max / 360.0) + 1

    for dp_name, dp_lon, _ in pts:
        for np_name, np_lon, _ in pts:
            for aspect_name, angle in MAJOR_ASPECT_ANGLES.items():
                signed_angles = (0.0,) if angle == 0.0 else ((180.0,) if angle == 180.0 else (angle, -angle))
                for signed_a in signed_angles:
                    base_arc = (np_lon + signed_a - dp_lon) % 360.0
                    for k in range(int(k_lo), int(k_hi) + 1):
                        exact_arc = base_arc + 360.0 * k
                        if not (arc_min <= exact_arc <= arc_max):
                            continue
                        # Ignore trivial 0-degree natal self-conjunction at birth
                        if dp_name == np_name and abs(exact_arc) < 0.15 and angle == 0.0:
                            continue

                        exact_date, exact_age = conv.date_for_arc(exact_arc)
                        yr = _parse_year(exact_date)
                        if yr < years[0] or yr > years[-1]:
                            continue

                        dedup_key = (dp_name, aspect_name, np_name, yr, round(exact_arc, 2))
                        if dedup_key in seen_hits:
                            continue
                        seen_hits.add(dedup_key)

                        is_angular = (dp_name in KEY_ANGLES) or (np_name in KEY_ANGLES)
                        has_lum = (dp_name in LUMINARY_PLANETS) or (np_name in LUMINARY_PLANETS)
                        has_pers = (dp_name in PERSONAL_PLANETS) or (np_name in PERSONAL_PLANETS)
                        base_w = 22.0 if is_angular else (14.0 if has_lum else (9.0 if has_pers else 5.0))
                        asp_mult = 1.25 if aspect_name == "Conjunction" else (1.15 if aspect_name in ("Opposition", "Square") else 1.0)
                        weight = round(base_w * asp_mult, 1)

                        raw_candidates.append(
                            {
                                "directed_point": dp_name,
                                "natal_point": np_name,
                                "aspect": aspect_name,
                                "angle": angle,
                                "exact_arc": round(exact_arc, 4),
                                "exact_date": exact_date,
                                "exact_month": exact_date[:7],
                                "year": yr,
                                "age_years": exact_age,
                                "is_angular": is_angular,
                                "axis_scope": _axis_scope_for_hit(dp_name, np_name, aspect_name),
                                "sphere_codes": compute_sphere_codes(dp_name, np_name, aspect_name, natal_houses_map),
                                "weight": weight,
                            }
                        )

    # Collapse mirror axis twins (ASC/DSC, MC/IC) before building yearly peaks and intensities
    raw_candidates.sort(
        key=lambda h: _mirror_axis_sort_tuple(
            h["directed_point"],
            h["natal_point"],
            h["aspect"],
            h["exact_arc"],
        )
    )
    all_hits: List[Dict[str, Any]] = []
    seen_mirror_hits = set()
    for hit in raw_candidates:
        dp_name = hit["directed_point"]
        np_name = hit["natal_point"]
        if dp_name in _AXIS_OF_ANGLE or np_name in _AXIS_OF_ANGLE:
            dp_axis = _AXIS_OF_ANGLE.get(dp_name, dp_name)
            np_axis = _AXIS_OF_ANGLE.get(np_name, np_name)
            mirror_hit_key = (
                dp_axis,
                np_axis,
                _MIRROR_FAMILY.get(hit["aspect"], hit["aspect"]),
                round(float(hit["exact_arc"]), 2),
            )
            if mirror_hit_key in seen_mirror_hits:
                continue
            seen_mirror_hits.add(mirror_hit_key)
        all_hits.append(hit)

    by_year: Dict[int, List[Dict[str, Any]]] = {y: [] for y in years}
    for hit in all_hits:
        if hit["year"] in by_year:
            by_year[hit["year"]].append(hit)

    yearly_peaks: List[Dict[str, Any]] = []
    for y in years:
        y_hits = sorted(by_year[y], key=lambda h: (-h["weight"], h["exact_date"]))
        raw_weight = sum(h["weight"] for h in y_hits)
        angular_cnt = sum(1 for h in y_hits if h["is_angular"])
        # Smooth saturation into 15..98 range
        intensity = int(round(max(15.0, min(98.0, 20.0 + raw_weight * 0.72 + angular_cnt * 4.5)))) if y_hits else 18

        yearly_peaks.append(
            {
                "year": y,
                "intensity": intensity,
                "exact_count": len(y_hits),
                "angular_count": angular_cnt,
                "exacts": [
                    {
                        "directed_point": h["directed_point"],
                        "aspect": h["aspect"],
                        "natal_point": h["natal_point"],
                        "exact_date": h["exact_date"],
                        "exact_month": h["exact_month"],
                        "is_angular": h["is_angular"],
                        "axis_scope": h.get("axis_scope"),
                        "sphere_codes": h["sphere_codes"],
                        "weight": h["weight"],
                    }
                    for h in y_hits[:6]
                ],
            }
        )

    return yearly_peaks, conv


def compute_year_intensity_score(
    aspects: List[Dict[str, Any]],
    ingresses: Optional[List[Dict[str, Any]]] = None,
    yearly_peaks: Optional[List[Dict[str, Any]]] = None,
    target_date: Optional[str] = None,
) -> int:
    # Single canonical source of truth: exact match with the selected year's bar in yearly_peaks
    if yearly_peaks and target_date:
        ty = _parse_year(str(target_date)[:10])
        for yp in yearly_peaks:
            if yp.get("year") == ty and yp.get("intensity") is not None:
                return int(max(15, min(98, round(float(yp["intensity"])))))

    major_aspects = [a for a in aspects if a.get("tier") == "major"]
    angular_major = sum(1 for a in major_aspects if a.get("is_angular"))
    orb_sum = sum(max(0.1, 1.0 - float(a.get("orb", 1.0))) * (1.8 if a.get("is_angular") else 1.0) for a in major_aspects)
    base = 20.0 + orb_sum * 9.5 + angular_major * 7.5 + len(ingresses or []) * 4.0
    return int(max(15, min(98, round(base))))

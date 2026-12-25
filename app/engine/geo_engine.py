import swisseph as swe
import math
import os
import time
import requests
import numpy as np
from typing import Dict, Any, List, Optional, Set, Tuple

from app.engine.core.models import BirthInput
from kerykeion import AstrologicalSubjectFactory
from app.engine.core.utils import measure_time, get_utc_jd_from_input, tz_to_pytz, parse_ymd, parse_hm
from app.engine.core.constants import SWISSEPH_OBJECTS, SIGNS_SHORT
from app.engine.core.geo_math import (
    to_dms, normalize_lon, generate_geodesic_path, 
    calculate_bearing, interpolate_dateline, destination_point
)
from app.engine.analyzers.astro_goals_matrix import ASTRO_GOALS_MATRIX, get_goal_profile
from app.engine.analyzers.house_system_router import determine_house_system
from app.engine.calculators.solar_calc import find_exact_solar_return_jd
from app.geo.cities import get_major_cities
from app.geo.resorts import get_resorts_catalog
from app.geo.regions import (
    COUNTRY_TO_REGION,
    get_macroregion,
    normalize_region,
    resolve_country_code_from_coords,
)

RELOCATION_ALGO_VERSION = "reloc_v7"
LS_ALGO_VERSION = "ls_v5"
VACATION_ALGO_VERSION = "vac_v1"
SOLAR_VACATION_ALGO_VERSION = "solar_vac_v1"

_GENERAL_CORE_PLANETS: Set[str] = {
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

_KARMIC_EXTRA_PLANETS: Set[str] = {
    "Ceres",
    "Pallas",
    "Juno",
    "Vesta",
    "Selena",
    "Mean_Lilith",
    "Chiron",
    "Vertex",
    "Fortune",
    "True_North_Lunar_Node",
    "North_Node",
    "South_Node",
    "Node",
    "Lilith",
}

_ATLAS_GOAL_ALIASES: Dict[str, str] = {
    "all": "all",
    "money": "wealth_and_money",
    "wealth_and_money": "wealth_and_money",
    "wealth_and_business": "wealth_and_money",
    "career": "career_and_business",
    "career_and_business": "career_and_business",
    "love": "love_and_marriage",
    "love_and_marriage": "love_and_marriage",
    "home": "relocation_and_home",
    "relocation": "relocation_and_home",
    "relocation_and_home": "relocation_and_home",
    "health": "health_and_vitality",
    "health_and_vitality": "health_and_vitality",
    "travel": "travel_and_adventure",
    "travel_and_adventure": "travel_and_adventure",
    "intellect": "education_and_spirituality",
    "education": "education_and_spirituality",
    "education_and_spirituality": "education_and_spirituality",
    "spirit": "spirituality",
    "spirituality": "spirituality",
    "hard": "transformation",
    "transformation": "transformation",
    "karma": "karma",
}

_CORE_SPHERE_KEYS: Tuple[str, ...] = (
    "wealth_and_money",
    "career_and_business",
    "love_and_marriage",
    "relocation_and_home",
    "health_and_vitality",
    "travel_and_adventure",
    "education_and_spirituality",
)

def normalize_atlas_goal(goal_key: Optional[str]) -> str:
    raw = str(goal_key or "all").strip().lower()
    return _ATLAS_GOAL_ALIASES.get(raw, "all")

def _get_atlas_goal_spec(goal_norm: str) -> Tuple[Set[str], Set[str]]:
    if goal_norm == "all":
        return set(_GENERAL_CORE_PLANETS), set()
    if goal_norm == "karma":
        return set(_KARMIC_EXTRA_PLANETS), set()
    if goal_norm == "spirituality":
        return {"Neptune", "Moon", "Venus", "Jupiter"} & _GENERAL_CORE_PLANETS, {"ASC", "IC", "MC"}
    if goal_norm == "transformation":
        return {"Saturn", "Pluto", "Mars"} & _GENERAL_CORE_PLANETS, {"MC", "ASC", "IC", "DSC"}
    prof = ASTRO_GOALS_MATRIX.get(goal_norm) or get_goal_profile(goal_norm)
    planets = set(prof.get("target_planets", [])) & _GENERAL_CORE_PLANETS
    angles = set(prof.get("target_angles", []))
    return planets, angles

_BENEFIC_PRIORITY_WEIGHT: Dict[str, float] = {
    "Jupiter": 1.45,
    "Venus": 1.40,
    "Sun": 1.30,
    "Moon": 1.22,
    "Mercury": 1.10,
    "Neptune": 0.85,
    "Uranus": 0.65,
    "Mars": 0.65,
    "Saturn": 0.58,
    "Pluto": 0.55,
}


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r_earth = 6371.0
    p1 = math.radians(float(lat1))
    p2 = math.radians(float(lat2))
    dp = math.radians(float(lat2) - float(lat1))
    dl = math.radians(float(lon2) - float(lon1))
    a = math.sin(dp * 0.5) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl * 0.5) ** 2
    return 2.0 * r_earth * math.asin(min(1.0, math.sqrt(max(0.0, a))))


def select_diversified_top_cities(
    cities_sorted: List[Dict[str, Any]],
    limit: int = 5,
    max_per_country: int = 1,
    min_distance_km: float = 800.0,
    max_per_aspect_pair: int = 2,
    primary_pop_threshold: int = 500_000,
    secondary_pop_threshold: int = 200_000,
    allow_small_fallback: bool = True,
) -> List[Dict[str, Any]]:
    """Greedy selection enforcing country diversity, 800km spacing, aspect-pair cap, and population tiers."""
    if not cities_sorted or limit <= 0:
        return []

    selected: List[Dict[str, Any]] = []
    selected_ids: Set[int] = set()
    country_counts: Dict[str, int] = {}
    pair_counts: Dict[Tuple[str, str], int] = {}

    def _main_pair(city: Dict[str, Any]) -> Optional[Tuple[str, str]]:
        aspects = city.get("aspects") or []
        if not aspects:
            return None
        first = aspects[0]
        if isinstance(first, dict):
            pl, ang = first.get("planet"), first.get("angle")
        elif isinstance(first, (list, tuple)) and len(first) >= 2:
            pl, ang = first[0], first[1]
        else:
            return None
        if pl and ang:
            return (str(pl), str(ang))
        return None

    def _can_pick(city: Dict[str, Any]) -> bool:
        cc = str(city.get("country") or "").strip().upper()
        if max_per_country > 0 and cc and country_counts.get(cc, 0) >= max_per_country:
            return False

        pair = _main_pair(city)
        if max_per_aspect_pair > 0 and pair and pair_counts.get(pair, 0) >= max_per_aspect_pair:
            return False

        if min_distance_km > 0.0 and selected:
            try:
                lat1 = float(city["lat"])
                lon1 = float(city["lon"])
            except (KeyError, TypeError, ValueError):
                return False
            for existing in selected:
                if _haversine_km(lat1, lon1, float(existing["lat"]), float(existing["lon"])) < min_distance_km:
                    return False
        return True

    def _run_pass(min_pop: int) -> None:
        for idx, city in enumerate(cities_sorted):
            if len(selected) >= limit:
                return
            if idx in selected_ids:
                continue
            pop = int(city.get("population") or 0)
            if pop < min_pop:
                continue
            if not _can_pick(city):
                continue
            selected.append(city)
            selected_ids.add(idx)
            cc = str(city.get("country") or "").strip().upper()
            if cc:
                country_counts[cc] = country_counts.get(cc, 0) + 1
            pair = _main_pair(city)
            if pair:
                pair_counts[pair] = pair_counts.get(pair, 0) + 1

    _run_pass(primary_pop_threshold)
    if len(selected) < limit:
        _run_pass(secondary_pop_threshold)
    if len(selected) < limit and allow_small_fallback:
        _run_pass(0)

    return selected

_SPHERE_SCORE_RULES: Dict[str, Dict[str, Any]] = {
    "career_money": {
        "planets": {"Sun", "Jupiter", "Pluto", "Saturn", "Venus"},
        "line_angles": {"MC", "ASC", "Zenith"},
        "good_houses": {10, 2, 1, 11},
        "warn_houses": {12},
    },
    "love_partners": {
        "planets": {"Venus", "Moon", "Jupiter", "Mars", "Juno"},
        "line_angles": {"DSC", "ASC"},
        "good_houses": {7, 5, 1, 11},
        "warn_houses": {12},
    },
    "home_comfort": {
        "planets": {"Moon", "Venus", "Jupiter", "Ceres"},
        "line_angles": {"IC", "ASC"},
        "good_houses": {4, 2, 1},
        "warn_houses": {6, 8, 12},
    },
    "energy_health": {
        "planets": {"Sun", "Mars", "Jupiter", "Selena"},
        "line_angles": {"ASC", "MC", "Zenith"},
        "good_houses": {1, 5, 9, 10},
        "warn_houses": {6, 8, 12},
    },
    "growth_travel": {
        "planets": {"Jupiter", "Mercury", "Uranus", "Sun", "Moon"},
        "line_angles": {"MC", "ASC", "DSC"},
        "good_houses": {9, 3, 11, 10},
        "warn_houses": set(),
    },
}


def _format_angle_payload(abs_deg: float) -> Dict[str, Any]:
    deg = float(abs_deg) % 360.0
    sign_idx = int(deg // 30.0) % 12
    pos_in_sign = round(deg % 30.0, 4)
    return {
        "abs_pos": round(deg, 4),
        "sign": SIGNS_SHORT[sign_idx],
        "pos": pos_in_sign,
        "pos_in_sign": pos_in_sign,
    }


def _resolve_house_num(lon_deg: float, cusps: List[float], asc_deg: float, hsys_code: str) -> int:
    lon = float(lon_deg) % 360.0
    if hsys_code == "W":
        return ((int(lon // 30.0) - int((float(asc_deg) % 360.0) // 30.0)) % 12) + 1
    for i in range(12):
        c_start = float(cusps[i]) % 360.0
        c_end = float(cusps[(i + 1) % 12]) % 360.0
        if c_start < c_end:
            if c_start <= lon < c_end:
                return i + 1
        else:
            if lon >= c_start or lon < c_end:
                return i + 1
    return 1


def _compute_city_sphere_scores(
    aspects: List[Dict[str, Any]],
    parans: List[Dict[str, Any]],
    planets_in_houses: Dict[str, Dict[str, Any]],
) -> Dict[str, int]:
    scores: Dict[str, int] = {}
    for sphere_key, rule in _SPHERE_SCORE_RULES.items():
        val = 38.0
        for asp in aspects or []:
            if asp.get("planet") in rule["planets"]:
                base_pts = float(asp.get("score") or 0.0)
                mult = 0.28 if asp.get("angle") in rule["line_angles"] else 0.16
                val += base_pts * mult
        for paran in parans or []:
            p1 = paran.get("planet_a") or paran.get("p1")
            p2 = paran.get("planet_b") or paran.get("p2")
            if p1 in rule["planets"] or p2 in rule["planets"]:
                tone = paran.get("nature") or paran.get("tone")
                strength = float(paran.get("strength") or 0.5)
                val += (10.0 * strength) if tone == "harmonious" else (-6.0 * strength if tone == "tense" else 4.0 * strength)
        for pname in rule["planets"]:
            pinfo = planets_in_houses.get(pname)
            if not isinstance(pinfo, dict):
                continue
            nh = pinfo.get("new_house")
            if nh in rule["good_houses"]:
                val += 10.0 if pinfo.get("shifted") else 5.0
            elif nh in rule["warn_houses"]:
                val -= 6.0
        scores[sphere_key] = int(max(12, min(98, round(val))))

    # Stability index for risks_parans (0..100: 100 = highest calm/stability, 0 = highest pressure)
    risk_val = 20.0
    hard_planets = {"Saturn", "Pluto", "Mars", "Uranus", "Mean_Lilith"}
    for asp in aspects or []:
        if asp.get("planet") in hard_planets and float(asp.get("distance_km") or 999) <= 500.0:
            risk_val += float(asp.get("score") or 0.0) * 0.24
    for paran in parans or []:
        tone_p = paran.get("nature") or paran.get("tone")
        strength_p = float(paran.get("strength") or 0.5)
        if tone_p == "tense":
            risk_val += 14.0 * strength_p
        elif tone_p == "transformative":
            risk_val += 6.0 * strength_p
        elif tone_p == "harmonious":
            risk_val -= 8.0 * strength_p
    for pname in ("Sun", "Moon", "Mars", "Saturn", "Pluto"):
        pinfo = planets_in_houses.get(pname)
        if isinstance(pinfo, dict) and pinfo.get("new_house") in {6, 8, 12}:
            risk_val += 8.0 if pinfo.get("shifted") else 4.0
    for pname in ("Jupiter", "Venus", "Selena"):
        pinfo = planets_in_houses.get(pname)
        if isinstance(pinfo, dict) and pinfo.get("new_house") in {1, 4, 9, 10, 11}:
            risk_val -= 4.0
    stability_val = 100.0 - max(4.0, min(92.0, risk_val))
    scores["risks_parans"] = int(max(8, min(96, round(stability_val))))
    return scores

PARAN_PLANETS = (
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
)
PARAN_LAT_LIMIT = 70.0
PARAN_ORB_DEG = 1.0
HARMONIOUS_PARAN_PLANETS = {"Venus", "Jupiter", "Sun", "Moon", "Mercury"}
CHALLENGING_PARAN_PLANETS = {"Saturn", "Pluto", "Mars"}
TRANSFORMATIVE_PARAN_PLANETS = {"Uranus", "Neptune", "Pluto"}


def classify_paran_nature(
    p1: str,
    p2: str,
    goal_key: Optional[str] = None,
    afflicted: Optional[Set[str]] = None,
    target_set: Optional[Set[str]] = None,
    avoid_set: Optional[Set[str]] = None,
) -> str:
    """Classify planetary paran tone into harmonious / tense / transformative / balanced."""
    aff = afflicted or set()
    t_set = target_set or set()
    av_set = avoid_set or set()
    if p1 in aff or p2 in aff:
        return "tense"
    if goal_key:
        if p1 in av_set or p2 in av_set:
            return "tense"
        if p1 in CHALLENGING_PARAN_PLANETS and p2 in TRANSFORMATIVE_PARAN_PLANETS:
            return "tense"
        if p1 in t_set and p2 in t_set:
            return "harmonious"
        if (p1 in TRANSFORMATIVE_PARAN_PLANETS or p2 in TRANSFORMATIVE_PARAN_PLANETS) and (
            p1 in {"Sun", "Moon", "Venus", "Mercury", "Jupiter"}
            or p2 in {"Sun", "Moon", "Venus", "Mercury", "Jupiter"}
        ):
            return "transformative"
        return "balanced"

    if p1 in CHALLENGING_PARAN_PLANETS and p2 in (CHALLENGING_PARAN_PLANETS | {"Uranus", "Neptune"}):
        return "tense"
    if p2 in CHALLENGING_PARAN_PLANETS and p1 in (CHALLENGING_PARAN_PLANETS | {"Uranus", "Neptune"}):
        return "tense"
    if (p1 in {"Saturn", "Mars"} and p2 in {"Sun", "Moon", "Venus"}) or (
        p2 in {"Saturn", "Mars"} and p1 in {"Sun", "Moon", "Venus"}
    ):
        return "tense"
    if (p1 in TRANSFORMATIVE_PARAN_PLANETS or p2 in TRANSFORMATIVE_PARAN_PLANETS) and (
        p1 in HARMONIOUS_PARAN_PLANETS or p2 in HARMONIOUS_PARAN_PLANETS
    ):
        return "transformative"
    if p1 in {"Venus", "Jupiter", "Sun", "Moon"} and p2 in HARMONIOUS_PARAN_PLANETS:
        return "harmonious"
    if p2 in {"Venus", "Jupiter", "Sun", "Moon"} and p1 in HARMONIOUS_PARAN_PLANETS:
        return "harmonious"
    return "balanced"


def _normalize_180(deg: float) -> float:
    """Normalize angle in degrees to (-180.0, 180.0]."""
    val = ((deg + 180.0) % 360.0) - 180.0
    if val <= -180.0:
        val += 360.0
    return val


class GeoAstroEngine:

    def _get_equatorial_snapshot(self, jd_ut: float, target_planets=None) -> tuple[float, Dict[str, Tuple[float, float]]]:
        """Compute Greenwich Mean Sidereal Time (deg) and equatorial (RA, Dec) in degrees."""
        gst_deg = swe.sidtime(jd_ut) * 15.0
        objects = target_planets if target_planets is not None else SWISSEPH_OBJECTS.keys()
        coords: Dict[str, Tuple[float, float]] = {}
        for p_name in objects:
            p_id = SWISSEPH_OBJECTS.get(p_name)
            if p_id is None:
                continue
            try:
                res, _ = swe.calc_ut(jd_ut, p_id, swe.FLG_SWIEPH | swe.FLG_EQUATORIAL)
                coords[p_name] = (float(res[0]), float(res[1]))
            except Exception:
                continue
        return gst_deg, coords

    @measure_time
    def calculate_parans(
        self,
        jd_ut: float,
        planet_coords: Optional[Dict[str, Tuple[float, float]]] = None,
        gst_deg: Optional[float] = None,
    ) -> List[Dict[str, Any]]:
        """
        Analytically compute Latitudinal Parans for the 10 classical/modern major planets (45 pairs).
        Uses the exact same equatorial (RA, Dec) and GMST as get_astrocartography_lines so
        (lat, crossing_lon) lands strictly on ACG line intersections.
        """
        if planet_coords is None or gst_deg is None:
            computed_gst, computed_coords = self._get_equatorial_snapshot(jd_ut, PARAN_PLANETS)
            if gst_deg is None:
                gst_deg = computed_gst
            if planet_coords is None:
                planet_coords = computed_coords

        active_planets = [p for p in PARAN_PLANETS if p in planet_coords]
        parans: List[Dict[str, Any]] = []

        unit_vecs: Dict[str, Tuple[float, float, float]] = {}
        for p in active_planets:
            ra_deg, dec_deg = planet_coords[p]
            ra_rad = math.radians(ra_deg)
            dec_rad = math.radians(dec_deg)
            cos_dec = math.cos(dec_rad)
            unit_vecs[p] = (
                cos_dec * math.cos(ra_rad),
                cos_dec * math.sin(ra_rad),
                math.sin(dec_rad),
            )

        def _append_meridian_horizon(
            mer_planet: str,
            mer_ra: float,
            hor_planet: str,
            hor_ra: float,
            hor_dec: float,
        ) -> None:
            tan_dec = math.tan(math.radians(hor_dec))
            if abs(tan_dec) <= 1e-6:
                return
            for angle1, lst in (("MC", mer_ra % 360.0), ("IC", (mer_ra + 180.0) % 360.0)):
                h2 = _normalize_180(lst - hor_ra)
                lat = math.degrees(math.atan(-math.cos(math.radians(h2)) / tan_dec))
                if abs(lat) > PARAN_LAT_LIMIT:
                    continue
                angle2 = "ASC" if h2 < 0 else "DSC"
                crossing_lon = _normalize_180(lst - gst_deg)
                lat_r = round(lat, 2)
                clon_r = round(crossing_lon, 2)
                tone0 = classify_paran_nature(mer_planet, hor_planet)
                parans.append(
                    {
                        "planet_a": mer_planet,
                        "angle_a": angle1,
                        "planet_b": hor_planet,
                        "angle_b": angle2,
                        "lat_deg": lat_r,
                        "p1": mer_planet,
                        "angle1": angle1,
                        "p2": hor_planet,
                        "angle2": angle2,
                        "lat": lat_r,
                        "crossing_lon": clon_r,
                        "nature": tone0,
                        "tone": tone0,
                        "type": "meridian_horizon",
                    }
                )

        n_planets = len(active_planets)
        for i in range(n_planets):
            p1 = active_planets[i]
            ra1, dec1 = planet_coords[p1]
            v1x, v1y, v1z = unit_vecs[p1]
            for j in range(i + 1, n_planets):
                p2 = active_planets[j]
                ra2, dec2 = planet_coords[p2]
                v2x, v2y, v2z = unit_vecs[p2]

                # 1. Meridian x Horizon in both directions (P1->P2 and P2->P1)
                _append_meridian_horizon(p1, ra1, p2, ra2, dec2)
                _append_meridian_horizon(p2, ra2, p1, ra1, dec1)

                # 2. Horizon x Horizon via scalar 3D cross-product
                cx = v1y * v2z - v1z * v2y
                cy = v1z * v2x - v1x * v2z
                cz = v1x * v2y - v1y * v2x
                norm_n = math.sqrt(cx * cx + cy * cy + cz * cz)
                if norm_n < 1e-6:
                    continue
                nx, ny, nz = cx / norm_n, cy / norm_n, cz / norm_n
                for sx, sy, sz in ((nx, ny, nz), (-nx, -ny, -nz)):
                    z_clamped = max(-1.0, min(1.0, sz))
                    lat = math.degrees(math.asin(z_clamped))
                    if abs(lat) > PARAN_LAT_LIMIT:
                        continue
                    lst = math.degrees(math.atan2(sy, sx)) % 360.0
                    crossing_lon = _normalize_180(lst - gst_deg)
                    h1 = _normalize_180(lst - ra1)
                    h2 = _normalize_180(lst - ra2)
                    angle1 = "ASC" if h1 < 0 else "DSC"
                    angle2 = "ASC" if h2 < 0 else "DSC"
                    lat_r = round(lat, 2)
                    clon_r = round(crossing_lon, 2)
                    tone0 = classify_paran_nature(p1, p2)
                    parans.append(
                        {
                            "planet_a": p1,
                            "angle_a": angle1,
                            "planet_b": p2,
                            "angle_b": angle2,
                            "lat_deg": lat_r,
                            "p1": p1,
                            "angle1": angle1,
                            "p2": p2,
                            "angle2": angle2,
                            "lat": lat_r,
                            "crossing_lon": clon_r,
                            "nature": tone0,
                            "tone": tone0,
                            "type": "horizon_horizon",
                        }
                    )

        return parans

    def match_parans_for_latitude(
        self,
        parans: List[Dict[str, Any]],
        target_lat: float,
        goal_key: Optional[str] = None,
        afflicted_planets: Optional[Set[str]] = None,
        limit: int = 5,
    ) -> Tuple[List[Dict[str, Any]], int]:
        """Match top latitudinal parans within +-1.0 deg of city_lat and classify tone."""
        if not parans or abs(target_lat) > PARAN_LAT_LIMIT + PARAN_ORB_DEG:
            return [], 0

        afflicted = afflicted_planets or set()
        target_set: Set[str] = set()
        avoid_set: Set[str] = set(afflicted)

        if goal_key:
            profile = get_goal_profile(goal_key)
            target_set = set(profile.get("target_planets", []))
            avoid_set |= set(profile.get("avoid_hard_aspects_from", []))

        matched: List[Dict[str, Any]] = []
        for paran in parans:
            delta_deg = abs(float(target_lat) - float(paran["lat"]))
            if delta_deg > PARAN_ORB_DEG:
                continue
            strength = round(1.0 - (delta_deg / PARAN_ORB_DEG), 2)
            delta_km = round(delta_deg * 111.32, 1)
            p1, p2 = paran["p1"], paran["p2"]

            tone = classify_paran_nature(
                p1, p2, goal_key=goal_key, afflicted=afflicted, target_set=target_set, avoid_set=avoid_set
            )

            orb_r = round(delta_deg, 2)
            matched.append(
                {
                    **paran,
                    "planet_a": paran.get("planet_a") or p1,
                    "angle_a": paran.get("angle_a") or paran["angle1"],
                    "planet_b": paran.get("planet_b") or p2,
                    "angle_b": paran.get("angle_b") or paran["angle2"],
                    "lat_deg": paran.get("lat_deg", paran["lat"]),
                    "orb_deg": orb_r,
                    "delta_deg": orb_r,
                    "delta_km": delta_km,
                    "strength": strength,
                    "nature": tone,
                    "tone": tone,
                }
            )

        matched.sort(key=lambda item: (-item["strength"], item["delta_km"]))
        total_count = len(matched)
        return (matched[:limit] if limit > 0 else matched), total_count

    # ==========================================
    # 1. АСТРОКАРТОГРАФИЯ (ACG)
    # ==========================================
    @measure_time
    def get_astrocartography_lines(self, inp: BirthInput, planet_names: Optional[Set[str]] = None) -> Dict[str, Any]:
        result = {}
        jd = get_utc_jd_from_input(inp)
        subset = tuple(p for p in PARAN_PLANETS if p in planet_names) if planet_names else None
        gst_deg, eq_coords = self._get_equatorial_snapshot(jd, subset)
        MAX_MERCATOR_LAT = 85.0
        base_lats = np.arange(-MAX_MERCATOR_LAT, MAX_MERCATOR_LAT + 1, 1.0).tolist()
        
        for p_name, (ra, decl) in eq_coords.items():
            lines = {"MC": [], "IC": [], "ASC": [], "DSC": [], "Zenith": []}
            
            lon_mc = normalize_lon(ra - gst_deg)
            lon_ic = normalize_lon(ra - gst_deg + 180.0)
            mc_pts, ic_pts = [], []
            for lat in range(int(-MAX_MERCATOR_LAT), int(MAX_MERCATOR_LAT) + 1, 5): 
                mc_pts.append([float(lat), round(lon_mc, 3)])
                ic_pts.append([float(lat), round(lon_ic, 3)])
            
            lines["MC"] = [mc_pts]; lines["IC"] = [ic_pts]; lines["Zenith"] = [round(decl, 3), round(lon_mc, 3)]
            
            asc_segments, dsc_segments = [], []
            curr_asc, curr_dsc = [], []
            prev_asc, prev_dsc = None, None
            
            limit_real = 90.0 - abs(decl)
            limit_map = min(limit_real, MAX_MERCATOR_LAT)
            lats = [lat for lat in base_lats if abs(lat) < (limit_map - 2.0)]
            
            if limit_real < MAX_MERCATOR_LAT:
                steps = [2.0, 1.0, 0.5, 0.2, 0.1, 0.05, 0.01]
                for s in steps:
                    if (limit_map - s) > lats[-1]: lats.extend([limit_map - s, -limit_map + s])
                lats.extend([limit_map, -limit_map])
            else: 
                lats.extend([MAX_MERCATOR_LAT, -MAX_MERCATOR_LAT])
                
            lats = sorted(list(set(lats)))
            decl_rad = math.radians(decl)
            tan_decl = math.tan(decl_rad)
            
            for lat in lats:
                try: 
                    tan_lat = math.tan(math.radians(lat))
                    cos_h = -tan_lat * tan_decl
                except: continue
                
                if cos_h > 1.0: cos_h = 1.0
                elif cos_h < -1.0: cos_h = -1.0
                
                h_deg = math.degrees(math.acos(cos_h))
                
                # Линия ASC
                lon_asc = normalize_lon((ra - h_deg) - gst_deg)
                if prev_asc is not None:
                    p_lat, p_lon = prev_asc; diff = lon_asc - p_lon
                    if abs(diff) > 180:
                        pt_end, pt_start = interpolate_dateline(p_lat, p_lon, lat, lon_asc)
                        if pt_end: curr_asc.append(pt_end); asc_segments.append(curr_asc); curr_asc = [pt_start]
                    elif abs(lat) >= (MAX_MERCATOR_LAT - 0.1) and abs(diff) > 20: 
                        asc_segments.append(curr_asc); curr_asc = []
                curr_asc.append([lat, round(lon_asc, 3)]); prev_asc = (lat, lon_asc)
                
                # Линия DSC
                lon_dsc = normalize_lon((ra + h_deg) - gst_deg)
                if prev_dsc is not None:
                    p_lat, p_lon = prev_dsc; diff = lon_dsc - p_lon
                    if abs(diff) > 180:
                        pt_end, pt_start = interpolate_dateline(p_lat, p_lon, lat, lon_dsc)
                        if pt_end: curr_dsc.append(pt_end); dsc_segments.append(curr_dsc); curr_dsc = [pt_start]
                    elif abs(lat) >= (MAX_MERCATOR_LAT - 0.1) and abs(diff) > 20: 
                        dsc_segments.append(curr_dsc); curr_dsc = []
                curr_dsc.append([lat, round(lon_dsc, 3)]); prev_dsc = (lat, lon_dsc)
                
            if curr_asc: asc_segments.append(curr_asc)
            if curr_dsc: dsc_segments.append(curr_dsc)
            lines["ASC"] = asc_segments; lines["DSC"] = dsc_segments
            result[p_name] = lines
        return result

    # ==========================================
    # 2. LOCAL SPACE
    # ==========================================
    _COMPASS_DIRS_8: Tuple[str, ...] = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
    _COMPASS_PLANETS_ORDER: Tuple[str, ...] = (
        "Sun", "Moon", "Mercury", "Venus", "Mars",
        "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto",
    )
    _COMPASS_META: Dict[str, Tuple[str, str, str]] = {
        "Sun": ("career_office", "benefic", "living_study_focal"),
        "Moon": ("rest_home", "benefic", "bedroom_kitchen_cozy"),
        "Mercury": ("career_office", "neutral", "desk_comms_books"),
        "Venus": ("love_bedroom", "benefic", "bedroom_art_beauty"),
        "Mars": ("caution", "tense", "gym_action_sharp"),
        "Jupiter": ("money_wealth", "benefic", "wealth_travel_expansion"),
        "Saturn": ("caution", "tense", "storage_structure_discipline"),
        "Uranus": ("creativity", "neutral", "tech_innovation_change"),
        "Neptune": ("rest_home", "neutral", "meditation_sleep_water"),
        "Pluto": ("caution", "tense", "deep_declutter_power"),
    }

    @classmethod
    def _classify_ls_group(cls, name: str) -> str:
        if name in _GENERAL_CORE_PLANETS:
            return "core"
        if name in ("Ascendant", "Medium_Coeli"):
            return "angles"
        return "asteroids_nodes"

    def build_compass_sectors(self, ls_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Формирует 10-планетный список секторов Астро-Фэншуй (0°–360°) для квартиры и района."""
        sectors: List[Dict[str, Any]] = []
        for p_name in self._COMPASS_PLANETS_ORDER:
            p_entry = ls_data.get(p_name)
            if not isinstance(p_entry, dict) or "azimuth" not in p_entry:
                continue
            az = float(p_entry["azimuth"]) % 360.0
            opp = (az + 180.0) % 360.0
            dir_idx = int(((az + 22.5) % 360.0) // 45.0) % 8
            sphere_tag, nature, room_zone_key = self._COMPASS_META[p_name]
            sectors.append({
                "planet": p_name,
                "azimuth_deg": round(az, 2),
                "opposite_deg": round(opp, 2),
                "compass_dir": self._COMPASS_DIRS_8[dir_idx],
                "sphere_tag": sphere_tag,
                "nature": nature,
                "room_zone_key": room_zone_key,
            })
        return sectors

    @measure_time
    def get_local_space_lines(self, inp: BirthInput, include_paths: bool = True) -> Dict[str, Any]:
        jd = get_utc_jd_from_input(inp)
        swe.set_topo(float(inp.lon), float(inp.lat), 0.0)
        observer_coords = (float(inp.lon), float(inp.lat), 0.0)
        
        lines = {}

        # Углы (Whole Sign автоматически при |birth_lat| >= 60°) — считаем ВСЕГДА, даже при include_paths=False
        # (иначе check_local_space_point пропускал MC/IC и ASC/DSC при клике по карте!)
        try:
            hs_cfg = determine_house_system(
                latitude=float(inp.lat),
                preferred_system=getattr(inp, "house_system", "P") or "P",
            )
            h_byte = hs_cfg.house_system_code.encode("ascii")
            try:
                cusps, ascmc = swe.houses(jd, float(inp.lat), float(inp.lon), h_byte)
            except Exception:
                cusps, ascmc = swe.houses(jd, float(inp.lat), float(inp.lon), b'W')
            asc_deg, mc_deg = ascmc[0], ascmc[1]
            ecl_res = swe.calc_ut(jd, swe.ECL_NUT, 0)
            true_obliquity = ecl_res[0][1]

            angles_map = {'Ascendant': asc_deg, 'Medium_Coeli': mc_deg}
            for name, lon_deg in angles_map.items():
                t_res = swe.cotrans((lon_deg, 0.0, 1.0), -true_obliquity)
                ra, dec = t_res[0], t_res[1]

                res_az = swe.azalt(jd, swe.EQU2HOR, observer_coords, 0.0, 0.0, (ra, dec, 1.0))
                az_north = (res_az[0] + 180.0) % 360.0

                angle_entry: Dict[str, Any] = {
                    "azimuth": round(az_north, 4) % 360.0,
                    "group": self._classify_ls_group(name),
                }
                if include_paths:
                    angle_entry["forward_paths"] = generate_geodesic_path(inp.lat, inp.lon, az_north, 20000)
                    angle_entry["reverse_paths"] = generate_geodesic_path(inp.lat, inp.lon, (az_north + 180.0) % 360.0, 20000)
                lines[name] = angle_entry
        except Exception as e:
            print(f"❌ Error Angles: {e}")

        # Планеты
        for p_name, p_id in SWISSEPH_OBJECTS.items():
            try:
                flags = swe.FLG_SWIEPH | swe.FLG_TOPOCTR | swe.FLG_EQUATORIAL
                res_pos = swe.calc_ut(jd, p_id, flags)
                planet_coords = tuple(res_pos[0])[:3]
                
                res_az = swe.azalt(jd, swe.EQU2HOR, observer_coords, 0.0, 0.0, planet_coords)
                az_north = (res_az[0] + 180.0) % 360.0

            except Exception:
                continue

            entry = {
                "azimuth": round(az_north, 4),
                "group": self._classify_ls_group(p_name),
            }
            if include_paths:
                entry["forward_paths"] = generate_geodesic_path(inp.lat, inp.lon, az_north, 20000)
                entry["reverse_paths"] = generate_geodesic_path(inp.lat, inp.lon, (az_north + 180) % 360, 20000)
            lines[p_name] = entry

        return lines

    _CITY_MATRIX_CACHE: Dict[Tuple[int, int], Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = {}

    @classmethod
    def _get_city_matrices(cls, cities: List[Dict[str, Any]]):
        key = (id(cities), len(cities))
        cached = cls._CITY_MATRIX_CACHE.get(key)
        if cached is not None:
            return cached
        city_coords = np.array([[float(c["lat"]), float(c["lon"])] for c in cities], dtype=np.float64)
        city_lat_deg = city_coords[:, 0]
        city_lon_deg = city_coords[:, 1]
        city_rads = np.radians(city_coords)
        city_lat_r = city_rads[:, 0]
        city_lon_r = city_rads[:, 1]
        cos_clat = np.cos(city_lat_r)
        city_xyz_f32 = np.column_stack(
            (cos_clat * np.cos(city_lon_r), cos_clat * np.sin(city_lon_r), np.sin(city_lat_r))
        ).astype(np.float32)
        bundle = (city_lat_deg, city_lon_deg, city_lat_r, city_lon_r, cos_clat, city_xyz_f32)
        if len(cities) >= 100:
            cls._CITY_MATRIX_CACHE[key] = bundle
        return bundle

    # ==========================================
    # 3. COMBINED SCORING 
    # ==========================================
    @measure_time
    def calculate_city_scores_combined(
        self,
        acg_data,
        ls_data,
        cities,
        birth_lat,
        birth_lon,
        goal_key: str = None,
        parans: Optional[List[Dict[str, Any]]] = None,
        afflicted_planets: Optional[Set[str]] = None,
        include_neutral: bool = False,
        planet_filter: Optional[Set[str]] = None,
        compact: bool = False,
    ):
        MAX_ORB_KM = 700.0
        R_EARTH = 6371.0
        LS_ORB_DEGREES = 3.0

        if not cities:
            return []

        target_planets = set(planet_filter) if planet_filter else None
        target_angles = None
        if goal_key:
            profile = get_goal_profile(goal_key)
            g_planets = set(profile.get("target_planets", []))
            target_planets = (target_planets & g_planets) if target_planets else g_planets
            target_angles = set(profile.get("target_angles", []))

        n_cities = len(cities)
        city_lat_deg, city_lon_deg, city_lat_r, city_lon_r, cos_clat, city_xyz_f32 = self._get_city_matrices(cities)

        # Precompute min chord cos threshold for MAX_ORB_KM (slightly relaxed in f32 before exact filter)
        cos_orb_limit = math.cos(MAX_ORB_KM / R_EARTH)

        # Vectorized ACG proximity per (planet, angle)
        acg_results: List[List[Any]] = [[] for _ in range(n_cities)]
        for planet, data in (acg_data or {}).items():
            if target_planets and planet not in target_planets:
                continue

            for angle in ("MC", "IC", "ASC", "DSC", "Zenith"):
                if angle in ("MC", "IC"):
                    segs = data.get(angle) or []
                    if not segs or not segs[0]:
                        continue
                    line_lon_deg = float(segs[0][0][1])
                    dlon_rad = np.radians(np.abs(((city_lon_deg - line_lon_deg + 180.0) % 360.0) - 180.0))
                    # Exact angular distance to meridian great circle: sin(theta) = |sin(dlon)| * cos(lat)
                    sin_theta = np.sin(np.minimum(dlon_rad, math.pi * 0.5)) * cos_clat
                    # Closest meridian point has dlon <= 90 deg; if dlon > 90 deg, distance > pi/2 * R (> 700km)
                    dists_km = np.where(
                        dlon_rad <= (math.pi * 0.5),
                        R_EARTH * np.arcsin(np.clip(sin_theta, 0.0, 1.0)),
                        10000.0,
                    )
                    asp_type = "line"
                    base_max = 100.0
                else:
                    if angle == "Zenith":
                        zen = data.get("Zenith")
                        if not zen:
                            continue
                        pts = [zen]
                        asp_type = "zenith"
                        base_max = 95.0
                    else:
                        pts = []
                        for seg in data.get(angle, []):
                            pts.extend(seg)
                        if not pts:
                            continue
                        asp_type = "line"
                        base_max = 100.0

                    pts_arr = np.radians(np.asarray(pts[::2] if (compact and angle != "Zenith" and len(pts) > 20) else pts, dtype=np.float64))
                    p_lat = pts_arr[:, 0]
                    p_lon = pts_arr[:, 1]
                    cos_plat = np.cos(p_lat)
                    pts_xyz_f32 = np.column_stack(
                        (cos_plat * np.cos(p_lon), cos_plat * np.sin(p_lon), np.sin(p_lat))
                    ).astype(np.float32)

                    max_dot = (city_xyz_f32 @ pts_xyz_f32.T).max(axis=1)
                    # Only compute exact arcsin on candidates within relaxed f32 dot threshold
                    cand_mask = max_dot >= (cos_orb_limit - 1e-4)
                    if not np.any(cand_mask):
                        continue
                    cand_dots = np.clip(max_dot[cand_mask].astype(np.float64), -1.0, 1.0)
                    cand_dists = 2.0 * R_EARTH * np.arcsin(np.sqrt(np.clip((1.0 - cand_dots) * 0.5, 0.0, 1.0)))
                    hit_local = np.where(cand_dists <= MAX_ORB_KM)[0]
                    if len(hit_local) == 0:
                        continue
                    hit_indices = np.where(cand_mask)[0][hit_local]
                    if target_angles and angle in target_angles:
                        base_max *= 1.5
                    planet_mult = _BENEFIC_PRIORITY_WEIGHT.get(planet, 1.0) if not goal_key else 1.0
                    layer_tag = "core" if planet in _GENERAL_CORE_PLANETS else "karma_extra"
                    if compact:
                        d_ints = cand_dists[hit_local].astype(np.int32).tolist()
                        s_vals = np.rint(base_max * planet_mult * (1.0 - (cand_dists[hit_local] / MAX_ORB_KM))).astype(np.int32).tolist()
                        for c_idx, d_i, s_i in zip(hit_indices.tolist(), d_ints, s_vals):
                            acg_results[c_idx].append((planet, angle, d_i, s_i, asp_type))
                    else:
                        for pos_i, c_idx in enumerate(hit_indices.tolist()):
                            dist = float(cand_dists[hit_local[pos_i]])
                            score_val = int(round(base_max * planet_mult * (1.0 - (dist / MAX_ORB_KM))))
                            acg_results[c_idx].append(
                                {
                                    "planet": planet,
                                    "angle": angle,
                                    "distance_km": int(dist),
                                    "score": score_val,
                                    "type": asp_type,
                                    "layer": layer_tag,
                                }
                            )
                    continue

                if target_angles and angle in target_angles:
                    base_max *= 1.5
                planet_mult = _BENEFIC_PRIORITY_WEIGHT.get(planet, 1.0) if not goal_key else 1.0
                layer_tag = "core" if planet in _GENERAL_CORE_PLANETS else "karma_extra"

                hit_indices = np.where(dists_km <= MAX_ORB_KM)[0]
                if compact:
                    hit_d = dists_km[hit_indices]
                    d_ints = hit_d.astype(np.int32).tolist()
                    s_vals = np.rint(base_max * planet_mult * (1.0 - (hit_d / MAX_ORB_KM))).astype(np.int32).tolist()
                    for c_idx, d_i, s_i in zip(hit_indices.tolist(), d_ints, s_vals):
                        acg_results[c_idx].append((planet, angle, d_i, s_i, asp_type))
                else:
                    for c_idx in hit_indices.tolist():
                        dist = float(dists_km[c_idx])
                        score_val = int(round(base_max * planet_mult * (1.0 - (dist / MAX_ORB_KM))))
                        acg_results[c_idx].append(
                            {
                                "planet": planet,
                                "angle": angle,
                                "distance_km": int(dist),
                                "score": score_val,
                                "type": asp_type,
                                "layer": layer_tag,
                            }
                        )

        # Vectorized Local Space bearings from (birth_lat, birth_lon) to all N cities
        ls_results: List[List[Any]] = [[] for _ in range(n_cities)]
        if ls_data:
            blat_r = math.radians(float(birth_lat))
            blon_r = math.radians(float(birth_lon))
            dlon_r = city_lon_r - blon_r
            y_b = np.sin(dlon_r) * cos_clat
            x_b = math.cos(blat_r) * np.sin(city_lat_r) - math.sin(blat_r) * cos_clat * np.cos(dlon_r)
            bearings_deg = (np.degrees(np.arctan2(y_b, x_b)) + 360.0) % 360.0

            for planet, p_data in ls_data.items():
                if target_planets and planet not in target_planets:
                    continue
                layer_tag = "core" if planet in _GENERAL_CORE_PLANETS else "karma_extra"
                ls_mult = _BENEFIC_PRIORITY_WEIGHT.get(planet, 1.0) if not goal_key else 1.0
                planet_az = float(p_data["azimuth"])
                diff_fwd = np.abs(((bearings_deg - planet_az + 180.0) % 360.0) - 180.0)
                diff_rev = np.abs(((bearings_deg - ((planet_az + 180.0) % 360.0) + 180.0) % 360.0) - 180.0)

                fwd_hits = np.where(diff_fwd <= LS_ORB_DEGREES)[0]
                if compact:
                    s_fwd = (50.0 * ls_mult * (1.0 - diff_fwd[fwd_hits] / LS_ORB_DEGREES)).astype(np.int32).tolist()
                    for c_idx, s_i in zip(fwd_hits.tolist(), s_fwd):
                        ls_results[c_idx].append((planet, "Local Space", 0, s_i, "ls"))
                else:
                    for c_idx in fwd_hits.tolist():
                        d = float(diff_fwd[c_idx])
                        ls_results[c_idx].append(
                            {
                                "planet": planet,
                                "angle": "Local Space",
                                "distance_km": 0,
                                "score": int(round(50.0 * ls_mult * (1.0 - d / LS_ORB_DEGREES))),
                                "type": "ls",
                                "layer": layer_tag,
                            }
                        )

                rev_hits = np.where((diff_fwd > LS_ORB_DEGREES) & (diff_rev <= LS_ORB_DEGREES))[0]
                if compact:
                    s_rev = (50.0 * ls_mult * (1.0 - diff_rev[rev_hits] / LS_ORB_DEGREES)).astype(np.int32).tolist()
                    for c_idx, s_i in zip(rev_hits.tolist(), s_rev):
                        ls_results[c_idx].append((planet, "Local Space (Оппозиция)", 0, s_i, "ls"))
                else:
                    for c_idx in rev_hits.tolist():
                        d = float(diff_rev[c_idx])
                        ls_results[c_idx].append(
                            {
                                "planet": planet,
                                "angle": "Local Space (Оппозиция)",
                                "distance_km": 0,
                                "score": int(round(50.0 * ls_mult * (1.0 - d / LS_ORB_DEGREES))),
                                "type": "ls",
                                "layer": layer_tag,
                            }
                        )

        # Vectorized latitudinal paran pre-classification and top-5 index selection
        enriched_parans: List[Dict[str, Any]] = []
        delta_mat = None
        match_mask = None
        if parans:
            afflicted = afflicted_planets or set()
            t_set: Set[str] = set()
            av_set: Set[str] = set(afflicted)
            if goal_key:
                prof = get_goal_profile(goal_key)
                t_set = set(prof.get("target_planets", []))
                av_set |= set(prof.get("avoid_hard_aspects_from", []))

            paran_lats_list: List[float] = []
            for p_raw in parans:
                p1, p2 = p_raw["p1"], p_raw["p2"]
                tone = classify_paran_nature(
                    p1, p2, goal_key=goal_key, afflicted=afflicted, target_set=t_set, avoid_set=av_set
                )
                enriched_parans.append(
                    {
                        **p_raw,
                        "planet_a": p_raw.get("planet_a") or p1,
                        "angle_a": p_raw.get("angle_a") or p_raw["angle1"],
                        "planet_b": p_raw.get("planet_b") or p2,
                        "angle_b": p_raw.get("angle_b") or p_raw["angle2"],
                        "lat_deg": p_raw.get("lat_deg", p_raw["lat"]),
                        "nature": tone,
                        "tone": tone,
                    }
                )
                paran_lats_list.append(float(p_raw["lat"]))

            paran_lats_arr = np.asarray(paran_lats_list, dtype=np.float32)
            city_lat_f32 = city_lat_deg.astype(np.float32)
            delta_mat = np.abs(city_lat_f32[:, None] - paran_lats_arr[None, :])
            match_mask = (np.abs(city_lat_f32) <= np.float32(PARAN_LAT_LIMIT + PARAN_ORB_DEG))[:, None] & (delta_mat <= np.float32(PARAN_ORB_DEG))
            parans_counts_arr = np.sum(match_mask, axis=1).astype(np.int32)
            masked_deltas = np.where(match_mask, delta_mat, np.float32(999.0))
            n_par = len(enriched_parans)
            k_top = min(5, n_par)
            if n_par > k_top:
                top_p_idx = np.argpartition(masked_deltas, kth=k_top - 1, axis=1)[:, :k_top]
                top_p_deltas = np.take_along_axis(masked_deltas, top_p_idx, axis=1)
                order_5 = np.argsort(top_p_deltas, axis=1)
                top_p_idx = np.take_along_axis(top_p_idx, order_5, axis=1)
                top_p_deltas = np.take_along_axis(top_p_deltas, order_5, axis=1)
            else:
                top_p_idx = np.argsort(masked_deltas, axis=1)
                top_p_deltas = np.take_along_axis(masked_deltas, top_p_idx, axis=1)
        else:
            parans_counts_arr = None
            top_p_idx = None
            top_p_deltas = None

        if compact:
            compact_rows: List[Tuple[int, List[Any], bool, int, List[Tuple[int, float]]]] = []
            for i in range(n_cities):
                current_aspects = acg_results[i]
                ls_aspects = ls_results[i]
                if not current_aspects and not ls_aspects and not include_neutral:
                    continue
                all_aspects = current_aspects + ls_aspects if (current_aspects or ls_aspects) else []
                acg_ls_crossing = bool(current_aspects and ls_aspects)
                parans_count = int(parans_counts_arr[i]) if parans_counts_arr is not None else 0
                p_pairs: List[Tuple[int, float]] = []
                if parans_count > 0 and top_p_idx is not None and top_p_deltas is not None:
                    row_idx = top_p_idx[i]
                    row_del = top_p_deltas[i]
                    for pos in range(len(row_idx)):
                        d_deg = float(row_del[pos])
                        if d_deg >= 900.0:
                            break
                        p_pairs.append((int(row_idx[pos]), d_deg))
                compact_rows.append((i, all_aspects, acg_ls_crossing, parans_count, p_pairs))
            return compact_rows, enriched_parans

        final_cities = []
        for i, city in enumerate(cities):
            current_aspects = acg_results[i]
            ls_aspects = ls_results[i]
            if not current_aspects and not ls_aspects and not include_neutral:
                continue

            all_aspects = current_aspects + ls_aspects
            if goal_key:
                all_aspects.sort(key=lambda x: x["score"], reverse=True)
            else:
                # General mode: surface core 10 planets ahead of asteroids/fictional points
                all_aspects.sort(key=lambda x: (1 if x.get("planet") in _GENERAL_CORE_PLANETS else 0, x["score"]), reverse=True)
            acg_ls_crossing = bool(current_aspects and ls_aspects)

            matched_parans: List[Dict[str, Any]] = []
            parans_count = int(parans_counts_arr[i]) if parans_counts_arr is not None else 0
            if parans_count > 0 and top_p_idx is not None and top_p_deltas is not None:
                row_idx = top_p_idx[i]
                row_del = top_p_deltas[i]
                for pos in range(len(row_idx)):
                    d_deg = float(row_del[pos])
                    if d_deg >= 900.0:
                        break
                    pi = int(row_idx[pos])
                    orb_r = round(d_deg, 2)
                    matched_parans.append(
                        {
                            **enriched_parans[pi],
                            "orb_deg": orb_r,
                            "delta_deg": orb_r,
                            "delta_km": round(d_deg * 111.32, 1),
                            "strength": round(1.0 - (d_deg / PARAN_ORB_DEG), 2),
                        }
                    )

            scoring_aspects = all_aspects if goal_key else [a for a in all_aspects if a.get("planet") in _GENERAL_CORE_PLANETS]
            total_city_score = float(sum(asp["score"] for asp in scoring_aspects))
            if acg_ls_crossing and scoring_aspects:
                total_city_score *= 1.15
            if matched_parans and scoring_aspects:
                best_harmonious_strength = max(
                    (p["strength"] for p in matched_parans if p.get("tone") == "harmonious"),
                    default=0.0,
                )
                if best_harmonious_strength > 0:
                    total_city_score *= (1.0 + 0.15 * best_harmonious_strength)

            # Prioritize major metropolitan centers (>= 300k population) over small towns
            pop = int(city.get("population") or 0)
            if pop >= 1_000_000:
                total_city_score *= 1.25
            elif pop >= 300_000:
                total_city_score *= 1.15
            elif pop >= 100_000:
                total_city_score *= 0.92
            else:
                total_city_score *= 0.65

            c_copy = city.copy()
            c_copy["aspects"] = all_aspects
            c_copy["is_crossing"] = acg_ls_crossing
            c_copy["acg_ls_crossing"] = acg_ls_crossing
            c_copy["parans"] = matched_parans
            c_copy["parans_count"] = parans_count
            c_copy["total_score"] = int(round(total_city_score))
            final_cities.append(c_copy)

        final_cities.sort(key=lambda x: x.get("total_score", 0), reverse=True)
        return final_cities

    def _compute_natal_baseline(self, inp: BirthInput, jd: float) -> Tuple[Dict[str, float], Dict[str, int]]:
        pref_hs = getattr(inp, "house_system", "P") or "P"
        natal_hs_cfg = determine_house_system(latitude=float(inp.lat), preferred_system=pref_hs)
        natal_byte = natal_hs_cfg.house_system_code.encode("ascii")
        try:
            n_cusps, n_ascmc = swe.houses_ex(jd, float(inp.lat), float(inp.lon), natal_byte)
        except Exception:
            n_cusps, n_ascmc = swe.houses_ex(jd, float(inp.lat), float(inp.lon), b"W")
        n_houses = list(n_cusps[1:13]) if len(n_cusps) >= 13 else list(n_cusps[:12])
        n_asc = float(n_ascmc[0]) % 360.0

        planet_lons: Dict[str, float] = {}
        natal_houses: Dict[str, int] = {}
        for p_name, p_id in SWISSEPH_OBJECTS.items():
            try:
                res, _ = swe.calc_ut(jd, p_id, swe.FLG_SWIEPH)
                pl_lon = float(res[0]) % 360.0
                planet_lons[p_name] = pl_lon
                natal_houses[p_name] = _resolve_house_num(pl_lon, n_houses, n_asc, natal_hs_cfg.house_system_code)
            except Exception:
                continue
        return planet_lons, natal_houses

    def _build_relocation_city_payload(
        self,
        inp: BirthInput,
        jd: float,
        planet_lons: Dict[str, float],
        natal_houses: Dict[str, int],
        target_lat: float,
        target_lon: float,
        city_name: str,
        acg_data: Dict[str, Any],
        ls_data: Dict[str, Any],
        parans: List[Dict[str, Any]],
        goal_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        pref_hs = getattr(inp, "house_system", "P") or "P"
        reloc_hs_cfg = determine_house_system(latitude=float(target_lat), preferred_system=pref_hs)
        reloc_byte = reloc_hs_cfg.house_system_code.encode("ascii")
        try:
            cusps, ascmc = swe.houses_ex(jd, float(target_lat), float(target_lon), reloc_byte)
        except Exception:
            reloc_hs_cfg = determine_house_system(latitude=90.0, preferred_system="W")
            cusps, ascmc = swe.houses_ex(jd, float(target_lat), float(target_lon), b"W")

        houses = [float(h) for h in (cusps[1:13] if len(cusps) >= 13 else cusps[:12])]
        asc_deg = float(ascmc[0]) % 360.0
        mc_deg = float(ascmc[1]) % 360.0
        dsc_deg = (asc_deg + 180.0) % 360.0
        ic_deg = (mc_deg + 180.0) % 360.0

        planets_data: Dict[str, Dict[str, Any]] = {}
        for p_name, pl_lon in planet_lons.items():
            sign_idx = int(pl_lon // 30.0) % 12
            new_house = _resolve_house_num(pl_lon, houses, asc_deg, reloc_hs_cfg.house_system_code)
            nat_house = natal_houses.get(p_name)
            planets_data[p_name] = {
                "absolute_degree": round(pl_lon, 4),
                "sign": SIGNS_SHORT[sign_idx],
                "pos_in_sign": round(pl_lon % 30.0, 4),
                "natal_house": nat_house,
                "new_house": new_house,
                "shifted": bool(nat_house is not None and nat_house != new_house),
            }

        city_score_res = self.calculate_city_scores_combined(
            acg_data,
            ls_data,
            [{"name": city_name, "lat": float(target_lat), "lon": float(target_lon), "country": ""}],
            float(inp.lat),
            float(inp.lon),
            goal_key=goal_key,
            parans=parans,
        )
        city_aspects = city_score_res[0]["aspects"] if city_score_res else []
        is_crossing = bool(city_score_res[0]["acg_ls_crossing"]) if city_score_res else False
        matched_parans, parans_count = self.match_parans_for_latitude(
            parans, float(target_lat), goal_key=goal_key, limit=5
        )
        sphere_scores = _compute_city_sphere_scores(city_aspects, matched_parans, planets_data)

        mc_obj = _format_angle_payload(mc_deg)
        ic_obj = _format_angle_payload(ic_deg)
        return {
            "city": city_name,
            "coordinates": {"lat": round(float(target_lat), 4), "lon": round(float(target_lon), 4)},
            "effective_house_system": reloc_hs_cfg.house_system_code,
            "house_system_used": reloc_hs_cfg.system_name,
            "house_system_auto_switched": reloc_hs_cfg.is_auto_switched,
            "algo_version": RELOCATION_ALGO_VERSION,
            "angles": {
                "Ascendant": _format_angle_payload(asc_deg),
                "Medium_Coeli": mc_obj,
                "MC": mc_obj,
                "Descendant": _format_angle_payload(dsc_deg),
                "Imum_Coeli": ic_obj,
                "IC": ic_obj,
            },
            "cusps": [round(h, 4) for h in houses],
            "planets_in_houses": planets_data,
            "aspects": city_aspects,
            "is_crossing": is_crossing,
            "acg_ls_crossing": is_crossing,
            "parans": matched_parans,
            "parans_count": parans_count,
            "sphere_scores": sphere_scores,
        }

    def get_relocation_raw_data(
        self,
        inp: BirthInput,
        target_lat: float,
        target_lon: float,
        city_name: str,
        goal_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        jd = get_utc_jd_from_input(inp)
        planet_lons, natal_houses = self._compute_natal_baseline(inp, jd)
        acg_data = self.get_astrocartography_lines(inp)
        ls_data = self.get_local_space_lines(inp)
        parans = self.calculate_parans(jd)
        return self._build_relocation_city_payload(
            inp=inp,
            jd=jd,
            planet_lons=planet_lons,
            natal_houses=natal_houses,
            target_lat=target_lat,
            target_lon=target_lon,
            city_name=city_name,
            acg_data=acg_data,
            ls_data=ls_data,
            parans=parans,
            goal_key=goal_key,
        )

    @measure_time
    def get_bulk_relocation_raw(
        self,
        inp: BirthInput,
        coordinates: List[Dict[str, Any]],
        goal_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        jd = get_utc_jd_from_input(inp)
        planet_lons, natal_houses = self._compute_natal_baseline(inp, jd)
        acg_data = self.get_astrocartography_lines(inp)
        ls_data = self.get_local_space_lines(inp)
        parans = self.calculate_parans(jd)

        cities_out: List[Dict[str, Any]] = []
        for idx, item in enumerate((coordinates or [])[:5]):
            if not isinstance(item, dict):
                continue
            try:
                t_lat = float(item["lat"])
                t_lon = float(item["lon"])
            except (KeyError, TypeError, ValueError):
                continue
            c_name = str(item.get("name") or item.get("city") or f"City {idx + 1}").strip()
            cities_out.append(
                self._build_relocation_city_payload(
                    inp=inp,
                    jd=jd,
                    planet_lons=planet_lons,
                    natal_houses=natal_houses,
                    target_lat=t_lat,
                    target_lon=t_lon,
                    city_name=c_name,
                    acg_data=acg_data,
                    ls_data=ls_data,
                    parans=parans,
                    goal_key=goal_key,
                )
            )

        best_by_sphere: Dict[str, Dict[str, Any]] = {}
        if cities_out:
            for s_key in ("career_money", "love_partners", "home_comfort", "energy_health", "risks_parans", "growth_travel"):
                winner = max(cities_out, key=lambda c: int((c.get("sphere_scores") or {}).get(s_key, 0)))
                best_by_sphere[s_key] = {
                    "city": winner["city"],
                    "score": int((winner.get("sphere_scores") or {}).get(s_key, 0)),
                }

        return {
            "algo_version": RELOCATION_ALGO_VERSION,
            "cities": cities_out,
            "best_by_sphere": best_by_sphere,
        }

    def _detect_natal_malefic_afflictions(self, jd: float) -> Dict[str, Set[str]]:
        """Lightweight Swiss Ephemeris check for natal squares/oppositions from Saturn/Mars/Pluto."""
        afflicted: Dict[str, Set[str]] = {}
        lons: Dict[str, float] = {}
        for pname in _GENERAL_CORE_PLANETS:
            pid = SWISSEPH_OBJECTS.get(pname)
            if pid is None:
                continue
            try:
                res, _ = swe.calc_ut(jd, pid, swe.FLG_SWIEPH)
                lons[pname] = float(res[0]) % 360.0
            except Exception:
                continue
        malefics = ("Saturn", "Mars", "Pluto")
        for target, t_lon in lons.items():
            for mal in malefics:
                if mal == target or mal not in lons:
                    continue
                diff = abs((t_lon - lons[mal] + 180.0) % 360.0 - 180.0)
                if abs(diff - 90.0) <= 6.0 or abs(diff - 180.0) <= 6.0:
                    afflicted.setdefault(target, set()).add(mal)
        return afflicted

    @staticmethod
    def _select_eligible_cities(country_cities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Prefer >=300k cities, softly falling back to >=50k then all cities for compact countries."""
        tier_300 = [c for c in country_cities if int(c.get("population") or 0) >= 300_000]
        if tier_300:
            return tier_300
        tier_50 = [c for c in country_cities if int(c.get("population") or 0) >= 50_000]
        return tier_50 or country_cities

    @staticmethod
    def _weighted_top3_score(sorted_scores: List[int]) -> float:
        """Size-neutral weighted average of top 1-3 cities (prevents US/CN/IN population bias)."""
        if not sorted_scores:
            return 0.0
        weights = (0.50, 0.30, 0.20)
        k = min(3, len(sorted_scores))
        w_slice = weights[:k]
        total_w = sum(w_slice)
        return sum(float(sorted_scores[i]) * w_slice[i] for i in range(k)) / total_w

    @staticmethod
    def _score_compact_city_for_atlas_goal(
        aspects_tuples: List[Tuple[str, str, int, int, str]],
        paran_pairs: List[Tuple[int, float]],
        enriched_parans: List[Dict[str, Any]],
        population: int,
        goal_norm: str,
        target_planets: Set[str],
        target_angles: Set[str],
    ) -> Tuple[int, Optional[Tuple[str, str, int, int, str]], bool]:
        """Compute normalized 0-100 goal score and best aspect tuple from compact scan row."""
        best_asp: Optional[Tuple[str, str, int, int, str]] = None
        best_rank = (-1, -1.0)
        has_ls = False
        has_acg = False
        raw_pts = 0.0

        for asp in aspects_tuples:
            pl, ang, dist_i, score_i, a_type = asp
            if pl not in target_planets:
                continue
            is_ls = a_type == "ls"
            if is_ls:
                has_ls = True
            else:
                has_acg = True

            if is_ls:
                pts = float(score_i)
            else:
                base = 95.0 if a_type == "zenith" else 100.0
                if target_angles and ang in target_angles:
                    base *= 1.35
                if goal_norm == "all":
                    base *= _BENEFIC_PRIORITY_WEIGHT.get(pl, 1.0)
                pts = base * max(0.0, 1.0 - (float(dist_i) / 700.0))

            raw_pts += pts
            rk = (0 if is_ls else 1, float(score_i))
            if rk > best_rank:
                best_rank = rk
                best_asp = asp

        if raw_pts <= 0.0:
            return 0, None, False

        if has_acg and has_ls:
            raw_pts *= 1.15

        best_harm = 0.0
        for pi, d_deg in paran_pairs:
            ep = enriched_parans[pi]
            if ep["tone"] == "harmonious" and (ep["planet_a"] in target_planets or ep["planet_b"] in target_planets):
                st = 1.0 - (d_deg / PARAN_ORB_DEG)
                if st > best_harm:
                    best_harm = st
        if best_harm > 0.0:
            raw_pts *= (1.0 + 0.15 * best_harm)

        if population >= 1_000_000:
            raw_pts *= 1.18
        elif population >= 300_000:
            raw_pts *= 1.10
        elif population >= 100_000:
            raw_pts *= 0.94
        else:
            raw_pts *= 0.72

        norm_score = int(max(1, min(99, round(100.0 * (1.0 - math.exp(-raw_pts / 115.0))))))
        return norm_score, best_asp, has_ls

    @staticmethod
    def _compute_compact_city_caution(
        aspects_tuples: List[Tuple[str, str, int, int, str]],
        paran_pairs: List[Tuple[int, float]],
        enriched_parans: List[Dict[str, Any]],
        natal_afflictions: Dict[str, Set[str]],
    ) -> Tuple[int, float, List[Dict[str, Any]]]:
        """Compute unified stability (8..96), tension_pts, and top caution factors from compact row."""
        risk_val = 20.0
        tension_pts = 0.0
        factors: List[Dict[str, Any]] = []

        for pl, ang, dist_i, score_i, _ in aspects_tuples:
            if pl in ("Saturn", "Mars", "Pluto") and ang in ("MC", "ASC", "DSC", "IC") and dist_i <= 450:
                proximity = max(0.0, 1.0 - (float(dist_i) / 450.0))
                aff_bonus = 1.25 if pl in natal_afflictions else 1.0
                weight = 34.0 if pl in ("Saturn", "Pluto") else 28.0
                pts = weight * proximity * aff_bonus
                tension_pts += pts
                risk_val += pts * 0.65
                factors.append(
                    {
                        "type": "line",
                        "planet": pl,
                        "angle": ang,
                        "distance_km": dist_i,
                        "weight": round(pts, 1),
                    }
                )
            elif pl in ("Saturn", "Pluto", "Mars", "Uranus") and dist_i <= 500:
                risk_val += float(score_i) * 0.14

        for pi, d_deg in paran_pairs:
            ep = enriched_parans[pi]
            tone_p = ep["tone"]
            strength_p = max(0.0, 1.0 - (d_deg / PARAN_ORB_DEG))
            if tone_p == "tense":
                p_pts = 20.0 * strength_p
                tension_pts += p_pts
                risk_val += 14.0 * strength_p
                factors.append(
                    {
                        "type": "paran",
                        "planet_a": ep["planet_a"],
                        "angle_a": ep["angle_a"],
                        "planet_b": ep["planet_b"],
                        "angle_b": ep["angle_b"],
                        "delta_km": round(d_deg * 111.32, 1),
                        "weight": round(p_pts, 1),
                    }
                )
            elif tone_p == "transformative":
                risk_val += 6.0 * strength_p
            elif tone_p == "harmonious":
                risk_val -= 8.0 * strength_p

        stability = int(max(8, min(96, round(100.0 - max(4.0, min(92.0, risk_val))))))
        if len(factors) > 1:
            factors.sort(key=lambda f: float(f.get("weight") or 0.0), reverse=True)
        return stability, tension_pts, factors[:3]

    @measure_time
    def build_country_rankings(
        self,
        inp: BirthInput,
        goal_key: str = "all",
        region: str = "world",
        country_code: Optional[str] = None,
        cities: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Aggregate all 5,000+ cities by country and macroregion for the Country Atlas & Guido:
        - top_countries (Top 5 in region, each with up to 10 cities)
        - selected_country (up to 10 cities + status strong/mixed/caution/neutral + best_sphere)
        - caution_zones (Top 5 countries & Top 10 cities with hard angular Saturn/Mars/Pluto/parans)
        - neutral_zones (Countries with zero major sphere lines within 700 km)
        """
        t0 = time.perf_counter()
        goal_norm = normalize_atlas_goal(goal_key)
        region_norm = normalize_region(region)
        target_planets, target_angles = _get_atlas_goal_spec(goal_norm)

        city_db = cities if cities is not None else get_major_cities()
        jd = get_utc_jd_from_input(inp)
        natal_afflictions = self._detect_natal_malefic_afflictions(jd)
        acg_data = self.get_astrocartography_lines(inp)
        ls_data = self.get_local_space_lines(inp, include_paths=False)
        parans = self.calculate_parans(jd)

        # Restrict planetary scan strictly to core 10 planets (plus karma points only in karma mode)
        scan_filter = (_KARMIC_EXTRA_PLANETS | {"Saturn", "Mars", "Pluto"}) if goal_norm == "karma" else _GENERAL_CORE_PLANETS
        compact_rows, enriched_parans = self.calculate_city_scores_combined(
            acg_data=acg_data,
            ls_data=ls_data,
            cities=city_db,
            birth_lat=float(inp.lat),
            birth_lon=float(inp.lon),
            goal_key=None,
            parans=parans,
            include_neutral=True,
            planet_filter=scan_filter,
            compact=True,
        )

        birth_cc = resolve_country_code_from_coords(float(inp.lat), float(inp.lon), city_db) or "RU"
        selected_cc = str(country_code).strip().upper() if country_code else birth_cc
        if selected_cc not in COUNTRY_TO_REGION and selected_cc != birth_cc:
            selected_cc = birth_cc

        sphere_specs = {sk: _get_atlas_goal_spec(sk) for sk in _CORE_SPHERE_KEYS}

        by_country: Dict[str, List[Dict[str, Any]]] = {}
        caution_city_pool: List[Dict[str, Any]] = []

        for idx, all_aspects, acg_ls_crossing, parans_count, paran_pairs in compact_rows:
            c = city_db[idx]
            cc = str(c.get("country") or "").upper()
            if not cc:
                continue
            pop = int(c.get("population") or 0)

            g_score, best_asp, has_ls = self._score_compact_city_for_atlas_goal(
                all_aspects, paran_pairs, enriched_parans, pop, goal_norm, target_planets, target_angles
            )
            stability, tension_pts, caution_factors = self._compute_compact_city_caution(
                all_aspects, paran_pairs, enriched_parans, natal_afflictions
            )

            dto: Dict[str, Any] = {
                "name": c.get("name"),
                "name_ru": c.get("name_ru") or c.get("name"),
                "name_en": c.get("name_en") or c.get("name"),
                "country": cc,
                "country_code": cc,
                "macroregion": get_macroregion(cc),
                "lat": c.get("lat"),
                "lon": c.get("lon"),
                "population": pop,
                "score": g_score,
                "stability": stability,
                "main_planet": best_asp[0] if best_asp else None,
                "main_angle": best_asp[1] if best_asp else None,
                "distance_km": best_asp[2] if best_asp else None,
                "has_local_space": has_ls,
                "is_crossing": bool(best_asp and acg_ls_crossing),
                "parans_count": parans_count,
                "_aspects": all_aspects,
                "_paran_pairs": paran_pairs,
                "_tension_pts": tension_pts,
                "_caution_factors": caution_factors,
            }
            by_country.setdefault(cc, []).append(dto)

            if tension_pts > 0 and caution_factors:
                caution_city_pool.append(dto)

        def _serialize_city(d: Dict[str, Any], include_caution: bool = False, rank: Optional[int] = None) -> Dict[str, Any]:
            city_slug = str(d.get("name") or "").lower().replace(" ", "_")
            parans_summary = [
                {
                    "planet_a": enriched_parans[pi]["planet_a"],
                    "angle_a": enriched_parans[pi]["angle_a"],
                    "planet_b": enriched_parans[pi]["planet_b"],
                    "angle_b": enriched_parans[pi]["angle_b"],
                    "tone": enriched_parans[pi]["tone"],
                    "delta_km": round(d_deg * 111.32, 1),
                }
                for pi, d_deg in (d.get("_paran_pairs") or [])[:2]
            ]
            out = {
                "city_id": f"{d['country_code']}:{city_slug}",
                "name": d["name"],
                "name_ru": d["name_ru"],
                "name_en": d["name_en"],
                "country": d["country"],
                "country_code": d["country_code"],
                "macroregion": d["macroregion"],
                "lat": d["lat"],
                "lon": d["lon"],
                "population": d["population"],
                "score": d["score"],
                "stability": d["stability"],
                "main_planet": d["main_planet"],
                "main_angle": d["main_angle"],
                "distance_km": d["distance_km"],
                "has_local_space": d["has_local_space"],
                "is_crossing": d["is_crossing"],
                "parans_count": d["parans_count"],
                "parans_summary": parans_summary,
            }
            if rank is not None:
                out["rank"] = rank
            if include_caution:
                out["caution_score"] = int(min(99, round(d["_tension_pts"])))
                out["caution_factors"] = d["_caution_factors"]
            return out

        def _compute_best_sphere_for_country(eligible_cities: List[Dict[str, Any]]) -> str:
            sample = sorted(eligible_cities, key=lambda x: x["population"], reverse=True)[:5]
            best_sk = "wealth_and_money"
            best_val = -1.0
            for sk, (s_planets, s_angles) in sphere_specs.items():
                sk_scores = sorted(
                    (
                        self._score_compact_city_for_atlas_goal(
                            c["_aspects"], c["_paran_pairs"], enriched_parans, c["population"], sk, s_planets, s_angles
                        )[0]
                        for c in sample
                    ),
                    reverse=True,
                )
                avg_top = self._weighted_top3_score(sk_scores)
                if avg_top > best_val:
                    best_val = avg_top
                    best_sk = sk
            return best_sk

        country_summaries: Dict[str, Dict[str, Any]] = {}
        neutral_zones_list: List[Dict[str, Any]] = []
        caution_country_list: List[Dict[str, Any]] = []

        for cc, cc_cities in by_country.items():
            cc_region = get_macroregion(cc)
            eligible = self._select_eligible_cities(cc_cities)
            sorted_all = sorted(cc_cities, key=lambda c: (c["score"], c["population"]), reverse=True)
            sorted_elig = sorted(eligible, key=lambda c: (c["score"], c["population"]), reverse=True)

            strong_cities = [c for c in cc_cities if c["score"] >= 52]
            has_any_hit = any(c["score"] > 0 for c in cc_cities)

            top_elig_scores = [c["score"] for c in sorted_elig[:3] if c["score"] > 0]
            if not top_elig_scores:
                top_elig_scores = [c["score"] for c in sorted_all[:3] if c["score"] > 0]

            raw_weighted = self._weighted_top3_score(top_elig_scores)
            breadth_bonus = min(3.0, float(max(0, len(strong_cities) - 1)) * 0.75) if raw_weighted > 0 else 0.0
            country_score = int(min(99, round(raw_weighted + breadth_bonus))) if raw_weighted > 0 else 0

            # Caution profile for the country
            elig_caution = sorted(
                (c for c in eligible if c["_tension_pts"] > 0),
                key=lambda c: c["_tension_pts"],
                reverse=True,
            )
            if not elig_caution:
                elig_caution = sorted(
                    (c for c in cc_cities if c["_tension_pts"] > 0),
                    key=lambda c: c["_tension_pts"],
                    reverse=True,
                )
            avg_tension = self._weighted_top3_score([int(min(99, round(c["_tension_pts"]))) for c in elig_caution[:3]])
            avg_stability = (
                int(round(sum(c["stability"] for c in elig_caution[:3]) / len(elig_caution[:3])))
                if elig_caution
                else 82
            )

            # Country status classification
            max_city_score = sorted_all[0]["score"] if sorted_all else 0
            if not has_any_hit or max_city_score < 20:
                status = "neutral"
            elif country_score >= 60 and len(strong_cities) >= 1:
                status = "strong"
            elif avg_tension >= 40 and len(strong_cities) == 0:
                status = "caution"
            else:
                status = "mixed"

            country_summaries[cc] = {
                "country_code": cc,
                "macroregion": cc_region,
                "country_score": country_score,
                "strong_cities_count": len(strong_cities),
                "total_cities_in_db": len(cc_cities),
                "eligible": eligible,
                "status": status,
                "sorted_cities": sorted_all,
                "avg_tension": int(round(avg_tension)),
                "avg_stability": avg_stability,
                "elig_caution": elig_caution,
            }

            if status == "neutral":
                largest = sorted(cc_cities, key=lambda c: c["population"], reverse=True)[0]
                neutral_zones_list.append(
                    {
                        "country_code": cc,
                        "macroregion": cc_region,
                        "zone_type": "neutral",
                        "cities_count": len(cc_cities),
                        "eligible": eligible,
                        "sample_city": _serialize_city(largest),
                    }
                )

            if avg_tension >= 24.0 and elig_caution:
                caution_country_list.append(
                    {
                        "country_code": cc,
                        "macroregion": cc_region,
                        "caution_score": int(min(99, round(avg_tension))),
                        "stability": avg_stability,
                        "affected_cities_count": len([c for c in cc_cities if c["_tension_pts"] >= 20.0]),
                        "top_cities": [_serialize_city(c, include_caution=True, rank=i + 1) for i, c in enumerate(elig_caution[:5])],
                    }
                )

        # 1. top_countries (Top 5 filtered by macroregion)
        region_countries = [
            cs
            for cs in country_summaries.values()
            if cs["country_score"] > 0 and (region_norm == "world" or cs["macroregion"] == region_norm)
        ]
        region_countries.sort(
            key=lambda cs: (cs["country_score"], cs["strong_cities_count"]),
            reverse=True,
        )
        top_countries_out = []
        for idx, cs in enumerate(region_countries[:5]):
            top_countries_out.append(
                {
                    "rank": idx + 1,
                    "country_code": cs["country_code"],
                    "macroregion": cs["macroregion"],
                    "country_score": cs["country_score"],
                    "strong_cities_count": cs["strong_cities_count"],
                    "best_sphere": _compute_best_sphere_for_country(cs["eligible"]),
                    "status": cs["status"],
                    "top_cities": [
                        _serialize_city(c, rank=c_idx + 1)
                        for c_idx, c in enumerate(cs["sorted_cities"][:10])
                    ],
                }
            )

        # 2. selected_country (default birth country or user-selected ISO-2)
        sel_summary = country_summaries.get(selected_cc)
        if sel_summary is None and country_summaries:
            fallback_cc = birth_cc if birth_cc in country_summaries else next(iter(country_summaries.keys()))
            sel_summary = country_summaries[fallback_cc]
            selected_cc = fallback_cc

        selected_country_out: Dict[str, Any] = {}
        if sel_summary:
            if sel_summary["status"] == "neutral":
                sel_cities_src = sorted(
                    sel_summary["sorted_cities"],
                    key=lambda c: c["population"],
                    reverse=True,
                )[:10]
            else:
                sel_cities_src = sel_summary["sorted_cities"][:10]
            selected_country_out = {
                "country_code": sel_summary["country_code"],
                "macroregion": sel_summary["macroregion"],
                "country_score": sel_summary["country_score"],
                "status": sel_summary["status"],
                "best_sphere": _compute_best_sphere_for_country(sel_summary["eligible"]),
                "strong_cities_count": sel_summary["strong_cities_count"],
                "total_cities_in_db": sel_summary["total_cities_in_db"],
                "is_neutral_background": sel_summary["status"] == "neutral",
                "neutral_reason_code": "no_major_lines_700km" if sel_summary["status"] == "neutral" else None,
                "cities": [
                    _serialize_city(c, rank=c_idx + 1)
                    for c_idx, c in enumerate(sel_cities_src)
                ],
            }

        # 3. caution_zones (Top 5 caution countries + Top 10 caution cities)
        caution_country_list.sort(
            key=lambda x: (x["caution_score"], -x["stability"]),
            reverse=True,
        )
        caution_city_pool.sort(
            key=lambda c: (
                c["_tension_pts"] * (1.12 if c["population"] >= 300_000 else (0.95 if c["population"] >= 100_000 else 0.72)),
                c["population"],
            ),
            reverse=True,
        )
        caution_zones_out = {
            "top_countries": caution_country_list[:5],
            "top_cities": [
                _serialize_city(c, include_caution=True, rank=i + 1)
                for i, c in enumerate(caution_city_pool[:10])
            ],
        }

        # 4. neutral_zones
        filtered_neutral = [
            nz
            for nz in neutral_zones_list
            if region_norm == "world" or nz["macroregion"] == region_norm
        ]
        filtered_neutral.sort(key=lambda nz: nz["cities_count"], reverse=True)
        neutral_serialized = [
            {
                "country_code": nz["country_code"],
                "macroregion": nz["macroregion"],
                "zone_type": nz["zone_type"],
                "cities_count": nz["cities_count"],
                "best_sphere": _compute_best_sphere_for_country(nz["eligible"]),
                "sample_city": nz["sample_city"],
            }
            for nz in filtered_neutral[:20]
        ]
        neutral_zones_out = {
            "zone_type": "neutral",
            "selected_country_is_neutral": bool(selected_country_out.get("is_neutral_background")),
            "countries_count": len(filtered_neutral),
            "countries": neutral_serialized,
        }

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "meta": {
                "algo_version": RELOCATION_ALGO_VERSION,
                "goal_key": goal_norm,
                "region": region_norm,
                "selected_country_code": selected_cc,
                "birth_country_code": birth_cc,
                "compute_ms": elapsed_ms,
                "total_countries": len(country_summaries),
                "total_cities": len(city_db),
            },
            "top_countries": top_countries_out,
            "selected_country": selected_country_out,
            "caution_zones": caution_zones_out,
            "neutral_zones": neutral_zones_out,
        }

    @measure_time
    def check_single_point(
        self,
        inp: BirthInput,
        target_lat: float,
        target_lon: float,
        target_name: str = "Target",
        goal_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        acg_data = self.get_astrocartography_lines(inp)
        ls_data = self.get_local_space_lines(inp)
        jd = get_utc_jd_from_input(inp)
        parans = self.calculate_parans(jd)

        single_city = [{"name": target_name, "lat": target_lat, "lon": target_lon, "country": "Custom Point"}]

        results = self.calculate_city_scores_combined(
            acg_data,
            ls_data,
            single_city,
            float(inp.lat),
            float(inp.lon),
            goal_key=goal_key,
            parans=parans,
        )
        if results and len(results) > 0:
            return results[0]

        matched_parans, parans_count = self.match_parans_for_latitude(parans, target_lat, goal_key=goal_key, limit=5)
        return {
            "name": target_name,
            "lat": target_lat,
            "lon": target_lon,
            "aspects": [],
            "is_crossing": False,
            "acg_ls_crossing": False,
            "parans": matched_parans,
            "parans_count": parans_count,
        }

    @staticmethod
    def _circular_angle_diff(a: float, b: float) -> float:
        return abs(((float(a) - float(b) + 540.0) % 360.0) - 180.0)

    @staticmethod
    def _norm_azimuth(az: float) -> float:
        return round(float(az) % 360.0, 2) % 360.0

    @staticmethod
    def _compass_dir_code(az: float) -> str:
        dirs = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
        idx = int(((float(az) % 360.0) + 22.5) // 45.0) % 8
        return dirs[idx]

    @staticmethod
    def _reverse_display_key(planet: str) -> Optional[str]:
        if planet == "Medium_Coeli":
            return "Imum_Coeli"
        if planet == "Ascendant":
            return "Descendant"
        if planet in ("True_North_Lunar_Node", "North_Node", "Node", "Mean_Node"):
            return "South_Node"
        return None

    def get_romantic_local_space_azimuths(
        self,
        inp: BirthInput,
        *,
        ruler_7_planet: Optional[str] = None,
        include_angles: bool = True,
        companion_orb_deg: float = 4.0,
    ) -> List[Dict[str, Any]]:
        """
        Лёгкий внутренний хелпер для скоринга partner:
        возвращает 3 опорных направления (Venus, Juno/DSC, Jupiter) с азимутом,
        стороной света и флагом intensity_companion (Pluto/Saturn/Uranus в ±4°).
        """
        ls_data = self.get_local_space_lines(inp, include_paths=False)
        intensity_planets = ("Pluto", "Saturn", "Uranus")

        def _find_companions(target_az: float, exclude: Set[str]) -> List[Dict[str, Any]]:
            comps: List[Dict[str, Any]] = []
            for p_name in intensity_planets:
                if p_name in exclude or p_name not in ls_data:
                    continue
                p_az = float(ls_data[p_name]["azimuth"]) % 360.0
                d_fwd = self._circular_angle_diff(target_az, p_az)
                d_rev = self._circular_angle_diff(target_az, (p_az + 180.0) % 360.0)
                if d_fwd <= companion_orb_deg:
                    comps.append({"planet": p_name, "azimuth_deg": self._norm_azimuth(p_az), "delta_deg": round(d_fwd, 1), "is_reverse": False})
                elif d_rev <= companion_orb_deg:
                    comps.append({"planet": p_name, "azimuth_deg": self._norm_azimuth(p_az + 180.0), "delta_deg": round(d_rev, 1), "is_reverse": True})
            comps.sort(key=lambda x: x["delta_deg"])
            return comps

        sectors: List[Dict[str, Any]] = []
        # 1. Venus (лёгкий контакт, симпатия)
        if "Venus" in ls_data:
            az = self._norm_azimuth(ls_data["Venus"]["azimuth"])
            comps = _find_companions(az, {"Venus"})
            sectors.append({
                "key": "venus",
                "planet": "Venus",
                "highlight_keys": ["venus"],
                "azimuth_deg": round(az) % 360,
                "azimuth_exact": az,
                "compass_dir": self._compass_dir_code(az),
                "is_reverse": False,
                "intensity_companion": comps[0] if comps else None,
            })

        # 2. DSC и Juno (серьёзный союз, партнёрство):
        # объединяем только если круговая разница <= 10°, иначе отдаём двумя отдельными секторами.
        has_juno = "Juno" in ls_data
        juno_az = self._norm_azimuth(ls_data["Juno"]["azimuth"]) if has_juno else None
        if include_angles and "Ascendant" in ls_data:
            dsc_az = self._norm_azimuth(float(ls_data["Ascendant"]["azimuth"]) + 180.0)
            dsc_juno_merged = bool(
                has_juno and juno_az is not None and self._circular_angle_diff(dsc_az, juno_az) <= 10.0
            )
            hl = ["dsc"]
            if dsc_juno_merged:
                hl.append("juno")
            if ruler_7_planet:
                hl.append(ruler_7_planet.lower())
            comps = _find_companions(dsc_az, {"Ascendant", "Descendant"})
            sectors.append({
                "key": "dsc" if dsc_juno_merged else "dsc_only",
                "planet": "Descendant",
                "secondary_planet": "Juno" if dsc_juno_merged else None,
                "secondary_azimuth_deg": (round(juno_az) % 360) if (dsc_juno_merged and juno_az is not None) else None,
                "highlight_keys": hl,
                "azimuth_deg": round(dsc_az) % 360,
                "azimuth_exact": dsc_az,
                "compass_dir": self._compass_dir_code(dsc_az),
                "is_reverse": True,
                "intensity_companion": comps[0] if comps else None,
            })
            if has_juno and juno_az is not None and not dsc_juno_merged:
                j_comps = _find_companions(juno_az, {"Juno"})
                sectors.append({
                    "key": "juno",
                    "planet": "Juno",
                    "highlight_keys": ["juno"],
                    "azimuth_deg": round(juno_az) % 360,
                    "azimuth_exact": juno_az,
                    "compass_dir": self._compass_dir_code(juno_az),
                    "is_reverse": False,
                    "intensity_companion": j_comps[0] if j_comps else None,
                })
        elif has_juno and juno_az is not None:
            comps = _find_companions(juno_az, {"Juno"})
            sectors.append({
                "key": "juno",
                "planet": "Juno",
                "highlight_keys": ["juno"],
                "azimuth_deg": round(juno_az) % 360,
                "azimuth_exact": juno_az,
                "compass_dir": self._compass_dir_code(juno_az),
                "is_reverse": False,
                "intensity_companion": comps[0] if comps else None,
            })

        # 3. Jupiter (расширение круга, новые компании)
        if "Jupiter" in ls_data:
            az = self._norm_azimuth(ls_data["Jupiter"]["azimuth"])
            comps = _find_companions(az, {"Jupiter"})
            sectors.append({
                "key": "jupiter",
                "planet": "Jupiter",
                "highlight_keys": ["jupiter"],
                "azimuth_deg": round(az) % 360,
                "azimuth_exact": az,
                "compass_dir": self._compass_dir_code(az),
                "is_reverse": False,
                "intensity_companion": comps[0] if comps else None,
            })

        return sectors

    @measure_time
    def check_local_space_point(self, inp: BirthInput, target_lat: float, target_lon: float, target_name: str = "Target") -> Dict[str, Any]:
        bearing_to_target = self._norm_azimuth(calculate_bearing(float(inp.lat), float(inp.lon), target_lat, target_lon))
        ls_data = self.get_local_space_lines(inp, include_paths=False)
        LS_ORB_DEGREES = 3.5
        aspects = []

        for planet, p_data in ls_data.items():
            planet_az = float(p_data["azimuth"]) % 360.0
            p_group = p_data.get("group") or self._classify_ls_group(planet)

            diff_fwd = self._circular_angle_diff(bearing_to_target, planet_az)
            planet_az_rev = (planet_az + 180.0) % 360.0
            diff_rev = self._circular_angle_diff(bearing_to_target, planet_az_rev)

            if diff_fwd <= LS_ORB_DEGREES:
                score = int(round(100 * (1 - diff_fwd / LS_ORB_DEGREES)))
                aspects.append({
                    "planet": planet,
                    "display_key": planet,
                    "type": "ls",
                    "angle": "local_space",
                    "direction": "direct",
                    "is_reverse": False,
                    "azimuth": self._norm_azimuth(planet_az),
                    "orb": round(diff_fwd, 2),
                    "delta_deg": round(diff_fwd, 1),
                    "group": p_group,
                    "score": max(1, score),
                })
            elif diff_rev <= LS_ORB_DEGREES:
                score = int(round(100 * (1 - diff_rev / LS_ORB_DEGREES)))
                rev_key = self._reverse_display_key(planet) or planet
                aspects.append({
                    "planet": planet,
                    "display_key": rev_key,
                    "type": "ls",
                    "angle": "local_space",
                    "direction": "opposite",
                    "is_reverse": True,
                    "azimuth": self._norm_azimuth(planet_az_rev),
                    "orb": round(diff_rev, 2),
                    "delta_deg": round(diff_rev, 1),
                    "group": p_group,
                    "score": max(1, score),
                })

        aspects.sort(key=lambda x: (x["orb"], -x["score"]))
        return {
            "name": target_name,
            "center_lat": float(inp.lat),
            "center_lon": float(inp.lon),
            "lat": target_lat,
            "lon": target_lon,
            "bearing": self._norm_azimuth(bearing_to_target),
            "bearing_rounded": int(round(bearing_to_target)) % 360,
            "orb_used_deg": LS_ORB_DEGREES,
            "aspects": aspects,
            "is_crossing": len(aspects) > 0,
            "algo_version": LS_ALGO_VERSION,
        }
    
    @measure_time
    def get_local_space_chart(self, inp) -> Dict[str, Any]:
        """
        Рассчитывает круговую карту Local Space: 
        единые топоцентрические азимуты, высоту над/под горизонтом и аспекты,
        корректно работает с любыми IANA и дробными UTC-поясами (+05:30).
        """
        jd = get_utc_jd_from_input(inp)
        geopos = (float(inp.lon), float(inp.lat), 0.0)
        swe.set_topo(float(inp.lon), float(inp.lat), 0.0)
        
        ls_planets = []
        target_points = [
            "Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", 
            "Saturn", "Uranus", "Neptune", "Pluto", "Chiron", 
            "True_North_Lunar_Node", "Mean_Lilith", "Selena"
        ]
        
        for p_name in target_points:
            swe_id = SWISSEPH_OBJECTS.get(p_name)
            if swe_id is None: continue
                
            try:
                flags = swe.FLG_SWIEPH | swe.FLG_TOPOCTR | swe.FLG_EQUATORIAL
                res_eq, _ = swe.calc_ut(jd, swe_id, flags)
            except Exception:
                try:
                    flags = swe.FLG_MOSEPH | swe.FLG_TOPOCTR | swe.FLG_EQUATORIAL
                    res_eq, _ = swe.calc_ut(jd, swe_id, flags)
                except Exception:
                    continue
            planet_coords = (res_eq[0], res_eq[1], res_eq[2])
            azalt = swe.azalt(jd, swe.EQU2HOR, geopos, 0.0, 0.0, planet_coords)
            
            compass_azimuth = (azalt[0] + 180.0) % 360.0
            true_altitude = azalt[1]
            
            ls_planets.append({
                "name": p_name,
                "azimuth": round(compass_azimuth, 4),
                "altitude": round(true_altitude, 4),
                "is_above_horizon": true_altitude > 0,
                "group": self._classify_ls_group(p_name),
            })
            
        ls_aspect_rules = {
            0:   ("conjunction", 3.0),
            60:  ("sextile", 2.0),
            90:  ("square", 2.5),
            120: ("trine", 2.0),
            180: ("opposition", 3.0)
        }
        
        aspects = []
        for i in range(len(ls_planets)):
            for j in range(i + 1, len(ls_planets)):
                p1 = ls_planets[i]
                p2 = ls_planets[j]
                
                diff = abs(p1["azimuth"] - p2["azimuth"])
                if diff > 180:
                    diff = 360 - diff
                    
                for angle, (asp_name, max_orb) in ls_aspect_rules.items():
                    orb = abs(diff - angle)
                    if orb <= max_orb:
                        aspects.append({
                            "p1": p1["name"],
                            "p2": p2["name"],
                            "type": asp_name,
                            "orb": round(orb, 4)
                        })
                        
        return {
            "meta": {
                "type": "local_space_chart",
                "algo_version": LS_ALGO_VERSION,
                "lat": float(inp.lat),
                "lon": float(inp.lon)
            },
            "planets": ls_planets,
            "aspects": aspects
        }

    @staticmethod
    def _season_match_for_month(best_months: List[int], month: Optional[int]) -> Tuple[str, float]:
        if not month or not (1 <= int(month) <= 12):
            return "peak", 1.0
        m = int(month)
        bm = set(int(x) for x in (best_months or []))
        if not bm or m in bm:
            return "peak", 1.18
        prev_m = 12 if m == 1 else m - 1
        next_m = 1 if m == 12 else m + 1
        if prev_m in bm or next_m in bm:
            return "shoulder", 1.0
        return "off_season", 0.72

    @measure_time
    def build_vacation_resorts(
        self,
        inp: BirthInput,
        vacation_type: str = "beach",
        month: Optional[int] = None,
        region: str = "world",
    ) -> Dict[str, Any]:
        """
        Evaluate ~200+ curated world/CIS resorts with vacation-specific astrocartography
        weights, parans, and seasonal fit (< 25ms cold).
        """
        t0 = time.perf_counter()
        vtype_raw = str(vacation_type or "beach").strip().lower()
        vtype_aliases = {
            "beach": "beach",
            "sea": "beach",
            "relax": "beach",
            "romantic": "romantic",
            "love": "romantic",
            "spa": "spa_retreat",
            "spa_retreat": "spa_retreat",
            "retreat": "spa_retreat",
            "city": "city_break",
            "city_break": "city_break",
            "mountains": "mountains_active",
            "mountains_active": "mountains_active",
            "active": "mountains_active",
            "sport": "mountains_active",
        }
        vtype = vtype_aliases.get(vtype_raw, "beach")
        reg_raw = str(region or "world").strip().lower()
        reg_aliases = {
            "world": "world",
            "cis": "cis_russia",
            "cis_russia": "cis_russia",
            "russia": "cis_russia",
            "europe": "europe",
            "middle_east": "middle_east",
            "asia": "asia",
            "islands": "islands",
            "americas": "americas",
            "africa": "africa",
        }
        reg_norm = reg_aliases.get(reg_raw, "world")

        resorts = get_resorts_catalog()
        if not resorts:
            return {"meta": {"algo_version": VACATION_ALGO_VERSION, "compute_ms": 0.0}, "top_resorts": [], "caution_resorts": []}

        # Filter by region early (keep full catalog when 'world')
        pool = [r for r in resorts if reg_norm == "world" or r.get("region") == reg_norm]
        if not pool:
            pool = resorts

        jd = get_utc_jd_from_input(inp)
        core_set = set(_GENERAL_CORE_PLANETS)
        acg_data = self.get_astrocartography_lines(inp, planet_names=core_set)
        parans = self.calculate_parans(jd)

        compact_rows, enriched_parans = self.calculate_city_scores_combined(
            acg_data=acg_data,
            ls_data=None,
            cities=pool,
            birth_lat=float(inp.lat),
            birth_lon=float(inp.lon),
            goal_key=None,
            parans=parans,
            include_neutral=True,
            planet_filter=core_set,
            compact=True,
        )

        # Vacation planetary weight rules
        pos_weights: Dict[str, float] = {
            "Venus": 1.38,
            "Jupiter": 1.32,
            "Sun": 1.24,
            "Moon": 1.18,
            "Neptune": 1.26 if vtype == "spa_retreat" else 0.70,
            "Mercury": 1.24 if vtype == "city_break" else 0.85,
            "Mars": 1.16 if vtype == "mountains_active" else 0.0,
            "Uranus": 0.75,
        }
        # Vacation caution/penalty weights
        pen_weights: Dict[str, float] = {
            "Saturn": 1.35,
            "Pluto": 1.20,
            "Mars": 0.0 if vtype == "mountains_active" else 1.15,
        }

        effect_by_planet = {
            "Venus": "romance_harmony",
            "Jupiter": "luxury_joy",
            "Sun": "solar_recharge",
            "Moon": "sea_comfort",
            "Neptune": "ocean_retreat",
            "Mercury": "urban_buzz",
            "Mars": "active_drive",
            "Uranus": "fresh_reset",
        }

        positive_candidates: List[Dict[str, Any]] = []
        caution_candidates: List[Dict[str, Any]] = []

        for idx, aspects_tuples, _, parans_count, paran_pairs in compact_rows:
            r = pool[idx]
            cats = r.get("categories") or []
            cat_match = vtype in cats
            season_match, season_mult = self._season_match_for_month(r.get("best_months") or [], month)

            raw_pos = 0.0
            raw_pen = 0.0
            best_pos: Optional[Tuple[str, str, int, float]] = None
            best_pen: Optional[Tuple[str, str, int, float]] = None

            for pl, ang, dist_i, _, a_type in aspects_tuples:
                dist_f = float(dist_i)
                base = (95.0 if a_type == "zenith" else 100.0) * max(0.0, 1.0 - (dist_f / 700.0))
                pw = pos_weights.get(pl, 0.0)
                if pw > 0.0 and base > 0.0:
                    pts = base * pw
                    raw_pos += pts
                    if best_pos is None or pts > best_pos[3]:
                        best_pos = (pl, ang, dist_i, pts)

                kw = pen_weights.get(pl, 0.0)
                if kw > 0.0 and dist_f <= 500.0:
                    p_pts = 100.0 * max(0.0, 1.0 - (dist_f / 500.0)) * kw
                    raw_pen += p_pts
                    if best_pen is None or p_pts > best_pen[3]:
                        best_pen = (pl, ang, dist_i, p_pts)

            # Evaluate vacation parans
            best_tense_paran = None
            for pi, d_deg in paran_pairs:
                ep = enriched_parans[pi]
                st = max(0.0, 1.0 - (d_deg / PARAN_ORB_DEG))
                pa, pb = ep["planet_a"], ep["planet_b"]
                if ep["tone"] == "harmonious":
                    raw_pos += 14.0 * st
                elif ep["tone"] == "tense":
                    if vtype == "mountains_active" and {pa, pb}.issubset({"Mars", "Sun", "Jupiter"}):
                        raw_pos += 6.0 * st
                    else:
                        raw_pen += 22.0 * st
                        if best_tense_paran is None:
                            best_tense_paran = (ep, round(d_deg * 111.32, 1))

            # Net vacation score (penalized by heavy Saturn/Pluto interference)
            net_pts = max(0.0, raw_pos - 0.55 * raw_pen)
            # Even if no strong ACG line is nearby, seasonal matching resort keeps modest base
            if cat_match and net_pts < 25.0:
                net_pts = max(net_pts, 18.0)
            net_pts *= season_mult
            if cat_match:
                net_pts *= 1.18

            vac_score = int(max(12, min(99, round(100.0 * (1.0 - math.exp(-net_pts / 110.0))))))
            parans_summary = [
                {
                    "planet_a": enriched_parans[pi]["planet_a"],
                    "angle_a": enriched_parans[pi]["angle_a"],
                    "planet_b": enriched_parans[pi]["planet_b"],
                    "angle_b": enriched_parans[pi]["angle_b"],
                    "tone": enriched_parans[pi]["tone"],
                    "delta_km": round(d_deg * 111.32, 1),
                }
                for pi, d_deg in paran_pairs[:2]
            ]

            base_item = {
                "id": r["id"],
                "name_i18n": r["name_i18n"],
                "country_code": r["country_code"],
                "country_i18n": r["country_i18n"],
                "region": r["region"],
                "lat": r["lat"],
                "lon": r["lon"],
                "iata_code": r["iata_code"],
                "categories": cats,
                "best_months": r.get("best_months") or [],
                "category_match": cat_match,
                "season_match": season_match,
                "score": vac_score,
                "main_planet": best_pos[0] if best_pos else None,
                "main_angle": best_pos[1] if best_pos else None,
                "distance_km": best_pos[2] if best_pos else None,
                "effect_code": effect_by_planet.get(best_pos[0], "quiet_rest") if best_pos else "quiet_rest",
                "parans_count": parans_count,
                "parans_summary": parans_summary,
                "_raw_net": net_pts,
                "_raw_pen": raw_pen,
                "_best_pen": best_pen,
                "_tense_paran": best_tense_paran,
            }
            positive_candidates.append(base_item)
            if raw_pen >= 22.0:
                caution_candidates.append(base_item)

        positive_candidates.sort(
            key=lambda x: (
                1 if x["category_match"] else 0,
                2 if x["season_match"] == "peak" else (1 if x["season_match"] == "shoulder" else 0),
                x["score"],
                x["_raw_net"],
            ),
            reverse=True,
        )

        top_resorts = []
        for rank, item in enumerate(positive_candidates[:10], start=1):
            clean = {k: v for k, v in item.items() if not k.startswith("_")}
            clean["rank"] = rank
            top_resorts.append(clean)

        caution_candidates.sort(key=lambda x: x["_raw_pen"], reverse=True)
        top_ids = {t["id"] for t in top_resorts[:3]}
        caution_resorts = []
        caution_rank = 1
        for item in caution_candidates:
            if item["id"] in top_ids:
                continue
            bp = item["_best_pen"]
            tp = item["_tense_paran"]
            c_code = "tense_paran"
            c_factor: Dict[str, Any] = {}
            if bp:
                pl_p, ang_p, d_p, _ = bp
                c_code = "saturn_fatigue" if pl_p == "Saturn" else ("pluto_tension" if pl_p == "Pluto" else "mars_friction")
                c_factor = {"type": "line", "planet": pl_p, "angle": ang_p, "distance_km": d_p}
            elif tp:
                ep_p, km_p = tp
                c_factor = {
                    "type": "paran",
                    "planet_a": ep_p["planet_a"],
                    "angle_a": ep_p["angle_a"],
                    "planet_b": ep_p["planet_b"],
                    "angle_b": ep_p["angle_b"],
                    "delta_km": km_p,
                }
            clean_c = {k: v for k, v in item.items() if not k.startswith("_")}
            clean_c["rank"] = caution_rank
            clean_c["caution_score"] = int(min(99, round(item["_raw_pen"] * 0.75)))
            clean_c["caution_code"] = c_code
            clean_c["caution_factor"] = c_factor
            caution_resorts.append(clean_c)
            caution_rank += 1
            if len(caution_resorts) >= 3:
                break

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "meta": {
                "algo_version": VACATION_ALGO_VERSION,
                "vacation_type": vtype,
                "month": month,
                "region": reg_norm,
                "resorts_evaluated": len(pool),
                "compute_ms": elapsed_ms,
            },
            "top_resorts": top_resorts,
            "caution_resorts": caution_resorts,
        }

    @measure_time
    def build_solar_vacation_resorts(
        self,
        inp: BirthInput,
        solar_year: int,
        base_lat: float,
        base_lon: float,
        base_city: str = "Home",
        goal: str = "all",
        region: str = "world",
        month: Optional[int] = None,
        precession_corrected: bool = False,
    ) -> Dict[str, Any]:
        """
        Compute Solar Return house shifts for ~200+ resorts on the exact Solar Return UTC instant (< 80ms cold).
        Automatically uses Whole Sign when |lat| >= 60 deg.
        """
        import datetime as _dt
        t0 = time.perf_counter()

        resorts = get_resorts_catalog()
        if not resorts:
            return {"meta": {"algo_version": SOLAR_VACATION_ALGO_VERSION}, "base_city_summary": {}, "recommended_window": {}, "top_solar_resorts": []}

        reg_raw = str(region or "world").strip().lower()
        reg_norm = reg_raw if reg_raw in {"world", "cis_russia", "europe", "middle_east", "asia", "islands", "americas", "africa"} else "world"
        pool = [r for r in resorts if reg_norm == "world" or r.get("region") == reg_norm] or resorts

        natal_jd_utc = get_utc_jd_from_input(inp)
        solar_jd_utc = find_exact_solar_return_jd(natal_jd_utc, int(solar_year), precession_corrected=precession_corrected)

        sy, sm, sd, sh_dec = swe.revjul(solar_jd_utc)
        solar_dt_utc = _dt.datetime(int(sy), int(sm), int(sd)) + _dt.timedelta(hours=float(sh_dec))
        win_start = (solar_dt_utc - _dt.timedelta(days=2)).strftime("%Y-%m-%d")
        win_end = (solar_dt_utc + _dt.timedelta(days=4)).strftime("%Y-%m-%d")
        solar_date_str = solar_dt_utc.strftime("%Y-%m-%d")
        target_month = int(month) if month and (1 <= int(month) <= 12) else int(sm)

        # Calculate all 10 Solar Return longitudes ONCE
        solar_lons: Dict[str, float] = {}
        for pname in PARAN_PLANETS:
            pid = SWISSEPH_OBJECTS.get(pname)
            if pid is None:
                continue
            try:
                res, _ = swe.calc_ut(solar_jd_utc, pid, swe.FLG_SWIEPH)
                solar_lons[pname] = float(res[0]) % 360.0
            except Exception:
                continue

        # Natal ACG resonance (Venus, Jupiter, Sun, Moon)
        acg_data = self.get_astrocartography_lines(inp, planet_names={"Venus", "Jupiter", "Sun", "Moon"})
        compact_acg, _ = self.calculate_city_scores_combined(
            acg_data=acg_data,
            ls_data=None,
            cities=pool,
            birth_lat=float(inp.lat),
            birth_lon=float(inp.lon),
            goal_key=None,
            parans=None,
            include_neutral=True,
            planet_filter={"Venus", "Jupiter", "Sun", "Moon"},
            compact=True,
        )

        goal_norm = str(goal or "all").strip().lower()
        goal_house_targets: Dict[str, Set[int]] = {
            "all": {1, 5, 9, 10, 11},
            "career_money": {10, 2, 11, 1, 9},
            "love": {7, 5, 1, 11},
            "health_energy": {1, 5, 9, 10},
            "joy_travel": {5, 9, 11, 3, 1},
        }
        positive_houses = goal_house_targets.get(goal_norm, goal_house_targets["all"])
        tough_houses = {6, 8, 12}
        angular_houses = {1, 4, 7, 10}
        pref_hs = getattr(inp, "house_system", "P") or "P"

        def _eval_solar_houses(t_lat: float, t_lon: float) -> Dict[str, Any]:
            hs_cfg = determine_house_system(latitude=float(t_lat), preferred_system=pref_hs)
            h_byte = hs_cfg.house_system_code.encode("ascii")
            try:
                cusps, ascmc = swe.houses_ex(solar_jd_utc, float(t_lat), float(t_lon), h_byte)
            except Exception:
                hs_cfg = determine_house_system(latitude=90.0, preferred_system="W")
                cusps, ascmc = swe.houses_ex(solar_jd_utc, float(t_lat), float(t_lon), b"W")
            houses = [float(h) for h in (cusps[1:13] if len(cusps) >= 13 else cusps[:12])]
            asc_deg = float(ascmc[0]) % 360.0
            asc_sign = SIGNS_SHORT[int(asc_deg // 30.0) % 12]
            p_houses: Dict[str, int] = {}
            for pname, plon in solar_lons.items():
                p_houses[pname] = _resolve_house_num(plon, houses, asc_deg, hs_cfg.house_system_code)
            return {
                "asc_sign": asc_sign,
                "house_system": hs_cfg.house_system_code,
                "houses": p_houses,
            }

        base_eval = _eval_solar_houses(float(base_lat), float(base_lon))
        base_h = base_eval["houses"]
        old_sun_h = int(base_h.get("Sun", 1))
        base_malefics_angular = sum(1 for m in ("Saturn", "Mars", "Pluto") if base_h.get(m) in angular_houses)
        base_malefics_tough = sum(1 for m in ("Saturn", "Mars", "Pluto") if base_h.get(m) in tough_houses)

        results: List[Dict[str, Any]] = []
        for idx, aspects_tuples, _, _, _ in compact_acg:
            r = pool[idx]
            ev = _eval_solar_houses(float(r["lat"]), float(r["lon"]))
            rh = ev["houses"]

            sun_h = int(rh.get("Sun", 1))
            ven_h = int(rh.get("Venus", 1))
            jup_h = int(rh.get("Jupiter", 1))
            malefics_angular = sum(1 for m in ("Saturn", "Mars", "Pluto") if rh.get(m) in angular_houses)
            malefics_tough = sum(1 for m in ("Saturn", "Mars", "Pluto") if rh.get(m) in tough_houses)

            pts = 35.0
            improved_points: List[str] = []

            if sun_h in positive_houses:
                pts += 22.0
                if old_sun_h in tough_houses:
                    pts += 16.0
                    improved_points.append("sun_out_of_tough_house")
                else:
                    improved_points.append("sun_in_strong_house")
            elif sun_h in tough_houses:
                pts -= 16.0

            if ven_h in positive_houses:
                pts += 14.0
                improved_points.append("venus_activated")
            if jup_h in positive_houses:
                pts += 15.0
                improved_points.append("jupiter_activated")

            if malefics_angular < base_malefics_angular:
                pts += float(base_malefics_angular - malefics_angular) * 10.0
                improved_points.append("malefics_off_angles")
            elif malefics_angular > base_malefics_angular:
                pts -= float(malefics_angular - base_malefics_angular) * 9.0

            if malefics_tough < base_malefics_tough:
                pts += float(base_malefics_tough - malefics_tough) * 7.0
                improved_points.append("malefics_out_of_6_8_12")

            if rh.get("Saturn") in angular_houses:
                pts -= 10.0
            if rh.get("Pluto") in (1, 10):
                pts -= 8.0

            # Natal harmonious ACG line resonance
            best_acg = None
            best_acg_pts = 0.0
            for pl, ang, dist_i, _, a_type in aspects_tuples:
                if float(dist_i) <= 500.0 and pl in ("Venus", "Jupiter", "Sun", "Moon"):
                    apts = max(0.0, 1.0 - float(dist_i) / 500.0) * (18.0 if pl in ("Venus", "Jupiter") else 14.0)
                    if apts > best_acg_pts:
                        best_acg_pts = apts
                        best_acg = {"planet": pl, "angle": ang, "distance_km": dist_i}
            pts += best_acg_pts
            if best_acg:
                improved_points.append("natal_acg_boost")

            season_match, season_mult = self._season_match_for_month(r.get("best_months") or [], target_month)
            pts *= season_mult

            score = int(max(15, min(99, round(pts))))
            results.append(
                {
                    "id": r["id"],
                    "name_i18n": r["name_i18n"],
                    "country_code": r["country_code"],
                    "country_i18n": r["country_i18n"],
                    "region": r["region"],
                    "lat": r["lat"],
                    "lon": r["lon"],
                    "iata_code": r["iata_code"],
                    "categories": r.get("categories") or [],
                    "old_sun_house": old_sun_h,
                    "new_sun_house": sun_h,
                    "solar_asc_sign": ev["asc_sign"],
                    "venus_house": ven_h,
                    "jupiter_house": jup_h,
                    "house_system": ev["house_system"],
                    "improved_points": improved_points[:3],
                    "acg_line": best_acg,
                    "season_match": season_match,
                    "score": score,
                }
            )

        results.sort(
            key=lambda x: (
                2 if x["season_match"] == "peak" else (1 if x["season_match"] == "shoulder" else 0),
                x["score"],
            ),
            reverse=True,
        )
        top_solar = []
        for idx, item in enumerate(results[:10], start=1):
            item["rank"] = idx
            top_solar.append(item)

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "meta": {
                "algo_version": SOLAR_VACATION_ALGO_VERSION,
                "solar_year": int(solar_year),
                "goal": goal_norm,
                "region": reg_norm,
                "birth_month": target_month,
                "resorts_evaluated": len(pool),
                "compute_ms": elapsed_ms,
            },
            "base_city_summary": {
                "city": base_city,
                "solar_sun_house": old_sun_h,
                "solar_asc_sign": base_eval["asc_sign"],
                "venus_house": int(base_h.get("Venus", 1)),
                "jupiter_house": int(base_h.get("Jupiter", 1)),
                "house_system": base_eval["house_system"],
                "solar_utc_datetime": solar_dt_utc.strftime("%Y-%m-%d %H:%M UTC"),
            },
            "recommended_window": {
                "solar_date": solar_date_str,
                "start_date": win_start,
                "end_date": win_end,
                "birth_month": target_month,
            },
            "top_solar_resorts": top_solar,
        }
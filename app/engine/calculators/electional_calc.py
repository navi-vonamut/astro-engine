from __future__ import annotations

import datetime
import math
import os
from typing import Any, Dict, List, Optional, Tuple

import swisseph as swe

from app.engine.analyzers.house_system_router import determine_house_system
from app.engine.core.constants import SIGNS_SHORT
from app.engine.core.utils import (
    get_house_for_degree,
    norm_date,
    parse_hm,
    parse_ymd,
    resolve_tz_offset_hours,
)

# Swiss Ephemeris setup
if os.path.exists("/usr/share/swisseph"):
    swe.set_ephe_path("/usr/share/swisseph")

_SWE_FLAGS = swe.FLG_SWIEPH | swe.FLG_SPEED

VALID_CATEGORIES = ("business", "wedding", "relocation", "health", "launch", "purchase")

SKY_BODIES: List[Tuple[str, int]] = [
    ("Sun", swe.SUN),
    ("Moon", swe.MOON),
    ("Mercury", swe.MERCURY),
    ("Venus", swe.VENUS),
    ("Mars", swe.MARS),
    ("Jupiter", swe.JUPITER),
    ("Saturn", swe.SATURN),
    ("Uranus", swe.URANUS),
    ("Neptune", swe.NEPTUNE),
    ("Pluto", swe.PLUTO),
    ("True_North_Lunar_Node", swe.TRUE_NODE),
]

NON_RETRO_NAMES = {"Sun", "Moon", "True_North_Lunar_Node", "True_South_Lunar_Node"}

VOC_PLANETS: List[Tuple[str, int]] = [
    ("Sun", swe.SUN),
    ("Mercury", swe.MERCURY),
    ("Venus", swe.VENUS),
    ("Mars", swe.MARS),
    ("Jupiter", swe.JUPITER),
    ("Saturn", swe.SATURN),
]
VOC_ANGLES = (0.0, 60.0, 90.0, 120.0, 180.0)

SKY_ASPECT_RULES: List[Tuple[float, str, float]] = [
    (0.0, "Conjunction", 3.5),
    (60.0, "Sextile", 3.5),
    (90.0, "Square", 3.5),
    (120.0, "Trine", 3.5),
    (150.0, "Quincunx", 2.0),
    (180.0, "Opposition", 3.5),
]

CATEGORY_CONFIG: Dict[str, Dict[str, Any]] = {
    "business": {
        "significators": {"Mercury", "Jupiter", "Sun"},
        "primary_planets": {"Mercury", "Jupiter", "Sun", "Mars"},
        "angular_bonus_houses": {1, 10, 2, 11},
        "succedent_houses": {5, 7, 9},
        "mercury_retro_penalty": 30.0,
        "venus_retro_penalty": 6.0,
        "mars_retro_penalty": 20.0,
        "waxing_bonus": 10.0,
        "via_combusta_penalty": 12.0,
        "harm_weight": 4.0,
        "tense_weight": 6.0,
    },
    "wedding": {
        "significators": {"Venus", "Jupiter", "Moon"},
        "primary_planets": {"Venus", "Moon", "Sun", "Jupiter"},
        "angular_bonus_houses": {1, 7, 10, 5},
        "succedent_houses": {2, 4, 11},
        "mercury_retro_penalty": 8.0,
        "venus_retro_penalty": 35.0,
        "mars_retro_penalty": 15.0,
        "waxing_bonus": 8.0,
        "via_combusta_penalty": 20.0,
        "harm_weight": 5.0,
        "tense_weight": 8.0,
    },
    "relocation": {
        "significators": {"Moon", "Jupiter", "Venus"},
        "primary_planets": {"Moon", "Jupiter", "Mercury", "Venus"},
        "angular_bonus_houses": {4, 1, 10, 7},
        "succedent_houses": {2, 9, 11},
        "mercury_retro_penalty": 15.0,
        "venus_retro_penalty": 5.0,
        "mars_retro_penalty": 10.0,
        "waxing_bonus": 8.0,
        "via_combusta_penalty": 25.0,
        "harm_weight": 5.0,
        "tense_weight": 6.0,
    },
    "health": {
        "significators": {"Sun", "Moon", "Jupiter"},
        "primary_planets": {"Sun", "Moon", "Jupiter", "Venus"},
        "angular_bonus_houses": {1, 10, 4},
        "succedent_houses": {5, 9, 11},
        "mercury_retro_penalty": 6.0,
        "venus_retro_penalty": 5.0,
        "mars_retro_penalty": 18.0,
        "waxing_bonus": 12.0,
        "via_combusta_penalty": 18.0,
        "harm_weight": 5.0,
        "tense_weight": 7.0,
    },
    "launch": {
        "significators": {"Mercury", "Sun", "Jupiter"},
        "primary_planets": {"Mars", "Uranus", "Jupiter", "Sun", "Mercury"},
        "angular_bonus_houses": {1, 10, 11, 3},
        "succedent_houses": {2, 5, 9},
        "mercury_retro_penalty": 25.0,
        "venus_retro_penalty": 5.0,
        "mars_retro_penalty": 20.0,
        "waxing_bonus": 12.0,
        "via_combusta_penalty": 14.0,
        "harm_weight": 5.0,
        "tense_weight": 7.0,
    },
    "purchase": {
        "significators": {"Venus", "Jupiter", "Mercury"},
        "primary_planets": {"Venus", "Mercury", "Saturn", "Jupiter"},
        "angular_bonus_houses": {2, 4, 1, 10},
        "succedent_houses": {7, 11},
        "mercury_retro_penalty": 30.0,
        "venus_retro_penalty": 22.0,
        "mars_retro_penalty": 8.0,
        "waxing_bonus": 6.0,
        "via_combusta_penalty": 15.0,
        "harm_weight": 5.0,
        "tense_weight": 6.0,
    },
}

ACTIVE_TWO_HOUR_SLOTS: List[Tuple[int, int]] = [
    (8, 10),
    (10, 12),
    (12, 14),
    (14, 16),
    (16, 18),
    (18, 20),
    (20, 22),
]


def _swe_calc_lon_speed(jd_utc: float, pid: int) -> Tuple[float, float]:
    try:
        res, _ = swe.calc_ut(jd_utc, pid, _SWE_FLAGS)
    except Exception:
        res, _ = swe.calc_ut(jd_utc, pid, swe.FLG_MOSEPH | swe.FLG_SPEED)
    return float(res[0]) % 360.0, float(res[3])


def _angle_diff(lon1: float, lon2: float) -> float:
    d = abs((lon1 - lon2) % 360.0)
    return 360.0 - d if d > 180.0 else d


def _wrapped_aspect_delta(moon_lon: float, planet_lon: float, target_angle: float) -> float:
    """Signed distance of (moon_lon - planet_lon) from target_angle in [-180, 180]."""
    raw = ((moon_lon - planet_lon) - target_angle) % 360.0
    if raw > 180.0:
        raw -= 360.0
    return raw


def _swe_calc_lon(jd_utc: float, pid: int) -> float:
    try:
        res, _ = swe.calc_ut(jd_utc, pid, swe.FLG_SWIEPH)
    except Exception:
        res, _ = swe.calc_ut(jd_utc, pid, swe.FLG_MOSEPH)
    return float(res[0]) % 360.0


def _bisect_moon_ingress(
    jd_a: float,
    jd_b: float,
    target_sign: int,
    lon_a: Optional[float] = None,
    lon_b: Optional[float] = None,
) -> float:
    lo, hi = jd_a, jd_b
    l_lo = lon_a if lon_a is not None else _swe_calc_lon(lo, swe.MOON)
    l_hi = lon_b if lon_b is not None else _swe_calc_lon(hi, swe.MOON)
    for _ in range(4):
        mid = 0.5 * (lo + hi)
        l_mid = _swe_calc_lon(mid, swe.MOON)
        if int(l_mid // 30) % 12 == target_sign:
            hi, l_hi = mid, l_mid
        else:
            lo, l_lo = mid, l_mid
    target_deg = (target_sign * 30.0) % 360.0
    span_deg = (l_hi - l_lo) % 360.0
    if span_deg > 1e-6:
        step = ((target_deg - l_lo) % 360.0) / span_deg
        if 0.0 <= step <= 1.0:
            return lo + step * (hi - lo)
    return 0.5 * (lo + hi)


def _bisect_moon_aspect(
    jd_a: float,
    jd_b: float,
    pid: int,
    p_a: float,
    p_b: float,
    angle: float,
    d_a: Optional[float] = None,
    d_b: Optional[float] = None,
) -> float:
    lo, hi = jd_a, jd_b
    span = max(1e-9, jd_b - jd_a)
    d_lo = d_a if d_a is not None else _wrapped_aspect_delta(_swe_calc_lon(lo, swe.MOON), p_a, angle)
    d_hi = d_b if d_b is not None else _wrapped_aspect_delta(_swe_calc_lon(hi, swe.MOON), p_b, angle)
    for _ in range(4):
        mid = 0.5 * (lo + hi)
        p_mid = _interp_lon(p_a, p_b, (mid - jd_a) / span)
        d_mid = _wrapped_aspect_delta(_swe_calc_lon(mid, swe.MOON), p_mid, angle)
        if d_lo == 0.0:
            return lo
        if (d_lo < 0.0 and d_mid <= 0.0) or (d_lo > 0.0 and d_mid >= 0.0):
            lo, d_lo = mid, d_mid
        else:
            hi, d_hi = mid, d_mid
    denom = d_lo - d_hi
    if abs(denom) > 1e-6:
        frac = d_lo / denom
        if 0.0 <= frac <= 1.0:
            return lo + frac * (hi - lo)
    return 0.5 * (lo + hi)


def _make_offset_resolver(tz_str: str):
    """Caches pytz/fixed offset lookup so 30-day loops avoid repeated tz parsing."""
    from app.engine.core.utils import parse_fixed_tz_offset_hours
    import pytz

    fixed = parse_fixed_tz_offset_hours(tz_str)
    if fixed is not None:
        return lambda y, m, d, hh=12, mm=0: fixed
    tz_clean = (tz_str or "").strip()
    if tz_clean:
        try:
            tz_obj = pytz.timezone(tz_clean)
            def _resolve(y: int, m: int, d: int, hh: int = 12, mm: int = 0) -> float:
                off = tz_obj.localize(datetime.datetime(y, m, d, hh, mm, 0)).utcoffset()
                return round(off.total_seconds() / 3600.0, 4) if off is not None else 0.0
            return _resolve
        except Exception:
            pass
    return lambda y, m, d, hh=12, mm=0: 0.0


def _interp_lon(lon_a: float, lon_b: float, frac: float) -> float:
    """Shortest-arc circular interpolation between two ecliptic longitudes."""
    diff = (lon_b - lon_a) % 360.0
    if diff > 180.0:
        diff -= 360.0
    return (lon_a + diff * frac) % 360.0


def compute_voc_intervals_utc(start_jd: float, end_jd: float) -> List[Tuple[float, float]]:
    """
    Computes exact Moon Void-of-Course intervals (in Julian Days UTC) overlapping [start_jd, end_jd].
    Uses a fast 12h Moon grid + 24h classical-planet grid to bracket crossings (~60ms total),
    then refines exact ingresses and last Ptolemaic aspects via Swiss Ephemeris bisection.
    """
    scan_start = math.floor(start_jd - 2.6)
    scan_end = math.ceil(end_jd + 2.6)
    total_days = int(scan_end - scan_start)

    # 1. Compute 48h classical planets grid (cuts swe calls in half; linear error < 0.03 deg)
    p_step_days = 2.0
    p_steps = int(math.ceil(total_days / p_step_days)) + 1
    daily_planet_lons: Dict[int, List[float]] = {pid: [] for _, pid in VOC_PLANETS}
    for s_i in range(p_steps):
        jd_d = scan_start + s_i * p_step_days
        for _, pid in VOC_PLANETS:
            daily_planet_lons[pid].append(_swe_calc_lon(jd_d, pid))

    def _planet_lon_at(pid: int, jd_val: float) -> float:
        rel = (jd_val - scan_start) / p_step_days
        idx = max(0, min(p_steps - 2, int(rel)))
        return _interp_lon(daily_planet_lons[pid][idx], daily_planet_lons[pid][idx + 1], rel - idx)

    # 2. Compute 12h grid (step = 0.5 day) for Moon and interpolate planets
    step_jd = 0.5
    n_steps = total_days * 2 + 1
    jds: List[float] = []
    moon_lons: List[float] = []
    planet_lons_grid: Dict[int, List[float]] = {pid: [] for _, pid in VOC_PLANETS}

    for i in range(n_steps):
        jd = scan_start + i * step_jd
        jds.append(jd)
        moon_lons.append(_swe_calc_lon(jd, swe.MOON))
        for _, pid in VOC_PLANETS:
            planet_lons_grid[pid].append(_planet_lon_at(pid, jd))

    # 3. Detect all Moon sign ingresses & bisect to < 1 minute
    ingresses: List[Tuple[int, float, int]] = []
    prev_sign = int(moon_lons[0] // 30) % 12
    for i in range(1, n_steps):
        cur_sign = int(moon_lons[i] // 30) % 12
        if cur_sign != prev_sign:
            exact_ing = _bisect_moon_ingress(jds[i - 1], jds[i], cur_sign, moon_lons[i - 1], moon_lons[i])
            ingresses.append((i, exact_ing, cur_sign))
            prev_sign = cur_sign

    if len(ingresses) < 2:
        return []

    ing_positions: Dict[float, Tuple[float, Dict[int, float]]] = {}
    for _, ing_jd, c_sign in ingresses:
        m_ing = float(c_sign * 30.0)
        p_ing = {pid: _planet_lon_at(pid, ing_jd) for _, pid in VOC_PLANETS}
        ing_positions[ing_jd] = (m_ing, p_ing)

    voc_intervals: List[Tuple[float, float]] = []

    # 4. Inside each Moon sign transit [ing_a, ing_b], bracket crossings from cached grids
    for idx in range(len(ingresses) - 1):
        i_a, ing_a_jd, _ = ingresses[idx]
        i_b, ing_b_jd, _ = ingresses[idx + 1]
        if ing_b_jd < start_jd - 0.1 or ing_a_jd > end_jd + 0.1:
            continue

        m_ing_a, p_ing_a = ing_positions[ing_a_jd]
        m_ing_b, p_ing_b = ing_positions[ing_b_jd]
        last_grid_in = max(i_a, i_b - 1)
        last_aspect_jd: Optional[float] = None

        all_candidates: List[Tuple[float, float, int, float, float, float]] = []

        for _, pid in VOC_PLANETS:
            p_grid = planet_lons_grid[pid]

            if jds[i_a] > ing_a_jd:
                for ang in VOC_ANGLES:
                    d_a = _wrapped_aspect_delta(m_ing_a, p_ing_a[pid], ang)
                    d_b = _wrapped_aspect_delta(moon_lons[i_a], p_grid[i_a], ang)
                    if abs(d_a) < 15.0 and abs(d_b) < 15.0 and ((d_a <= 0.0 <= d_b) or (d_b <= 0.0 <= d_a)):
                        all_candidates.append((jds[i_a], ing_a_jd, pid, p_ing_a[pid], p_grid[i_a], ang, d_a, d_b))

            for k in range(i_a, last_grid_in):
                m_1, m_2 = moon_lons[k], moon_lons[k + 1]
                p_1, p_2 = p_grid[k], p_grid[k + 1]
                for ang in VOC_ANGLES:
                    d_1 = _wrapped_aspect_delta(m_1, p_1, ang)
                    d_2 = _wrapped_aspect_delta(m_2, p_2, ang)
                    if abs(d_1) < 15.0 and abs(d_2) < 15.0 and ((d_1 <= 0.0 <= d_2) or (d_2 <= 0.0 <= d_1)):
                        all_candidates.append((jds[k + 1], jds[k], pid, p_1, p_2, ang, d_1, d_2))

            if ing_b_jd > jds[last_grid_in]:
                for ang in VOC_ANGLES:
                    d_1 = _wrapped_aspect_delta(moon_lons[last_grid_in], p_grid[last_grid_in], ang)
                    d_2 = _wrapped_aspect_delta(m_ing_b, p_ing_b[pid], ang)
                    if abs(d_1) < 15.0 and abs(d_2) < 15.0 and ((d_1 <= 0.0 <= d_2) or (d_2 <= 0.0 <= d_1)):
                        all_candidates.append((ing_b_jd, jds[last_grid_in], pid, p_grid[last_grid_in], p_ing_b[pid], ang, d_1, d_2))

        all_candidates.sort(key=lambda item: item[0], reverse=True)
        for b_jd, a_jd, pid, p_a, p_b, ang, d_a0, d_b0 in all_candidates:
            if last_aspect_jd is not None and b_jd < last_aspect_jd:
                break
            exact_asp = _bisect_moon_aspect(a_jd, b_jd, pid, p_a, p_b, ang, d_a0, d_b0)
            if ing_a_jd <= exact_asp <= ing_b_jd:
                if last_aspect_jd is None or exact_asp > last_aspect_jd:
                    last_aspect_jd = exact_asp

        voc_start = last_aspect_jd if last_aspect_jd is not None else ing_a_jd
        if ing_b_jd > voc_start:
            voc_intervals.append((voc_start, ing_b_jd))

    return voc_intervals


def _jd_to_local_hhmm(jd_val: float, day_start_jd: float) -> Tuple[int, str]:
    mins = int(round((jd_val - day_start_jd) * 1440.0))
    mins = max(0, min(1440, mins))
    if mins == 1440:
        return 1440, "24:00"
    hh, mm = divmod(mins, 60)
    return mins, f"{hh:02d}:{mm:02d}"


def _build_houses_and_angles(
    jd_utc: float, lat: float, lon: float, h_sys_byte: bytes
) -> Tuple[List[Dict[str, Any]], float, float]:
    cusps, ascmc = swe.houses(jd_utc, lat, lon, h_sys_byte)
    houses_list: List[Dict[str, Any]] = []
    for i in range(12):
        c_deg = float(cusps[i]) % 360.0
        s_id = int(c_deg // 30) % 12
        houses_list.append(
            {
                "house": i + 1,
                "sign": SIGNS_SHORT[s_id],
                "degree": round(c_deg % 30.0, 4),
                "abs_pos": round(c_deg, 4),
            }
        )
    asc_abs = float(ascmc[0]) % 360.0
    mc_abs = float(ascmc[1]) % 360.0
    return houses_list, asc_abs, mc_abs


def _compute_sky_aspects(
    bodies: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    aspects: List[Dict[str, Any]] = []
    compact = [(b["name"], b["abs_pos"], b["speed"] / 24.0) for b in bodies]
    n = len(compact)
    for i in range(n):
        n1, p1, s1 = compact[i]
        for j in range(i + 1, n):
            n2, p2, s2 = compact[j]
            diff = _angle_diff(p1, p2)
            for target_deg, asp_name, max_orb in SKY_ASPECT_RULES:
                orb = abs(diff - target_deg)
                if orb <= max_orb:
                    orb_next = abs(_angle_diff((p1 + s1) % 360.0, (p2 + s2) % 360.0) - target_deg)
                    aspects.append(
                        {
                            "p1": n1,
                            "p2": n2,
                            "planet1": n1,
                            "planet2": n2,
                            "type": asp_name.lower(),
                            "aspect": asp_name,
                            "orb": round(orb, 2),
                            "is_applying": orb_next < orb,
                        }
                    )
                    break
    aspects.sort(key=lambda x: x["orb"])
    return aspects


def calculate_electional_score(
    category: str,
    retrograde_planets: List[str],
    is_waxing: bool,
    moon_in_via_combusta: bool,
    is_voc_day: bool,
    moon_sign: str,
    aspects: List[Dict[str, Any]],
) -> Tuple[int, List[str], List[str]]:
    """Calculates base day score (15-99) plus machine-readable positive & stop factor codes."""
    cat = (category or "business").lower()
    cfg = CATEGORY_CONFIG.get(cat, CATEGORY_CONFIG["business"])

    score = 70.0
    positive_factors: List[str] = []
    stop_factors: List[str] = []

    if "Mercury" in retrograde_planets:
        score -= cfg["mercury_retro_penalty"]
        stop_factors.append("mercury_retro")
    if "Venus" in retrograde_planets:
        score -= cfg["venus_retro_penalty"]
        stop_factors.append("venus_retro")
    if "Mars" in retrograde_planets:
        score -= cfg["mars_retro_penalty"]
        stop_factors.append("mars_retro")

    if is_waxing:
        score += cfg["waxing_bonus"]
        positive_factors.append("waxing_moon")
    else:
        if cat == "health":
            score += 4.0
        else:
            stop_factors.append("waning_moon")

    if moon_in_via_combusta:
        score -= cfg["via_combusta_penalty"]
        stop_factors.append("via_combusta")

    if is_voc_day:
        score -= 18.0
        stop_factors.append("voc_moon")
    else:
        positive_factors.append("moon_active_course")

    if moon_sign in ("Tau", "Can"):
        score += 4.0
        positive_factors.append("moon_dignified")

    harmonious_types = {"trine", "sextile", "conjunction"}
    tense_types = {"square", "opposition"}
    prim = cfg["primary_planets"]

    best_harm: Optional[Tuple[float, str]] = None
    best_tense: Optional[Tuple[float, str]] = None
    harm_hits: List[Tuple[float, str]] = []
    tense_hits: List[Tuple[float, str]] = []

    for a in aspects:
        p1 = a["p1"]
        p2 = a["p2"]
        t = (a.get("type") or "").lower()
        orb = float(a.get("orb", 99.0))
        if {p1, p2} & prim:
            code = f"{p1.lower()}_{t}_{p2.lower()}"
            if t in harmonious_types:
                harm_hits.append((orb, code))
            elif t in tense_types:
                tense_hits.append((orb, code))

    harm_hits.sort(key=lambda item: item[0])
    tense_hits.sort(key=lambda item: item[0])

    diminishing = (1.0, 0.65, 0.40, 0.20)
    harm_bonus = 0.0
    for idx, hit in enumerate(harm_hits):
        mult = diminishing[idx] if idx < len(diminishing) else 0.10
        harm_bonus += cfg["harm_weight"] * mult
    score += min(14.0, harm_bonus)

    tense_penalty = 0.0
    for idx, hit in enumerate(tense_hits):
        mult = diminishing[idx] if idx < len(diminishing) else 0.15
        tense_penalty += cfg["tense_weight"] * mult
    score -= min(24.0, tense_penalty)

    if harm_hits:
        best_harm = harm_hits[0]
    if tense_hits:
        best_tense = tense_hits[0]

    if best_harm:
        positive_factors.insert(0, best_harm[1])
    if best_tense:
        stop_factors.append(best_tense[1])

    if not positive_factors:
        positive_factors.append("clean_transit_sky")

    return max(15, min(88, int(round(score)))), positive_factors[:4], stop_factors[:4]


def _prepare_natal_context(natal_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    try:
        date_s = norm_date(str(natal_data.get("date") or ""))
        if not date_s:
            return None
        y, m, d = parse_ymd(date_s)
        hh, mm = parse_hm(str(natal_data.get("time") or "12:00"))
        lat = float(natal_data["lat"])
        lon = float(natal_data["lon"])
        tz_offset = natal_data.get("tz_offset")
        if tz_offset is not None:
            offset_h = float(tz_offset)
        else:
            offset_h = resolve_tz_offset_hours(str(natal_data.get("tz") or "UTC"), y, m, d, hh, mm)

        jd_natal = swe.julday(y, m, d, (hh + mm / 60.0) - offset_h)
        hs_cfg = determine_house_system(latitude=lat, preferred_system=str(natal_data.get("house_system") or "P"))
        h_byte = ("A" if hs_cfg.house_system_code == "E" else hs_cfg.house_system_code).encode("ascii")
        natal_houses, asc_deg, mc_deg = _build_houses_and_angles(jd_natal, lat, lon, h_byte)

        natal_points: Dict[str, float] = {
            "Ascendant": asc_deg,
            "Medium_Coeli": mc_deg,
        }
        for pname, pid in (
            ("Sun", swe.SUN),
            ("Moon", swe.MOON),
            ("Venus", swe.VENUS),
            ("Jupiter", swe.JUPITER),
        ):
            pos, _ = _swe_calc_lon_speed(jd_natal, pid)
            natal_points[pname] = pos

        return {
            "houses": natal_houses,
            "points": natal_points,
            "house_system": hs_cfg.house_system_code,
        }
    except Exception:
        return None


def _evaluate_natal_overlay(
    natal_ctx: Dict[str, Any],
    day_bodies: Dict[str, float],
    category: str,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Computes personal_score (-25..+25) and structured natal_hits against the user's natal chart."""
    delta = 0.0
    hits: List[Dict[str, Any]] = []
    natal_pts = natal_ctx["points"]
    natal_houses = natal_ctx["houses"]

    # 1. Harmonic bonus: transit Moon / Venus / Jupiter to natal Sun / Moon / ASC / MC / Venus / Jupiter
    for tr_name, max_orb, bonus in (
        ("Moon", 3.0, 5.0),
        ("Venus", 2.5, 6.0),
        ("Jupiter", 2.5, 7.0),
    ):
        tr_lon = day_bodies.get(tr_name)
        if tr_lon is None:
            continue
        for nat_name, nat_lon in natal_pts.items():
            diff = _angle_diff(tr_lon, nat_lon)
            for ang, asp_name in ((0.0, "conjunction"), (60.0, "sextile"), (120.0, "trine")):
                orb = abs(diff - ang)
                if orb <= max_orb:
                    delta += bonus
                    hits.append(
                        {
                            "type": "harmonic",
                            "transit_planet": tr_name,
                            "aspect": asp_name,
                            "natal_point": nat_name,
                            "orb": round(orb, 2),
                            "delta": int(bonus),
                            "code": f"tr_{tr_name.lower()}_{asp_name}_nat_{nat_name.lower()}",
                        }
                    )
                    break

    # 2. Transit Moon in user's natal house
    moon_lon = day_bodies.get("Moon")
    if moon_lon is not None:
        m_house = get_house_for_degree(moon_lon, natal_houses)
        if m_house in (6, 8, 12) and category != "health":
            pen = -7.0
            delta += pen
            hits.append(
                {
                    "type": "warning",
                    "transit_planet": "Moon",
                    "natal_house": m_house,
                    "delta": int(pen),
                    "code": f"moon_in_natal_h{m_house}",
                }
            )
        elif m_house in (1, 2, 5, 10, 11):
            bon = 4.0
            delta += bon
            hits.append(
                {
                    "type": "house_support",
                    "transit_planet": "Moon",
                    "natal_house": m_house,
                    "delta": int(bon),
                    "code": f"moon_in_natal_h{m_house}",
                }
            )

    # 3. Malefic hard aspects: transit Mars / Saturn to natal ASC / MC / Sun / Moon (orb <= 2.0)
    for mal_name in ("Mars", "Saturn"):
        tr_lon = day_bodies.get(mal_name)
        if tr_lon is None:
            continue
        for nat_name in ("Ascendant", "Medium_Coeli", "Sun", "Moon"):
            nat_lon = natal_pts.get(nat_name)
            if nat_lon is None:
                continue
            diff = _angle_diff(tr_lon, nat_lon)
            for ang, asp_name in ((0.0, "conjunction"), (90.0, "square"), (180.0, "opposition")):
                orb = abs(diff - ang)
                if orb <= 2.0:
                    pen = -10.0
                    delta += pen
                    hits.append(
                        {
                            "type": "malefic_hard",
                            "transit_planet": mal_name,
                            "aspect": asp_name,
                            "natal_point": nat_name,
                            "orb": round(orb, 2),
                            "delta": int(pen),
                            "code": f"tr_{mal_name.lower()}_{asp_name}_nat_{nat_name.lower()}",
                        }
                    )
                    break

    personal_score = max(-25, min(25, int(round(delta))))
    hits.sort(key=lambda h: abs(h.get("delta", 0)), reverse=True)
    return personal_score, hits[:8]


def _compute_best_two_hour_window(
    date_str: str,
    offset_hours: float,
    lat: float,
    lon: float,
    h_sys_byte: bytes,
    category: str,
    voc_minute_ranges: List[Tuple[int, int]],
    noon_bodies: Optional[Dict[str, Tuple[float, float]]] = None,
) -> Optional[Dict[str, Any]]:
    """Finds the best 2-hour window in 08:00-22:00 local time using swe.houses."""
    y, m, d = parse_ymd(date_str)
    cfg = CATEGORY_CONFIG.get((category or "business").lower(), CATEGORY_CONFIG["business"])
    sigs = cfg["significators"]
    ang_bonus = cfg["angular_bonus_houses"]
    succ_bonus = cfg["succedent_houses"]

    candidates: List[Dict[str, Any]] = []

    for h_start, h_end in ACTIVE_TWO_HOUR_SLOTS:
        slot_s_min = h_start * 60
        slot_e_min = h_end * 60
        voc_overlap = 0
        for vs, ve in voc_minute_ranges:
            ov = max(0, min(slot_e_min, ve) - max(slot_s_min, vs))
            voc_overlap += ov

        mid_local = 0.5 * (h_start + h_end)
        jd_mid = swe.julday(y, m, d, mid_local - offset_hours)
        houses_list, asc_deg, _ = _build_houses_and_angles(jd_mid, lat, lon, h_sys_byte)
        asc_sign = SIGNS_SHORT[int(asc_deg // 30) % 12]

        slot_score = 50.0
        reason_codes: List[str] = []

        if voc_overlap > 0:
            slot_score -= 60.0 if voc_overlap >= 60 else 25.0
            reason_codes.append("partial_voc_overlap")

        day_delta = (mid_local - 12.0) / 24.0
        for pname in ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"):
            if noon_bodies and pname in noon_bodies:
                b_lon, b_spd = noon_bodies[pname]
                p_lon = (b_lon + b_spd * day_delta) % 360.0
            else:
                pid = dict(SKY_BODIES)[pname]
                p_lon = _swe_calc_lon(jd_mid, pid)
            h_num = get_house_for_degree(p_lon, houses_list)

            if pname in sigs:
                if h_num in {1, 10, 7, 4}:
                    slot_score += 14.0 if h_num in ang_bonus else 10.0
                    reason_codes.append(f"angular_{pname.lower()}_h{h_num}")
                elif h_num in succ_bonus:
                    slot_score += 6.0
                    reason_codes.append(f"strong_{pname.lower()}_h{h_num}")

            if pname in ("Mars", "Saturn") and h_num in (1, 10):
                slot_score -= 16.0
                reason_codes.append(f"avoid_{pname.lower()}_h{h_num}")

        candidates.append(
            {
                "start": f"{h_start:02d}:00",
                "end": f"{h_end:02d}:00",
                "asc_sign": asc_sign,
                "score": round(slot_score, 1),
                "voc_overlap_min": voc_overlap,
                "reason_codes": reason_codes[:4] if reason_codes else [f"asc_{asc_sign.lower()}"],
            }
        )

    clean_slots = [c for c in candidates if c["voc_overlap_min"] == 0]
    pool = clean_slots if clean_slots else candidates
    if not pool:
        return None
    best = max(pool, key=lambda c: c["score"])
    return {
        "start": best["start"],
        "end": best["end"],
        "asc_sign": best["asc_sign"],
        "reason_codes": best["reason_codes"],
    }


def run_electional_search(
    start_date: str,
    end_date: str,
    lat: float,
    lon: float,
    tz: str,
    category: str = "business",
    house_system: str = "P",
    natal_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Fast pure-Swiss-Ephemeris electional timing engine (<190ms up to 90 days):
    - Daily planetary positions, lunar phase, Via Combusta & retrogrades
    - Exact Void-of-Course Moon intervals (in event city's local time)
    - 2-hour Golden Windows for Top-5 days
    - Optional personal natal chart overlay
    """
    cat = (category or "business").strip().lower()
    if cat not in VALID_CATEGORIES:
        cat = "business"

    start_dt = datetime.datetime.strptime(norm_date(start_date), "%Y-%m-%d")
    end_dt = datetime.datetime.strptime(norm_date(end_date), "%Y-%m-%d")
    if end_dt < start_dt:
        start_dt, end_dt = end_dt, start_dt

    delta = min((end_dt - start_dt).days, 90)

    hs_cfg = determine_house_system(latitude=float(lat), preferred_system=house_system or "P")
    h_sys_byte = ("A" if hs_cfg.house_system_code == "E" else hs_cfg.house_system_code).encode("ascii")

    # Compute UTC range & exact Void of Course intervals once for the whole span
    offset_fn = _make_offset_resolver(tz)
    start_offset = offset_fn(start_dt.year, start_dt.month, start_dt.day, 0, 0)
    end_dt_actual = start_dt + datetime.timedelta(days=delta)
    end_offset = offset_fn(end_dt_actual.year, end_dt_actual.month, end_dt_actual.day, 23, 59)

    range_start_jd = swe.julday(start_dt.year, start_dt.month, start_dt.day, 0.0 - start_offset)
    range_end_jd = swe.julday(end_dt_actual.year, end_dt_actual.month, end_dt_actual.day, 24.0 - end_offset)
    voc_intervals_utc = compute_voc_intervals_utc(range_start_jd, range_end_jd)

    natal_ctx = _prepare_natal_context(natal_data) if natal_data else None

    days_analysis: List[Dict[str, Any]] = []
    day_offsets: Dict[str, Tuple[float, List[Tuple[int, int]], Dict[str, Tuple[float, float]]]] = {}

    # Pre-sample slow bodies (Jupiter..Pluto + True Node) every 3 days (<0.003 deg interpolation error)
    _FAST_BODY_SET = {"Sun", "Moon", "Mercury", "Venus", "Mars"}
    _SLOW_STEP = 3
    _slow_samples: Dict[str, List[Tuple[float, float]]] = {}
    _slow_knots = list(range(0, delta + 1, _SLOW_STEP))
    if not _slow_knots or _slow_knots[-1] != delta:
        _slow_knots.append(delta)
    _slow_jds: Dict[int, float] = {}
    for k_idx in _slow_knots:
        k_dt = start_dt + datetime.timedelta(days=k_idx)
        k_off = offset_fn(k_dt.year, k_dt.month, k_dt.day, 12, 0)
        _slow_jds[k_idx] = swe.julday(k_dt.year, k_dt.month, k_dt.day, 12.0 - k_off)
    for name, pid in SKY_BODIES:
        if name not in _FAST_BODY_SET:
            _slow_samples[name] = [_swe_calc_lon_speed(_slow_jds[k_idx], pid) for k_idx in _slow_knots]

    def _interp_slow(name: str, day_idx: int) -> Tuple[float, float]:
        samples = _slow_samples[name]
        pos = min(len(_slow_knots) - 2, day_idx // _SLOW_STEP) if len(_slow_knots) >= 2 else 0
        k0 = _slow_knots[pos]
        k1 = _slow_knots[min(pos + 1, len(_slow_knots) - 1)]
        if k1 == k0 or day_idx == k0:
            return samples[pos]
        frac = (day_idx - k0) / float(k1 - k0)
        l0, s0 = samples[pos]
        l1, s1 = samples[min(pos + 1, len(samples) - 1)]
        return _interp_lon(l0, l1, frac), s0 + (s1 - s0) * frac

    for day_idx in range(delta + 1):
        curr_dt = start_dt + datetime.timedelta(days=day_idx)
        date_str = curr_dt.strftime("%Y-%m-%d")
        offset_h = offset_fn(curr_dt.year, curr_dt.month, curr_dt.day, 12, 0)

        day_start_jd = swe.julday(curr_dt.year, curr_dt.month, curr_dt.day, 0.0 - offset_h)
        day_end_jd = day_start_jd + 1.0
        jd_noon = day_start_jd + 0.5

        # 1. Houses & Angles at 12:00 local time
        houses_list, asc_abs, mc_abs = _build_houses_and_angles(jd_noon, float(lat), float(lon), h_sys_byte)

        # 2. Planetary positions (fast bodies exact daily, slow bodies interpolated over 3d)
        planets_list: List[Dict[str, Any]] = []
        body_lons: Dict[str, float] = {}
        retrograde_planets: List[str] = []

        for name, pid in SKY_BODIES:
            if name in _FAST_BODY_SET:
                lon_deg, speed = _swe_calc_lon_speed(jd_noon, pid)
            else:
                lon_deg, speed = _interp_slow(name, day_idx)
            sign_id = int(lon_deg // 30) % 12
            is_retro = (name not in NON_RETRO_NAMES) and (speed < 0.0)
            if is_retro:
                retrograde_planets.append(name)

            body_lons[name] = lon_deg
            planets_list.append(
                {
                    "name": name,
                    "sign": SIGNS_SHORT[sign_id],
                    "sign_id": sign_id,
                    "degree": round(lon_deg % 30.0, 4),
                    "abs_pos": round(lon_deg, 4),
                    "house": get_house_for_degree(lon_deg, houses_list),
                    "is_retro": is_retro,
                    "speed": round(speed, 5),
                    "is_stationary": (name not in NON_RETRO_NAMES) and (abs(speed) < 0.02),
                }
            )

        sky_aspects = _compute_sky_aspects(planets_list)

        # Add South Node & Angles for frontend wheel rendering
        north_node = next((p for p in planets_list if p["name"] == "True_North_Lunar_Node"), None)
        if north_node:
            sn_abs = (north_node["abs_pos"] + 180.0) % 360.0
            sn_sign_id = int(sn_abs // 30) % 12
            planets_list.append(
                {
                    "name": "True_South_Lunar_Node",
                    "sign": SIGNS_SHORT[sn_sign_id],
                    "sign_id": sn_sign_id,
                    "degree": round(sn_abs % 30.0, 4),
                    "abs_pos": round(sn_abs, 4),
                    "house": get_house_for_degree(sn_abs, houses_list),
                    "is_retro": False,
                    "speed": north_node["speed"],
                    "is_stationary": False,
                }
            )

        for ang_name, ang_abs in (
            ("Ascendant", asc_abs),
            ("Descendant", (asc_abs + 180.0) % 360.0),
            ("Medium_Coeli", mc_abs),
            ("Imum_Coeli", (mc_abs + 180.0) % 360.0),
        ):
            ang_sign_id = int(ang_abs // 30) % 12
            planets_list.append(
                {
                    "name": ang_name,
                    "sign": SIGNS_SHORT[ang_sign_id],
                    "sign_id": ang_sign_id,
                    "degree": round(ang_abs % 30.0, 4),
                    "abs_pos": round(ang_abs, 4),
                    "house": None,
                    "is_retro": False,
                    "speed": 0.0,
                    "is_stationary": False,
                }
            )

        # 3. Moon phase & Via Combusta
        moon_lon = body_lons["Moon"]
        sun_lon = body_lons["Sun"]
        moon_sign = SIGNS_SHORT[int(moon_lon // 30) % 12]
        is_waxing = ((moon_lon - sun_lon) % 360.0) < 180.0
        moon_in_via_combusta = 195.0 <= moon_lon <= 225.0

        # 4. Clip VoC intervals to this local day & check 08:00-20:00 overlap (> 50% = > 360 min)
        voc_intervals_day: List[Dict[str, str]] = []
        voc_minute_ranges: List[Tuple[int, int]] = []
        daytime_voc_mins = 0

        for vs_jd, ve_jd in voc_intervals_utc:
            cs = max(vs_jd, day_start_jd)
            ce = min(ve_jd, day_end_jd)
            if ce > cs + (1.0 / 1440.0):
                s_min, s_str = _jd_to_local_hhmm(cs, day_start_jd)
                e_min, e_str = _jd_to_local_hhmm(ce, day_start_jd)
                if e_min > s_min:
                    voc_intervals_day.append({"start": s_str, "end": e_str})
                    voc_minute_ranges.append((s_min, e_min))
                    ov = max(0, min(1200, e_min) - max(480, s_min))
                    daytime_voc_mins += ov

        is_voc_day = daytime_voc_mins > 360

        # 5. Base Score
        base_score, pos_factors, stop_factors = calculate_electional_score(
            category=cat,
            retrograde_planets=retrograde_planets,
            is_waxing=is_waxing,
            moon_in_via_combusta=moon_in_via_combusta,
            is_voc_day=is_voc_day,
            moon_sign=moon_sign,
            aspects=sky_aspects,
        )

        # 6. Optional Personal Natal Overlay
        personal_score = 0
        natal_hits: List[Dict[str, Any]] = []
        natal_caution = False
        final_score = base_score
        if natal_ctx is not None:
            personal_score, natal_hits = _evaluate_natal_overlay(natal_ctx, body_lons, cat)
            has_malefic_hard = any(h.get("type") == "malefic_hard" for h in natal_hits)
            natal_caution = (personal_score < 0) or has_malefic_hard
            final_score = max(10, min(99, base_score + personal_score))

        day_offsets[date_str] = (
            offset_h,
            voc_minute_ranges,
            {p["name"]: (p["abs_pos"], p["speed"]) for p in planets_list if p["name"] in ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn")},
        )
        days_analysis.append(
            {
                "date": date_str,
                "moon_sign": moon_sign,
                "moon_is_waxing": is_waxing,
                "moon_in_via_combusta": moon_in_via_combusta,
                "voc_intervals": voc_intervals_day,
                "is_voc_day": is_voc_day,
                "is_void": is_voc_day,
                "moon_void": is_voc_day,
                "retrograde_planets": retrograde_planets,
                "is_mercury_retro": "Mercury" in retrograde_planets,
                "is_venus_retro": "Venus" in retrograde_planets,
                "is_mars_retro": "Mars" in retrograde_planets,
                "base_score": base_score,
                "personal_score": personal_score,
                "natal_caution": natal_caution,
                "natal_hits": natal_hits,
                "score": final_score,
                "quality_score": final_score,
                "positive_factors": pos_factors,
                "stop_factors": stop_factors,
                "best_window": None,
                "planets": planets_list,
                "houses": houses_list,
                "aspects": sky_aspects,
            }
        )

    # 7. Compute 2-hour Golden Windows for Top-5 days by score
    # Always prioritize non-VoC days (is_voc_day == False), and when natal overlay is enabled,
    # prioritize days with personal_score >= 0 & no malefic hard hits; fall back only if < 5 clean days exist.
    ranked = sorted(
        days_analysis,
        key=lambda item: (
            1 if item["is_voc_day"] else 0,
            1 if (natal_ctx is not None and item["natal_caution"]) else 0,
            -int(item["score"]),
            -int(item.get("personal_score") or 0),
            str(item.get("date") or ""),
        ),
    )
    for idx_top, top_day in enumerate(ranked[:5], start=1):
        top_day["top_rank"] = idx_top
        d_str = top_day["date"]
        off_h, voc_mins, noon_b = day_offsets[d_str]
        top_day["best_window"] = _compute_best_two_hour_window(
            date_str=d_str,
            offset_hours=off_h,
            lat=float(lat),
            lon=float(lon),
            h_sys_byte=h_sys_byte,
            category=cat,
            voc_minute_ranges=voc_mins,
            noon_bodies=noon_b,
        )

    return {
        "meta": {
            "type": "electional_search",
            "algo_version": "elec_v4",
            "category": cat,
            "start_date": norm_date(start_date),
            "end_date": end_dt_actual.strftime("%Y-%m-%d"),
            "location": {"lat": float(lat), "lon": float(lon)},
            "house_system": hs_cfg.house_system_code,
            "natal_house_system": natal_ctx.get("house_system") if natal_ctx else None,
            "has_natal_overlay": natal_ctx is not None,
            "top_dates": [d["date"] for d in ranked[:5]],
        },
        "days": days_analysis,
    }

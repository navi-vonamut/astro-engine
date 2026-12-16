import datetime
import os
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import swisseph as swe

from app.engine.analyzers.house_system_router import determine_house_system
from app.engine.calculators.progression_calc import (
    ALL_ASPECT_ANGLES,
    CORE_ANGLES,
    CORE_PLANETS,
    CORE_POINTS,
    MAJOR_ASPECT_ANGLES,
    MAJOR_ASPECTS,
    _AXIS_SCOPE_TAG,
    _MIRROR_ASPECT_PRIORITY,
    _MIRROR_AXIS_OF_POINT,
    _MIRROR_FAMILY,
    _build_swe_chart,
    _swe_body_lon_speed,
)
from app.engine.core.constants import SIGNS_SHORT, SWISSEPH_OBJECTS, TARGET_POINTS_BASE
from app.engine.core.models import BirthInput
from app.engine.core.utils import get_house_for_degree, get_utc_jd_from_input, norm_date, parse_ymd

if os.path.exists("/usr/share/swisseph"):
    swe.set_ephe_path("/usr/share/swisseph")

TRANSITS_ALGO_VERSION = "transits_v4"

PERSONAL_FAST_PLANETS = {"Sun", "Mercury", "Venus", "Mars"}
SOCIAL_PLANETS = {"Jupiter", "Saturn"}
OUTER_PLANETS = {"Uranus", "Neptune", "Pluto"}
RETRO_LOOP_PLANETS = {"Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"}

TRANSIT_CATEGORIES = {
    "daily": {"Moon"},
    "short_term": {"Sun", "Mercury", "Venus", "Mars"},
    "long_term": {"Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"},
}

SPHERE_ORDER = ("finance", "career", "education", "love", "family", "health")

_EXACT_SEARCH_HALF_WINDOW_DAYS: Dict[str, float] = {
    "Moon": 2.0,
    "Sun": 16.0,
    "Mercury": 20.0,
    "Venus": 20.0,
    "Mars": 28.0,
    "Jupiter": 60.0,
    "Saturn": 75.0,
    "Uranus": 90.0,
    "Neptune": 90.0,
    "Pluto": 90.0,
}

_GANTT_TRANSIT_PLANETS = ("Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto")

_HOUSE_SPHERES: Dict[int, Tuple[str, ...]] = {
    1: ("health", "career"),
    2: ("finance",),
    3: ("education",),
    4: ("family",),
    5: ("love", "family"),
    6: ("health", "career"),
    7: ("love", "career"),
    8: ("finance", "health"),
    9: ("education",),
    10: ("career",),
    11: ("career", "finance"),
    12: ("health",),
}

_PLANET_SPHERES: Dict[str, Tuple[str, ...]] = {
    "Sun": ("career", "health"),
    "Moon": ("family", "love", "health"),
    "Mercury": ("education", "career"),
    "Venus": ("love", "finance"),
    "Mars": ("career", "health"),
    "Jupiter": ("finance", "education", "career"),
    "Saturn": ("career", "family"),
    "Uranus": ("career", "education"),
    "Neptune": ("love", "health"),
    "Pluto": ("finance", "career"),
    "Ascendant": ("health", "career"),
    "Descendant": ("love",),
    "Medium_Coeli": ("career",),
    "Imum_Coeli": ("family",),
}


def get_transit_orb_limit(transit_planet: str, natal_point: str, aspect_name: str) -> Tuple[float, str]:
    """
    Returns (max_orb_degrees, tier) for natal vs transit contacts.
    tier == "major" strictly for Sun..Pluto to 10 planets + 4 core angles on 5 Ptolemaic aspects.
    """
    is_major = (
        aspect_name in MAJOR_ASPECTS
        and transit_planet in CORE_PLANETS
        and natal_point in CORE_POINTS
    )
    if not is_major:
        return 1.0, "minor"

    if transit_planet == "Moon":
        return 2.0, "major"
    if transit_planet in PERSONAL_FAST_PLANETS:
        return 1.5, "major"
    if transit_planet in SOCIAL_PLANETS:
        return 2.0, "major"
    return 1.5, "major"


def compute_transit_aspect_spheres(
    transit_planet: str,
    natal_point: str,
    transit_house: Optional[int] = None,
    natal_house: Optional[int] = None,
) -> List[str]:
    found: set[str] = set()
    for sp in _PLANET_SPHERES.get(transit_planet, ()):
        found.add(sp)
    for sp in _PLANET_SPHERES.get(natal_point, ()):
        found.add(sp)
    if transit_house and transit_house in _HOUSE_SPHERES:
        found.update(_HOUSE_SPHERES[transit_house])
    if natal_house and natal_house in _HOUSE_SPHERES:
        found.update(_HOUSE_SPHERES[natal_house])
    if not found:
        found.add("career")
    return [sp for sp in SPHERE_ORDER if sp in found]


def _angular_orb(pos_a: float, pos_b: float, aspect_angle: float) -> float:
    diff = abs(float(pos_a) - float(pos_b)) % 360.0
    if diff > 180.0:
        diff = 360.0 - diff
    return abs(diff - aspect_angle)


def _signed_circle_diff(a: float, b: float) -> float:
    d = (float(a) - float(b)) % 360.0
    return d - 360.0 if d > 180.0 else d


def _jd_to_ymd(jd: float) -> str:
    y, m, d, _ = swe.revjul(jd)
    return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"


def _fast_body_lon_speed(jd_utc: float, name: str) -> Tuple[float, float]:
    """Ultra-fast position/speed lookup: uses FLG_MOSEPH for Sun..Pluto (~0.0026ms/call)."""
    if name in CORE_PLANETS:
        pid = SWISSEPH_OBJECTS.get(name)
        if pid is not None:
            try:
                res, _ = swe.calc_ut(jd_utc, pid, swe.FLG_MOSEPH | swe.FLG_SPEED)
                return float(res[0]) % 360.0, float(res[3])
            except Exception:
                pass
    return _swe_body_lon_speed(jd_utc, name)


def _aspect_state_and_applying(
    t_name: str,
    t_pos: float,
    t_speed: float,
    n_pos: float,
    aspect_angle: float,
    jd_ref: float,
    orb_now: float,
    tier: str = "major",
) -> Tuple[str, bool, Optional[str]]:
    step = 0.02 if t_name == "Moon" else 0.05
    if t_name in CORE_PLANETS:
        pos_next, _ = _fast_body_lon_speed(jd_ref + step, t_name)
    else:
        pos_next = (t_pos + t_speed * step) % 360.0

    orb_next = _angular_orb(pos_next, n_pos, aspect_angle)
    is_applying = orb_next <= orb_now

    if orb_now < 0.08:
        state = "exact"
    elif t_speed < 0:
        state = "retrograde_applying" if is_applying else "retrograde_separating"
    else:
        state = "applying" if is_applying else "separating"

    exact_date = _find_nearest_exact_date(
        t_name=t_name,
        t_pos=t_pos,
        t_speed=t_speed,
        n_pos=n_pos,
        aspect_angle=aspect_angle,
        jd_ref=jd_ref,
        is_applying=is_applying,
        tier=tier,
    )
    return state, bool(is_applying), exact_date


def _find_nearest_exact_date(
    t_name: str,
    t_pos: float,
    t_speed: float,
    n_pos: float,
    aspect_angle: float,
    jd_ref: float,
    is_applying: bool,
    tier: str = "major",
) -> Optional[str]:
    if t_name not in SWISSEPH_OBJECTS and t_name not in (
        "Selena", "White_Moon", "Mean_North_Lunar_Node", "True_South_Lunar_Node", "Mean_South_Lunar_Node"
    ):
        return None

    half_win = _EXACT_SEARCH_HALF_WINDOW_DAYS.get(t_name, 30.0)

    target_a = (n_pos + aspect_angle) % 360.0
    target_b = (n_pos - aspect_angle) % 360.0
    err_a = _signed_circle_diff(target_a, t_pos)
    err_b = _signed_circle_diff(target_b, t_pos)
    signed_err = err_a if abs(err_a) <= abs(err_b) else err_b

    if abs(t_speed) > 0.003:
        center_dt = max(-half_win, min(half_win, signed_err / t_speed))
    else:
        center_dt = 0.0

    if is_applying and center_dt < -1.0:
        center_dt = min(half_win, abs(center_dt))
    elif (not is_applying) and center_dt > 1.0:
        center_dt = max(-half_win, -abs(center_dt))

    # Fast analytical date for minor/karmic points (avoids slow asteroid .se1 loops)
    if t_name not in CORE_PLANETS:
        return _jd_to_ymd(jd_ref + center_dt)

    # Fast 1-step secant/Newton for moving planets (~15-30 ms faster on 40+ aspects)
    if abs(t_speed) >= 0.02:
        jd_est = jd_ref + center_dt
        if abs(signed_err) >= 0.35:
            pos_e, spd_e = _fast_body_lon_speed(jd_est, t_name)
            ea = _signed_circle_diff(target_a, pos_e)
            eb = _signed_circle_diff(target_b, pos_e)
            se = ea if abs(ea) <= abs(eb) else eb
            if abs(spd_e) >= 0.005:
                jd_est += max(-half_win, min(half_win, se / spd_e))
        return _jd_to_ymd(jd_est)

    def eval_orb(jd: float) -> float:
        pos, _ = _fast_body_lon_speed(jd, t_name)
        return _angular_orb(pos, n_pos, aspect_angle)

    span = max(3.0, min(half_win * 0.45, 14.0))
    a = jd_ref + max(-half_win, center_dt - span)
    b = jd_ref + min(half_win, center_dt + span)
    invphi = 0.6180339887498949
    c = b - (b - a) * invphi
    d = a + (b - a) * invphi
    fc = eval_orb(c)
    fd = eval_orb(d)
    for _ in range(6):
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - (b - a) * invphi
            fc = eval_orb(c)
        else:
            a, c, fc = c, d, fd
            d = a + (b - a) * invphi
            fd = eval_orb(d)

    return _jd_to_ymd(0.5 * (a + b))


def _dedup_transit_aspects(raw_candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    buckets: Dict[Tuple[Any, ...], Tuple[Tuple[int, int, int, float], Dict[str, Any]]] = {}

    for item in raw_candidates:
        t_p = item["transit_planet"]
        n_p = item["natal_planet"]
        asp = item["aspect"]
        tier = item["tier"]
        ax1 = _MIRROR_AXIS_OF_POINT.get(t_p)
        ax2 = _MIRROR_AXIS_OF_POINT.get(n_p)

        if not ax1 and not ax2:
            key: Tuple[Any, ...] = ("PLAIN", t_p, n_p, asp)
        else:
            g1 = ax1 or t_p
            g2 = ax2 or n_p
            fam = _MIRROR_FAMILY.get(asp, asp)
            key = ("AXIS", g1, g2, fam)

        if ax2 == "AXIS_ASC_DSC":
            item["axis_scope"] = "ASC-DSC"
        elif ax2 == "AXIS_MC_IC":
            item["axis_scope"] = "MC-IC"
        elif ax2:
            item["axis_scope"] = _AXIS_SCOPE_TAG.get(ax2, "AXIS")
        elif ax1:
            item["axis_scope"] = _AXIS_SCOPE_TAG.get(ax1, "AXIS")
        else:
            item["axis_scope"] = None

        tier_rank = 0 if tier == "major" else 1
        asp_rank = _MIRROR_ASPECT_PRIORITY.get(asp, 99)
        ang_pref = 0 if n_p in ("Ascendant", "Medium_Coeli") else (1 if n_p in ("Descendant", "Imum_Coeli") else 2)
        score = (tier_rank, asp_rank, ang_pref, float(item.get("orb", 99.0)))

        existing = buckets.get(key)
        if existing is None or score < existing[0]:
            buckets[key] = (score, item)

    return [pair[1] for pair in buckets.values()]


def calculate_transits_fast(
    natal_inp: BirthInput,
    target_date: str,
    extra_house_grids: Optional[Dict[str, List[Dict[str, Any]]]] = None,
) -> Dict[str, Any]:
    """
    Pure Swiss Ephemeris daily/current transits calculator (< 25 ms cold).
    Separates core/major vs karmic_extra/minor, deduplicates mirror axes, computes exact_date & sphere_codes.
    """
    req_hs = str(getattr(natal_inp, "house_system", None) or "P")
    hs_cfg = determine_house_system(float(natal_inp.lat), req_hs)
    hsys_code = hs_cfg.house_system_code
    node_type = "mean" if str(getattr(natal_inp, "node_type", "true")).lower() == "mean" else "true"

    natal_jd_utc = get_utc_jd_from_input(natal_inp)
    natal_planets_list, natal_houses, _ = _build_swe_chart(
        natal_jd_utc, float(natal_inp.lat), float(natal_inp.lon), hsys_code, node_type
    )
    natal_planets_map = {p["name"]: p for p in natal_planets_list}

    y, m, d = parse_ymd(target_date)
    target_norm = f"{y:04d}-{m:02d}-{d:02d}"
    transit_inp = BirthInput(
        name="Transit",
        date=target_norm,
        time="12:00:00",
        tz=natal_inp.tz or "+00:00",
        lat=float(natal_inp.lat),
        lon=float(natal_inp.lon),
        house_system=hsys_code,
        node_type=node_type,
    )
    t_jd_utc = get_utc_jd_from_input(transit_inp)
    t_planets_list, _, _ = _build_swe_chart(
        t_jd_utc, float(natal_inp.lat), float(natal_inp.lon), hsys_code, node_type
    )

    y_jd_utc = t_jd_utc - 1.0
    transit_planets_enriched: List[Dict[str, Any]] = []
    events: List[Dict[str, Any]] = []

    for p_today in t_planets_list:
        p_name = p_today["name"]
        in_house_today = get_house_for_degree(p_today["abs_pos"], natal_houses)
        p_enriched = dict(p_today)
        p_enriched["in_natal_house"] = in_house_today
        transit_planets_enriched.append(p_enriched)

        if p_name in CORE_ANGLES or p_name in ("Vertex", "Fortune"):
            continue

        if p_name in CORE_PLANETS:
            y_lon, _ = _fast_body_lon_speed(y_jd_utc, p_name)
        else:
            # Slow/karmic points shift smoothly by daily speed (< 0.1 deg/day)
            y_lon = (float(p_today["abs_pos"]) - float(p_today.get("speed") or 0.0)) % 360.0

        y_sign_id = int(y_lon // 30) % 12
        y_sign = SIGNS_SHORT[y_sign_id]
        in_house_yesterday = get_house_for_degree(y_lon, natal_houses)

        if p_today.get("sign_id") != y_sign_id:
            events.append({
                "planet": p_name,
                "type": "sign_ingress",
                "from_sign": y_sign,
                "to_sign": p_today.get("sign"),
            })

        if in_house_today != in_house_yesterday:
            events.append({
                "planet": p_name,
                "type": "natal_house_ingress",
                "from_house": in_house_yesterday,
                "to_house": in_house_today,
            })

        if extra_house_grids:
            for grid_name, grid_houses in extra_house_grids.items():
                if not grid_houses:
                    continue
                gh_today = get_house_for_degree(p_today["abs_pos"], grid_houses)
                gh_yest = get_house_for_degree(y_lon, grid_houses)
                if gh_today != gh_yest:
                    events.append({
                        "planet": p_name,
                        "type": f"{grid_name}_house_ingress",
                        "grid": grid_name,
                        "from_house": gh_yest,
                        "to_house": gh_today,
                    })

    # Compute transit-to-natal aspects directly with clean transit orbs
    raw_candidates: List[Dict[str, Any]] = []
    for t_p in transit_planets_enriched:
        t_name = t_p["name"]
        if t_name in CORE_ANGLES or t_name in ("Vertex", "Fortune"):
            continue
        t_pos = float(t_p["abs_pos"])
        t_speed = float(t_p.get("speed") or 0.0)
        t_house = t_p.get("in_natal_house")

        for n_name, n_p in natal_planets_map.items():
            n_pos = float(n_p["abs_pos"])
            n_house = n_p.get("house")

            for asp_name, angle in ALL_ASPECT_ANGLES.items():
                max_orb, tier = get_transit_orb_limit(t_name, n_name, asp_name)
                orb = _angular_orb(t_pos, n_pos, angle)
                if orb <= max_orb:
                    raw_candidates.append({
                        "transit_planet": t_name,
                        "natal_planet": n_name,
                        "aspect": asp_name,
                        "angle": angle,
                        "orb": round(orb, 2),
                        "tier": tier,
                        "is_major": tier == "major",
                        "transit_layer": t_p.get("layer", "core"),
                        "natal_layer": n_p.get("layer", "core"),
                        "transit_house": t_house,
                        "natal_house": n_house,
                        "t_pos": t_pos,
                        "t_speed": t_speed,
                        "n_pos": n_pos,
                    })

    deduped = _dedup_transit_aspects(raw_candidates)
    deduped.sort(key=lambda x: (0 if x["tier"] == "major" else 1, x["orb"]))

    transits_categorized: Dict[str, List[Dict[str, Any]]] = {
        "daily": [],
        "short_term": [],
        "long_term": [],
        "points": [],
    }
    flat_aspects: List[Dict[str, Any]] = []

    for item in deduped:
        t_name = item["transit_planet"]
        n_name = item["natal_planet"]
        asp_name = item["aspect"]
        orb = item["orb"]

        state, is_applying, exact_date = _aspect_state_and_applying(
            t_name=t_name,
            t_pos=item["t_pos"],
            t_speed=item["t_speed"],
            n_pos=item["n_pos"],
            aspect_angle=item["angle"],
            jd_ref=t_jd_utc,
            orb_now=orb,
            tier=item["tier"],
        )
        sphere_codes = compute_transit_aspect_spheres(
            t_name, n_name, item["transit_house"], item["natal_house"]
        )

        clean_item = {
            "transit_planet": t_name,
            "natal_planet": n_name,
            "aspect": asp_name,
            "orb": orb,
            "tier": item["tier"],
            "is_major": item["is_major"],
            "axis_scope": item.get("axis_scope"),
            "state": state,
            "is_applying": is_applying,
            "exact_date": exact_date,
            "transit_house": item["transit_house"],
            "natal_house": item["natal_house"],
            "sphere_codes": sphere_codes,
        }

        if t_name in TRANSIT_CATEGORIES["daily"]:
            cat = "daily"
        elif t_name in TRANSIT_CATEGORIES["short_term"]:
            cat = "short_term"
        elif t_name in TRANSIT_CATEGORIES["long_term"]:
            cat = "long_term"
        else:
            cat = "points"

        transits_categorized[cat].append(clean_item)
        flat_aspects.append(clean_item)

    moon_p = next((p for p in transit_planets_enriched if p["name"] == "Moon"), None)
    sun_p = next((p for p in transit_planets_enriched if p["name"] == "Sun"), None)
    moon_phase_angle = ((moon_p["abs_pos"] - sun_p["abs_pos"]) % 360.0) if (moon_p and sun_p) else 0.0

    natal_lite = {
        "meta": {
            "type": "natal_lite",
            "date": norm_date(natal_inp.date),
            "time": natal_inp.time,
            "lat": float(natal_inp.lat),
            "lon": float(natal_inp.lon),
            "house_system": hsys_code,
        },
        "house_system_code": hsys_code,
        "house_system_used": hs_cfg.system_name,
        "is_system_auto_switched": hs_cfg.is_auto_switched,
        "house_system_reason": hs_cfg.reason,
        "planets": natal_planets_list,
        "houses": natal_houses,
    }

    return {
        "meta": {
            "type": "transits",
            "algo_version": TRANSITS_ALGO_VERSION,
            "date": target_norm,
            "target": natal_inp.name,
            "house_system": hsys_code,
            "house_system_code": hsys_code,
            "is_system_auto_switched": hs_cfg.is_auto_switched,
        },
        "moon_sign": moon_p.get("sign", "") if moon_p else "",
        "moon_natal_house": moon_p.get("in_natal_house") if moon_p else None,
        "moon_phase_angle": round(moon_phase_angle, 2),
        "transit_planets": transit_planets_enriched,
        "transits": transits_categorized,
        "aspects": flat_aspects,
        "events": events,
        "natal_chart": natal_lite,
    }


_EPHEMERIS_SKY_CACHE: Dict[Tuple[str, str, int, str], List[Dict[str, Any]]] = {}


def calculate_graphical_ephemeris_fast(
    natal_inp: BirthInput,
    start_date: str,
    end_date: str,
    step_days: int = 5,
) -> Dict[str, Any]:
    """Pure Swiss Ephemeris graphical ephemeris (< 70 ms cold, < 5 ms warm)."""
    req_hs = str(getattr(natal_inp, "house_system", None) or "P")
    hs_cfg = determine_house_system(float(natal_inp.lat), req_hs)
    node_type = "mean" if str(getattr(natal_inp, "node_type", "true")).lower() == "mean" else "true"

    natal_jd_utc = get_utc_jd_from_input(natal_inp)
    natal_planets_list, _, _ = _build_swe_chart(
        natal_jd_utc, float(natal_inp.lat), float(natal_inp.lon), hs_cfg.house_system_code, node_type
    )
    natal_planets = [{"name": p["name"], "abs_pos": p["abs_pos"]} for p in natal_planets_list]

    start_s = norm_date(start_date)[:10]
    end_s = norm_date(end_date)[:10]
    safe_step = max(1, int(step_days or 5))
    cache_key = (start_s, end_s, safe_step, node_type)
    ephemeris_data = _EPHEMERIS_SKY_CACHE.get(cache_key)

    if ephemeris_data is None:
        start_dt = datetime.datetime.strptime(start_s, "%Y-%m-%d")
        end_dt = datetime.datetime.strptime(end_s, "%Y-%m-%d")
        total_days = max(1, (end_dt - start_dt).days + 1)
        node_key = "True_North_Lunar_Node" if node_type == "true" else "Mean_North_Lunar_Node"
        track_names = [label for _, label in TARGET_POINTS_BASE] + [node_key]

        step_indices = list(range(0, total_days, safe_step))
        jd0 = swe.julday(start_dt.year, start_dt.month, start_dt.day, 12.0)

        # Interpolate non-core slow points (Chiron, Ceres..Vesta, Lilith, Selena) from 15-day knots
        series_by_name: Dict[str, np.ndarray] = {}
        for p_name in track_names:
            if p_name in CORE_PLANETS:
                arr = np.empty(len(step_indices), dtype=np.float64)
                for idx, d_off in enumerate(step_indices):
                    arr[idx], _ = _fast_body_lon_speed(jd0 + float(d_off), p_name)
                series_by_name[p_name] = arr
            else:
                k_days = np.arange(0.0, float(total_days), 15.0)
                if k_days[-1] < float(total_days - 1):
                    k_days = np.append(k_days, float(total_days - 1))
                k_lons = np.array([_swe_body_lon_speed(jd0 + float(kd), p_name)[0] for kd in k_days], dtype=np.float64)
                k_unwrapped = np.rad2deg(np.unwrap(np.deg2rad(k_lons)))
                series_by_name[p_name] = np.mod(np.interp(np.array(step_indices, dtype=np.float64), k_days, k_unwrapped), 360.0)

        ephemeris_data = []
        for idx, d_off in enumerate(step_indices):
            dt_cur = start_dt + datetime.timedelta(days=d_off)
            day_data: Dict[str, Any] = {"date": dt_cur.strftime("%Y-%m-%d")}
            for p_name in track_names:
                day_data[p_name] = round(float(series_by_name[p_name][idx]), 4)
            ephemeris_data.append(day_data)

        if len(_EPHEMERIS_SKY_CACHE) > 24:
            _EPHEMERIS_SKY_CACHE.clear()
        _EPHEMERIS_SKY_CACHE[cache_key] = ephemeris_data

    return {
        "meta": {
            "type": "ephemeris",
            "algo_version": TRANSITS_ALGO_VERSION,
            "start": start_date,
            "end": end_date,
            "step": safe_step,
        },
        "natal_planets": natal_planets,
        "ephemeris": ephemeris_data,
    }


_FAST_SKY_GRID_CACHE: Dict[Tuple[int, Tuple[str, ...]], Tuple[Dict[str, np.ndarray], Dict[str, np.ndarray]]] = {}


def _build_hermite_year_sky(
    year: int,
    transit_keys: Tuple[str, ...],
    total_days: int,
    jd_jan1: float,
) -> Tuple[Dict[str, np.ndarray], Dict[str, np.ndarray]]:
    """
    Computes daily (lon, is_retro) for all planets of a given year using sparse Swiss Ephemeris samples
    + cubic Hermite interpolation (< 0.002 deg error even for fast Mercury, ~40-60 ms uncached, < 0.01 ms cached).
    """
    cache_key = (year, transit_keys)
    cached = _FAST_SKY_GRID_CACHE.get(cache_key)
    if cached is not None:
        return cached

    sky_lons: Dict[str, np.ndarray] = {}
    sky_retro: Dict[str, np.ndarray] = {}
    day_grid = np.arange(total_days, dtype=np.float64)

    for t_name in transit_keys:
        if t_name in ("Sun", "Mercury", "Venus", "Mars"):
            step = 4.0
        elif t_name in ("Jupiter", "Saturn"):
            step = 10.0
        elif t_name in ("Uranus", "Neptune", "Pluto"):
            step = 15.0
        else:
            step = 6.0

        knots = np.arange(0.0, float(total_days - 1) + step, step)
        if knots[-1] > float(total_days - 1):
            knots[-1] = float(total_days - 1)
        if knots[-1] == knots[-2] if len(knots) > 1 else False:
            knots = knots[:-1]

        k_lons = np.empty(len(knots), dtype=np.float64)
        k_spds = np.empty(len(knots), dtype=np.float64)
        for idx, k_day in enumerate(knots):
            lon, spd = _fast_body_lon_speed(jd_jan1 + float(k_day), t_name)
            k_lons[idx] = lon
            k_spds[idx] = spd

        # Unwrap circular degrees before Hermite interpolation
        k_unwrapped = np.rad2deg(np.unwrap(np.deg2rad(k_lons)))

        # Piecewise cubic Hermite interpolation on each segment [k_i, k_{i+1}]
        seg_idx = np.clip(np.searchsorted(knots, day_grid, side="right") - 1, 0, len(knots) - 2)
        t0 = knots[seg_idx]
        t1 = knots[seg_idx + 1]
        h = np.maximum(t1 - t0, 1e-6)
        u = (day_grid - t0) / h
        u2 = u * u
        u3 = u2 * u
        h00 = 2.0 * u3 - 3.0 * u2 + 1.0
        h10 = u3 - 2.0 * u2 + u
        h01 = -2.0 * u3 + 3.0 * u2
        h11 = u3 - u2

        interp_unwrapped = (
            h00 * k_unwrapped[seg_idx]
            + h10 * h * k_spds[seg_idx]
            + h01 * k_unwrapped[seg_idx + 1]
            + h11 * h * k_spds[seg_idx + 1]
        )
        interp_spd = np.interp(day_grid, knots, k_spds)
        sky_lons[t_name] = np.mod(interp_unwrapped, 360.0)
        sky_retro[t_name] = interp_spd < 0.0

    if len(_FAST_SKY_GRID_CACHE) > 24:
        _FAST_SKY_GRID_CACHE.clear()
    _FAST_SKY_GRID_CACHE[cache_key] = (sky_lons, sky_retro)
    return sky_lons, sky_retro


def _refine_gantt_exact_from_curve(
    seg: List[Dict[str, Any]],
    idx: int,
    year: int,
    start_date: datetime.date,
) -> str:
    """Zero-ephemeris parabolic sub-day peak refinement using adjacent daily orbs."""
    d_idx = seg[idx]["day_idx"]
    if 0 < idx < len(seg) - 1:
        y1 = seg[idx - 1]["orb"]
        y2 = seg[idx]["orb"]
        y3 = seg[idx + 1]["orb"]
        denom = y1 - 2.0 * y2 + y3
        if denom > 1e-6:
            offset = max(-0.5, min(0.5, 0.5 * (y1 - y3) / denom))
            d_idx_f = int(round(d_idx + offset))
            dt_res = start_date + datetime.timedelta(days=d_idx_f)
            if dt_res.year == year:
                return dt_res.strftime("%Y-%m-%d")
    return seg[idx]["date"]


def _find_segment_local_minima(
    seg: List[Dict[str, Any]],
    year: int,
    start_date: datetime.date,
) -> List[Dict[str, Any]]:
    n = len(seg)
    if n == 0:
        return []
    if n <= 2:
        best_idx = 0 if (n == 1 or seg[0]["orb"] <= seg[1]["orb"]) else 1
        entry = seg[best_idx]
        return [{
            "date": entry["date"],
            "orb": entry["orb"],
            "day_idx": entry["day_idx"],
            "is_retro": entry["is_retro"],
        }]

    cand_indices: List[int] = []
    for i in range(n):
        prev_o = seg[i - 1]["orb"] if i > 0 else seg[i]["orb"] + 1.0
        next_o = seg[i + 1]["orb"] if i < n - 1 else seg[i]["orb"] + 1.0
        cur_o = seg[i]["orb"]
        is_edge = i == 0 or i == n - 1
        if cur_o <= prev_o and cur_o <= next_o:
            if not is_edge or cur_o <= 0.04:
                cand_indices.append(i)

    if not cand_indices:
        best_i = min(range(n), key=lambda k: seg[k]["orb"])
        cand_indices = [best_i]

    merged: List[int] = []
    for idx in cand_indices:
        if not merged:
            merged.append(idx)
            continue
        prev_idx = merged[-1]
        gap = seg[idx]["day_idx"] - seg[prev_idx]["day_idx"]
        same_dir = seg[idx]["is_retro"] == seg[prev_idx]["is_retro"]
        if gap < 6 and same_dir:
            if seg[idx]["orb"] < seg[prev_idx]["orb"]:
                merged[-1] = idx
        else:
            merged.append(idx)

    out: List[Dict[str, Any]] = []
    for idx in merged:
        entry = seg[idx]
        out.append({
            "date": _refine_gantt_exact_from_curve(seg, idx, year, start_date),
            "orb": entry["orb"],
            "day_idx": entry["day_idx"],
            "is_retro": entry["is_retro"],
        })
    return out


def calculate_annual_gantt_fast(
    natal_inp: BirthInput,
    year: int,
    include_minor: bool = False,
) -> Dict[str, Any]:
    """
    NumPy-vectorized + Hermite-interpolated annual Gantt transits (< 65 ms uncached year, < 10 ms warm year).
    Default include_minor=False produces ~80-160 major waves (Sun..Pluto -> 10 planets + 4 axes deduplicated)
    with exact_dates[] and 3-hit retrograde loop detection.
    """
    req_hs = str(getattr(natal_inp, "house_system", None) or "P")
    hs_cfg = determine_house_system(float(natal_inp.lat), req_hs)
    node_type = "mean" if str(getattr(natal_inp, "node_type", "true")).lower() == "mean" else "true"

    natal_jd_utc = get_utc_jd_from_input(natal_inp)
    natal_planets_list, natal_houses, _ = _build_swe_chart(
        natal_jd_utc, float(natal_inp.lat), float(natal_inp.lon), hs_cfg.house_system_code, node_type
    )

    if include_minor:
        natal_targets = natal_planets_list
        node_key = "True_North_Lunar_Node" if node_type == "true" else "Mean_North_Lunar_Node"
        transit_keys = tuple(list(_GANTT_TRANSIT_PLANETS) + [node_key, "Mean_Lilith", "Selena", "Chiron"])
    else:
        natal_targets = [p for p in natal_planets_list if p["name"] in CORE_POINTS]
        transit_keys = tuple(_GANTT_TRANSIT_PLANETS)

    natal_map = {p["name"]: p for p in natal_targets}

    if include_minor:
        aspect_defs = {
            "Conjunction": {"angle": 0.0, "orb": 2.0, "category": "major", "type": "conjunction"},
            "Opposition": {"angle": 180.0, "orb": 2.0, "category": "major", "type": "tense"},
            "Square": {"angle": 90.0, "orb": 1.5, "category": "major", "type": "tense"},
            "Trine": {"angle": 120.0, "orb": 1.5, "category": "major", "type": "harmonious"},
            "Sextile": {"angle": 60.0, "orb": 1.5, "category": "major", "type": "harmonious"},
            "Quincunx": {"angle": 150.0, "orb": 1.0, "category": "minor", "type": "tense"},
            "Semisquare": {"angle": 45.0, "orb": 1.0, "category": "minor", "type": "tense"},
            "Sesquiquadrate": {"angle": 135.0, "orb": 1.0, "category": "minor", "type": "tense"},
            "Semisextile": {"angle": 30.0, "orb": 1.0, "category": "minor", "type": "harmonious"},
            "Quintile": {"angle": 72.0, "orb": 1.0, "category": "minor", "type": "harmonious"},
            "Biquintile": {"angle": 144.0, "orb": 1.0, "category": "minor", "type": "harmonious"},
        }
    else:
        aspect_defs = {
            "Conjunction": {"angle": 0.0, "orb": 2.0, "category": "major", "type": "conjunction"},
            "Opposition": {"angle": 180.0, "orb": 2.0, "category": "major", "type": "tense"},
            "Square": {"angle": 90.0, "orb": 1.5, "category": "major", "type": "tense"},
            "Trine": {"angle": 120.0, "orb": 1.5, "category": "major", "type": "harmonious"},
            "Sextile": {"angle": 60.0, "orb": 1.5, "category": "major", "type": "harmonious"},
        }

    start_date = datetime.date(year, 1, 1)
    end_date = datetime.date(year, 12, 31)
    total_days = (end_date - start_date).days + 1
    jd_jan1 = swe.julday(year, 1, 1, 12.0)

    day_strs = [(start_date + datetime.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(total_days)]
    sky_lons, sky_retro = _build_hermite_year_sky(year, transit_keys, total_days, jd_jan1)

    natal_names_ordered = [p["name"] for p in natal_targets]
    natal_lons_arr = np.array([float(natal_map[n]["abs_pos"]) for n in natal_names_ordered], dtype=np.float64)
    asp_names_ordered = list(aspect_defs.keys())
    asp_angles_arr = np.array([aspect_defs[a]["angle"] for a in asp_names_ordered], dtype=np.float64)

    aspect_daily_records: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}

    for t_name in transit_keys:
        t_arr = sky_lons[t_name]
        t_ret = sky_retro[t_name]
        diff = np.abs(t_arr[:, None] - natal_lons_arr[None, :])
        diff = np.where(diff > 180.0, 360.0 - diff, diff)

        for a_idx, asp_name in enumerate(asp_names_ordered):
            asp_info = aspect_defs[asp_name]
            max_orb = asp_info["orb"]
            if (not include_minor) and t_name in ("Sun", "Mercury", "Venus"):
                # Keep annual Gantt centered on significant waves (~80-160/yr): fast planets show Conjunction/Opposition
                if asp_name not in ("Conjunction", "Opposition"):
                    continue
                max_orb = 0.75

            orbs = np.abs(diff - asp_angles_arr[a_idx])
            hit_mask = orbs <= max_orb
            if not np.any(hit_mask):
                continue

            for n_idx, n_name in enumerate(natal_names_ordered):
                d_indices = np.flatnonzero(hit_mask[:, n_idx])
                if d_indices.size == 0:
                    continue
                col_orbs = orbs[d_indices, n_idx]
                aspect_daily_records[(t_name, n_name, asp_name)] = [
                    {
                        "day_idx": int(d_i),
                        "date": day_strs[int(d_i)],
                        "orb": round(float(o_v), 3),
                        "is_retro": bool(t_ret[int(d_i)]),
                        "lon": float(t_arr[int(d_i)]),
                    }
                    for d_i, o_v in zip(d_indices, col_orbs)
                ]

    deduped_keys_map: Dict[Tuple[Any, ...], Tuple[Tuple[int, int, float], Tuple[str, str, str]]] = {}
    for key_tuple, recs in aspect_daily_records.items():
        t_name, n_name, asp_name = key_tuple
        ax2 = _MIRROR_AXIS_OF_POINT.get(n_name)
        if not ax2:
            bucket_key: Tuple[Any, ...] = ("PLAIN", t_name, n_name, asp_name)
        else:
            bucket_key = ("AXIS", t_name, ax2, _MIRROR_FAMILY.get(asp_name, asp_name))
        min_orb = min(r["orb"] for r in recs)
        asp_rank = _MIRROR_ASPECT_PRIORITY.get(asp_name, 99)
        ang_pref = 0 if n_name in ("Ascendant", "Medium_Coeli") else (1 if n_name in ("Descendant", "Imum_Coeli") else 2)
        score = (asp_rank, ang_pref, min_orb)
        existing = deduped_keys_map.get(bucket_key)
        if existing is None or score < existing[0]:
            deduped_keys_map[bucket_key] = (score, key_tuple)

    selected_keys = [pair[1] for pair in deduped_keys_map.values()]

    gantt_items: List[Dict[str, Any]] = []
    item_id_counter = 1

    for key_tuple in selected_keys:
        t_name, n_name, asp_name = key_tuple
        days_data = aspect_daily_records[key_tuple]
        asp_info = aspect_defs[asp_name]
        n_p = natal_map[n_name]
        n_house = n_p.get("house")

        segments: List[List[Dict[str, Any]]] = []
        curr_seg = [days_data[0]]
        for i in range(1, len(days_data)):
            if (days_data[i]["day_idx"] - days_data[i - 1]["day_idx"]) <= 3:
                curr_seg.append(days_data[i])
            else:
                segments.append(curr_seg)
                curr_seg = [days_data[i]]
        if curr_seg:
            segments.append(curr_seg)

        seg_minima_list: List[List[Dict[str, Any]]] = [
            _find_segment_local_minima(seg, year, start_date)
            for seg in segments
        ]

        loop_groups: List[List[int]] = [[0]]
        t_ret_arr = sky_retro[t_name]
        for seg_idx in range(1, len(segments)):
            prev_seg = segments[seg_idx - 1]
            curr_seg_d = segments[seg_idx]
            prev_end_idx = prev_seg[-1]["day_idx"]
            curr_start_idx = curr_seg_d[0]["day_idx"]
            gap_days = curr_start_idx - prev_end_idx
            has_retro_between = (
                t_name in RETRO_LOOP_PLANETS
                and gap_days <= 165
                and bool(np.any(t_ret_arr[prev_end_idx : min(total_days, curr_start_idx + 1)]))
            )
            if has_retro_between:
                loop_groups[-1].append(seg_idx)
            else:
                loop_groups.append([seg_idx])

        ax2 = _MIRROR_AXIS_OF_POINT.get(n_name)
        axis_scope = (
            "ASC-DSC" if ax2 == "AXIS_ASC_DSC" else ("MC-IC" if ax2 == "AXIS_MC_IC" else _AXIS_SCOPE_TAG.get(ax2 or "", None))
        )

        for grp_indices in loop_groups:
            loop_exact_entries: List[Dict[str, Any]] = []
            for s_idx in grp_indices:
                loop_exact_entries.extend(seg_minima_list[s_idx])
            seen_d: set[str] = set()
            loop_exact_dates: List[str] = []
            for entry in sorted(loop_exact_entries, key=lambda x: (x["day_idx"], x["date"])):
                if entry["date"] not in seen_d:
                    seen_d.add(entry["date"])
                    loop_exact_dates.append(entry["date"])

            total_passes = max(1, len(loop_exact_dates))
            grp_start_idx = segments[grp_indices[0]][0]["day_idx"]
            grp_end_idx = segments[grp_indices[-1]][-1]["day_idx"]
            grp_has_retro = bool(np.any(t_ret_arr[grp_start_idx : grp_end_idx + 1]))
            is_retro_loop = bool((t_name in RETRO_LOOP_PLANETS) and (total_passes >= 2) and grp_has_retro)

            running_pass = 1
            for s_idx in grp_indices:
                seg = segments[s_idx]
                seg_minima = seg_minima_list[s_idx]
                seg_exact_dates = [m["date"] for m in seg_minima]
                start_d = seg[0]["date"]
                end_d = seg[-1]["date"]
                peak_entry = min(seg, key=lambda x: x["orb"])
                best_seg_min = min(seg_minima, key=lambda x: x["orb"]) if seg_minima else None
                peak_d = best_seg_min["date"] if best_seg_min else peak_entry["date"]
                min_orb = round(float(peak_entry["orb"]), 2)
                house = get_house_for_degree(peak_entry["lon"], natal_houses)
                any_retro = any(x["is_retro"] for x in seg)

                pass_num = running_pass
                running_pass += max(1, len(seg_exact_dates))

                gantt_items.append({
                    "id": f"gantt_{item_id_counter}",
                    "transit_planet": t_name,
                    "natal_planet": n_name,
                    "aspect": asp_name,
                    "aspect_category": asp_info["category"],
                    "aspect_type": asp_info["type"],
                    "axis_scope": axis_scope,
                    "start_date": start_d,
                    "peak_date": peak_d,
                    "end_date": end_d,
                    "min_orb": min_orb,
                    "house": house,
                    "natal_house": n_house,
                    "is_retro": any_retro,
                    "is_retrograde_loop": is_retro_loop,
                    "exact_dates": loop_exact_dates,
                    "seg_exact_dates": seg_exact_dates,
                    "pass_number": pass_num if is_retro_loop else 1,
                    "total_passes": total_passes if is_retro_loop else len(seg_exact_dates),
                    "sphere_codes": compute_transit_aspect_spheres(t_name, n_name, house, n_house),
                })
                item_id_counter += 1

    planet_weight = {
        "Pluto": 0, "Neptune": 1, "Uranus": 2, "Saturn": 3, "Jupiter": 4,
        "Mars": 5, "Venus": 6, "Mercury": 7, "Sun": 8,
    }
    gantt_items.sort(key=lambda x: (
        planet_weight.get(x["transit_planet"], 9),
        0 if x["is_retrograde_loop"] else 1,
        x["start_date"],
        x["min_orb"],
    ))

    return {
        "meta": {
            "type": "annual_gantt",
            "algo_version": TRANSITS_ALGO_VERSION,
            "year": year,
            "target": natal_inp.name,
            "house_system": hs_cfg.house_system_code,
            "include_minor": bool(include_minor),
        },
        "year": year,
        "items": gantt_items,
    }

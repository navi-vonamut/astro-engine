import datetime
import math
import os
from typing import Any, Dict, List, Optional, Tuple

import swisseph as swe

from app.engine.analyzers.house_system_router import determine_house_system
from app.engine.core.constants import SIGNS_SHORT, SWISSEPH_OBJECTS, TARGET_POINTS_BASE
from app.engine.core.models import BirthInput
from app.engine.core.utils import get_house_for_degree, get_utc_jd_from_input, norm_date

if os.path.exists("/usr/share/swisseph"):
    swe.set_ephe_path("/usr/share/swisseph")

TROPICAL_YEAR = 365.242199
PROGRESSIONS_ALGO_VERSION = "progressions_v4"

MAJOR_ASPECT_ANGLES: Dict[str, float] = {
    "Conjunction": 0.0,
    "Opposition": 180.0,
    "Trine": 120.0,
    "Square": 90.0,
    "Sextile": 60.0,
}

MINOR_ASPECT_ANGLES: Dict[str, float] = {
    "Quincunx": 150.0,
    "Sesquiquadrate": 135.0,
    "Semisquare": 45.0,
    "Semisextile": 30.0,
    "Quintile": 72.0,
    "Biquintile": 144.0,
}

ALL_ASPECT_ANGLES: Dict[str, float] = {**MAJOR_ASPECT_ANGLES, **MINOR_ASPECT_ANGLES}
MAJOR_ASPECTS = set(MAJOR_ASPECT_ANGLES.keys())

CORE_PLANETS = {
    "Sun", "Moon", "Mercury", "Venus", "Mars",
    "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto",
}
CORE_ANGLES = {"Ascendant", "Descendant", "Medium_Coeli", "Imum_Coeli"}
CORE_POINTS = CORE_PLANETS | CORE_ANGLES
MOVING_MAJOR_PROGRESSED = {"Moon", "Sun", "Mercury", "Venus", "Mars", "Ascendant", "Medium_Coeli"}
LUMINARY_PLANETS = {"Sun", "Moon"}
PERSONAL_PLANETS = {"Mercury", "Venus", "Mars"}
SLOW_PLANETS = {"Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"}

NON_RETRO_OBJECTS = {
    "Sun", "Moon",
    "True_North_Lunar_Node", "Mean_North_Lunar_Node",
    "True_South_Lunar_Node", "Mean_South_Lunar_Node",
    "Mean_Lilith", "Selena", "Vertex", "Fortune",
    "Ascendant", "Descendant", "Medium_Coeli", "Imum_Coeli",
}

AVG_PLANET_SPEED = {
    "Mercury": 1.38, "Venus": 1.20, "Mars": 0.52,
    "Jupiter": 0.083, "Saturn": 0.033, "Uranus": 0.0117,
    "Neptune": 0.006, "Pluto": 0.004, "Chiron": 0.02,
    "Ceres": 0.21, "Pallas": 0.21, "Juno": 0.22, "Vesta": 0.26,
}

OUTER_STATIONARY_LIMITS = {
    "Uranus": 0.004,
    "Neptune": 0.004,
    "Pluto": 0.0035,
}

SPHERE_ORDER = ("finance", "career", "education", "love", "family", "health")

INGRESS_BODIES = ("Moon", "Sun", "Mercury", "Venus", "Mars", "Ascendant", "Medium_Coeli")
STATION_BODIES = ("Mercury", "Venus", "Mars", "Jupiter", "Saturn")

_MIRROR_AXIS_OF_POINT: Dict[str, str] = {
    "Ascendant": "AXIS_ASC_DSC",
    "Descendant": "AXIS_ASC_DSC",
    "Medium_Coeli": "AXIS_MC_IC",
    "Imum_Coeli": "AXIS_MC_IC",
    "True_North_Lunar_Node": "AXIS_TRUE_NODES",
    "True_South_Lunar_Node": "AXIS_TRUE_NODES",
    "Mean_North_Lunar_Node": "AXIS_MEAN_NODES",
    "Mean_South_Lunar_Node": "AXIS_MEAN_NODES",
}

_AXIS_SCOPE_TAG: Dict[str, str] = {
    "AXIS_ASC_DSC": "ASC_DSC",
    "AXIS_MC_IC": "MC_IC",
    "AXIS_TRUE_NODES": "NODES",
    "AXIS_MEAN_NODES": "NODES",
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
    "True_North_Lunar_Node": 4,
    "True_South_Lunar_Node": 5,
    "Mean_North_Lunar_Node": 6,
    "Mean_South_Lunar_Node": 7,
}

LUNAR_PHASE_NAMES = (
    "new",
    "crescent",
    "first_quarter",
    "gibbous",
    "full",
    "disseminating",
    "last_quarter",
    "balsamic",
)

ASPECT_PRIORITY_BONUS = {
    "Conjunction": 42.0,
    "Opposition": 34.0,
    "Square": 30.0,
    "Trine": 22.0,
    "Sextile": 16.0,
}


def calculate_progressed_input(natal_inp: BirthInput, target_date: str) -> BirthInput:
    """
    Рассчитывает Вторичные Прогрессии (1 тропический год = 1 эфемеридный день).
    Сохранено для обратной совместимости внешних импортов.
    """
    natal_jd_utc = get_utc_jd_from_input(natal_inp)
    y_t, m_t, d_t = map(int, norm_date(target_date).split("-"))
    target_jd_utc = swe.julday(y_t, m_t, d_t, 12.0)
    age_in_years = (target_jd_utc - natal_jd_utc) / TROPICAL_YEAR
    progressed_jd_utc = natal_jd_utc + age_in_years

    y_p, m_p, d_p, h_decimal_utc = swe.revjul(progressed_jd_utc)
    dt_base = datetime.datetime(y_p, m_p, d_p) + datetime.timedelta(hours=h_decimal_utc)
    return BirthInput(
        name=f"Progressed for {target_date}",
        date=dt_base.strftime("%Y-%m-%d"),
        time=dt_base.strftime("%H:%M:%S"),
        tz="0.0",
        lat=natal_inp.lat,
        lon=natal_inp.lon,
        house_system=natal_inp.house_system,
        node_type=natal_inp.node_type,
    )


def _compute_is_stationary(display_name: str, speed: float) -> bool:
    if display_name in NON_RETRO_OBJECTS:
        return False
    abs_spd = abs(float(speed or 0.0))
    if display_name in OUTER_STATIONARY_LIMITS:
        return abs_spd < OUTER_STATIONARY_LIMITS[display_name]
    avg_spd = AVG_PLANET_SPEED.get(display_name)
    if avg_spd:
        return abs_spd <= (avg_spd * 0.08)
    return abs_spd < 0.01


def _signed_mod_diff(a: float, b: float) -> float:
    d = (a - b) % 360.0
    return d - 360.0 if d > 180.0 else d


def _jd_to_target_date(prog_jd: float, natal_jd_utc: float) -> Tuple[str, float]:
    age_years = prog_jd - natal_jd_utc
    target_jd = natal_jd_utc + age_years * TROPICAL_YEAR
    y, m, d, h_dec = swe.revjul(target_jd)
    hh = int(h_dec)
    mm = int((h_dec - hh) * 60)
    dt = datetime.datetime(y, m, d) + datetime.timedelta(hours=hh, minutes=mm)
    return dt.strftime("%Y-%m-%d"), round(age_years, 2)


def _target_date_to_prog_jd(target_date: str, natal_jd_utc: float) -> Tuple[float, float]:
    y_t, m_t, d_t = map(int, norm_date(target_date)[:10].split("-"))
    target_jd = swe.julday(y_t, m_t, d_t, 12.0)
    age_in_years = (target_jd - natal_jd_utc) / TROPICAL_YEAR
    return natal_jd_utc + age_in_years, age_in_years


def _swe_body_lon_speed(jd_utc: float, name: str) -> Tuple[float, float]:
    if name in ("Selena", "White_Moon"):
        T = (jd_utc - 2451545.0) / 36525.0
        lon = (242.2205555 + 5143.5418158 * T) % 360.0
        speed = 5143.5418158 / 36525.0
        return lon, speed
    pid = SWISSEPH_OBJECTS.get(name)
    if pid is None:
        return 0.0, 0.0
    try:
        res, _ = swe.calc_ut(jd_utc, pid, swe.FLG_SWIEPH | swe.FLG_SPEED)
        return float(res[0]) % 360.0, float(res[3])
    except Exception:
        return 0.0, 0.0


def _swe_sun_ra(jd_utc: float) -> float:
    res, _ = swe.calc_ut(jd_utc, swe.SUN, swe.FLG_SWIEPH | swe.FLG_EQUATORIAL)
    return float(res[0]) % 360.0


def _hsys_bytes(code: str) -> bytes:
    if code == "E":
        return b"A"
    if code in ("P", "R", "W"):
        return code.encode("ascii")
    return b"P"


def _build_houses_from_cusps(cusps: Tuple[float, ...], natal_houses_ref: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for i in range(12):
        abs_pos = float(cusps[i]) % 360.0
        sign_id = int(abs_pos // 30) % 12
        out.append(
            {
                "house": i + 1,
                "name": f"House_{i + 1}",
                "sign": SIGNS_SHORT[sign_id],
                "sign_id": sign_id,
                "degree": round(abs_pos % 30.0, 4),
                "abs_pos": round(abs_pos, 4),
            }
        )
    return out


def _build_swe_chart(
    jd_utc: float,
    lat: float,
    lon: float,
    hsys_code: str,
    node_type: str,
    armc_override: Optional[float] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], float]:
    h_bytes = _hsys_bytes(hsys_code)
    if armc_override is None:
        cusps, ascmc = swe.houses_ex(jd_utc, lat, lon, h_bytes)
        armc = float(ascmc[2]) % 360.0
    else:
        eps = float(swe.calc_ut(jd_utc, swe.ECL_NUT, 0)[0][0])
        cusps, ascmc = swe.houses_armc(armc_override % 360.0, lat, eps, h_bytes)
        armc = armc_override % 360.0

    houses_list = _build_houses_from_cusps(cusps)
    sun_speed_ra = 0.98564736
    try:
        _, sun_spd = _swe_body_lon_speed(jd_utc, "Sun")
        sun_speed_ra = sun_spd if sun_spd > 0.5 else 0.98564736
    except Exception:
        pass

    node_key = "True_North_Lunar_Node" if node_type == "true" else "Mean_North_Lunar_Node"
    node_pid = swe.TRUE_NODE if node_type == "true" else swe.MEAN_NODE
    south_key = "True_South_Lunar_Node" if node_type == "true" else "Mean_South_Lunar_Node"

    planets_list: List[Dict[str, Any]] = []
    sun_lon = 0.0
    moon_lon = 0.0

    for _, label in TARGET_POINTS_BASE:
        p_lon, p_spd = _swe_body_lon_speed(jd_utc, label)
        if label == "Sun":
            sun_lon = p_lon
        elif label == "Moon":
            moon_lon = p_lon
        sign_id = int(p_lon // 30) % 12
        is_retro = False if label in NON_RETRO_OBJECTS else (p_spd < 0)
        planets_list.append(
            {
                "name": label,
                "layer": "core" if label in CORE_POINTS else "karmic_extra",
                "sign": SIGNS_SHORT[sign_id],
                "sign_id": sign_id,
                "degree": round(p_lon % 30.0, 4),
                "abs_pos": round(p_lon, 4),
                "house": get_house_for_degree(p_lon, houses_list),
                "is_retro": is_retro,
                "speed": round(p_spd, 6),
                "is_stationary": _compute_is_stationary(label, p_spd),
            }
        )

    # North + South Lunar Node
    try:
        n_res, _ = swe.calc_ut(jd_utc, node_pid, swe.FLG_SWIEPH | swe.FLG_SPEED)
        n_lon = float(n_res[0]) % 360.0
        n_spd = float(n_res[3])
    except Exception:
        n_lon, n_spd = 0.0, -0.05
    n_sign = int(n_lon // 30) % 12
    s_lon = (n_lon + 180.0) % 360.0
    s_sign = int(s_lon // 30) % 12
    for nm, pos, sg, sp in (
        (node_key, n_lon, n_sign, n_spd),
        (south_key, s_lon, s_sign, n_spd),
    ):
        planets_list.append(
            {
                "name": nm,
                "layer": "karmic_extra",
                "sign": SIGNS_SHORT[sg],
                "sign_id": sg,
                "degree": round(pos % 30.0, 4),
                "abs_pos": round(pos, 4),
                "house": get_house_for_degree(pos, houses_list),
                "is_retro": False,
                "speed": round(sp, 6),
                "is_stationary": False,
            }
        )

    # Vertex
    v_lon = float(ascmc[3]) % 360.0
    v_sign = int(v_lon // 30) % 12
    planets_list.append(
        {
            "name": "Vertex",
            "layer": "karmic_extra",
            "sign": SIGNS_SHORT[v_sign],
            "sign_id": v_sign,
            "degree": round(v_lon % 30.0, 4),
            "abs_pos": round(v_lon, 4),
            "house": get_house_for_degree(v_lon, houses_list),
            "is_retro": False,
            "speed": 0.0,
            "is_stationary": False,
        }
    )

    # Fortune
    asc_lon = float(ascmc[0]) % 360.0
    mc_lon = float(ascmc[1]) % 360.0
    sun_house = get_house_for_degree(sun_lon, houses_list)
    is_day_chart = sun_house in (7, 8, 9, 10, 11, 12)
    f_lon = ((asc_lon + moon_lon - sun_lon) if is_day_chart else (asc_lon + sun_lon - moon_lon)) % 360.0
    f_sign = int(f_lon // 30) % 12
    planets_list.append(
        {
            "name": "Fortune",
            "layer": "karmic_extra",
            "sign": SIGNS_SHORT[f_sign],
            "sign_id": f_sign,
            "degree": round(f_lon % 30.0, 4),
            "abs_pos": round(f_lon, 4),
            "house": get_house_for_degree(f_lon, houses_list),
            "is_retro": False,
            "speed": 0.0,
            "is_stationary": False,
        }
    )

    # 4 Angles (Ascendant, Descendant, Medium_Coeli, Imum_Coeli)
    for ang_name, ang_lon in (
        ("Ascendant", asc_lon),
        ("Descendant", (asc_lon + 180.0) % 360.0),
        ("Medium_Coeli", mc_lon),
        ("Imum_Coeli", (mc_lon + 180.0) % 360.0),
    ):
        ang_sign = int(ang_lon // 30) % 12
        planets_list.append(
            {
                "name": ang_name,
                "layer": "core",
                "sign": SIGNS_SHORT[ang_sign],
                "sign_id": ang_sign,
                "degree": round(ang_lon % 30.0, 4),
                "abs_pos": round(ang_lon, 4),
                "house": None,
                "is_retro": False,
                "speed": round(sun_speed_ra, 6),
                "is_stationary": False,
            }
        )

    return planets_list, houses_list, armc


def _prog_angle_lon_at_jd(
    jd_utc: float,
    body_name: str,
    natal_jd_utc: float,
    natal_sun_ra: float,
    natal_armc: float,
    lat: float,
    hsys_code: str,
) -> float:
    prog_sun_ra = _swe_sun_ra(jd_utc)
    delta_ra = (prog_sun_ra - natal_sun_ra) % 360.0
    prog_armc = (natal_armc + delta_ra) % 360.0
    eps = float(swe.calc_ut(jd_utc, swe.ECL_NUT, 0)[0][0])
    _, ascmc = swe.houses_armc(prog_armc, lat, eps, _hsys_bytes(hsys_code))
    if body_name == "Ascendant":
        return float(ascmc[0]) % 360.0
    if body_name == "Descendant":
        return (float(ascmc[0]) + 180.0) % 360.0
    if body_name == "Medium_Coeli":
        return float(ascmc[1]) % 360.0
    if body_name == "Imum_Coeli":
        return (float(ascmc[1]) + 180.0) % 360.0
    return float(ascmc[0]) % 360.0


def _prog_lon_at_jd(
    jd_utc: float,
    body_name: str,
    natal_jd_utc: float,
    natal_sun_ra: float,
    natal_armc: float,
    lat: float,
    hsys_code: str,
) -> Tuple[float, float]:
    if body_name in CORE_ANGLES:
        lon_now = _prog_angle_lon_at_jd(jd_utc, body_name, natal_jd_utc, natal_sun_ra, natal_armc, lat, hsys_code)
        lon_next = _prog_angle_lon_at_jd(jd_utc + 0.05, body_name, natal_jd_utc, natal_sun_ra, natal_armc, lat, hsys_code)
        spd = _signed_mod_diff(lon_next, lon_now) / 0.05
        return lon_now, spd
    return _swe_body_lon_speed(jd_utc, body_name)


def compute_sphere_codes(
    pp_name: str,
    np_name: str,
    aspect_name: str,
    natal_houses_map: Optional[Dict[str, int]] = None,
) -> List[str]:
    """Synchronized with the 6 UniversalAIDossier spheres: finance, career, education, love, family, health."""
    codes = set()
    pts = {pp_name, np_name}
    h_map = natal_houses_map or {}
    houses_involved = {h_map.get(pp_name), h_map.get(np_name)}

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
    pp_name: str,
    np_name: str,
    aspect_name: str,
    orb: float,
    max_orb: float,
    tier: str,
) -> float:
    score = 1000.0 if tier == "major" else 0.0
    is_angular = (pp_name in CORE_ANGLES) or (np_name in CORE_ANGLES)
    if is_angular:
        score += 360.0
    if "Moon" == pp_name:
        score += 250.0
    elif pp_name in LUMINARY_PLANETS or np_name in LUMINARY_PLANETS:
        score += 210.0
    if pp_name in PERSONAL_PLANETS or np_name in PERSONAL_PLANETS:
        score += 110.0
    score += ASPECT_PRIORITY_BONUS.get(aspect_name, 4.0)
    denom = max(float(max_orb), 1e-6)
    score += max(0.0, 1.0 - orb / denom) * 55.0
    return round(score, 2)


def _estimate_major_aspect_timing(
    pp_name: str,
    pp_pos: float,
    pp_speed: float,
    np_pos: float,
    target_angle: float,
    prog_jd_utc: float,
    natal_jd_utc: float,
    natal_sun_ra: float,
    natal_armc: float,
    lat: float,
    hsys_code: str,
    target_date_str: str,
) -> Tuple[Optional[str], Optional[str], bool]:
    delta = _signed_mod_diff(pp_pos, np_pos)
    candidates = (0.0,) if target_angle == 0.0 else ((180.0,) if target_angle == 180.0 else (target_angle, -target_angle))
    signed_err = min((_signed_mod_diff(sa, delta) for sa in candidates), key=abs)

    # Actual orb motion check +0.02 ephemeris days (~7.3 days real time)
    lon_future, spd_future = _prog_lon_at_jd(
        prog_jd_utc + 0.02, pp_name, natal_jd_utc, natal_sun_ra, natal_armc, lat, hsys_code
    )
    delta_fut = _signed_mod_diff(lon_future, np_pos)
    err_fut = min((abs(_signed_mod_diff(sa, delta_fut)) for sa in candidates), default=abs(signed_err))
    is_applying_motion = err_fut < abs(signed_err)

    eff_speed = pp_speed if abs(pp_speed) >= 0.04 else spd_future
    if abs(eff_speed) < 0.04:
        return None, None, is_applying_motion

    # 1st step
    dt_jd = signed_err / eff_speed
    est_jd = prog_jd_utc + dt_jd
    # For fast Moon, do 1 refinement step
    if pp_name == "Moon" and abs(dt_jd) <= 0.25:
        lon_r, spd_r = _swe_body_lon_speed(est_jd, "Moon")
        if abs(spd_r) > 1.0:
            err_r = min((_signed_mod_diff(sa, _signed_mod_diff(lon_r, np_pos)) for sa in candidates), key=abs)
            est_jd += err_r / spd_r

    exact_date, _ = _jd_to_target_date(est_jd, natal_jd_utc)
    is_applying = bool(exact_date >= target_date_str[:10]) if exact_date else is_applying_motion
    return exact_date, exact_date[:7], is_applying


def calculate_progressed_aspects(
    prog_planets: List[Dict[str, Any]],
    natal_planets: List[Dict[str, Any]],
    natal_houses_map: Dict[str, int],
    prog_jd_utc: float,
    natal_jd_utc: float,
    natal_sun_ra: float,
    natal_armc: float,
    lat: float,
    hsys_code: str,
    target_date_str: str,
    age_in_years: float,
) -> List[Dict[str, Any]]:
    """
    Pure secondary progressed-to-natal aspects (replaces synastry_calc):
    - tier='major': progressed Moon (<=1.5°) and Sun, Mercury, Venus, Mars, Ascendant, Medium_Coeli (<=1.0°)
      forming 0/60/90/120/180° to 10 natal planets + 4 natal angles.
    - tier='minor': minor aspects (<=1.0° / 1.5° Moon), outer progressed planets (Jupiter..Pluto), and extra/karmic points.
    Mirror axis twins (ASC/DSC, MC/IC, North/South Nodes) are deduplicated cleanly.
    """
    raw_aspects: List[Dict[str, Any]] = []

    for pp in prog_planets:
        pp_name = str(pp.get("name") or "")
        pp_pos = pp.get("abs_pos")
        if not pp_name or pp_pos is None:
            continue
        pp_speed = float(pp.get("speed") or 0.0)
        is_moon = pp_name == "Moon"
        major_limit = 1.5 if is_moon else 1.0
        minor_limit = 1.5 if is_moon else 1.0

        for np_ in natal_planets:
            np_name = str(np_.get("name") or "")
            np_pos = np_.get("abs_pos")
            if not np_name or np_pos is None:
                continue

            diff = abs(float(pp_pos) - float(np_pos)) % 360.0
            if diff > 180.0:
                diff = 360.0 - diff

            # Ignore trivial natal self-conjunction at birth epoch or slow-planet eternal self-conjunction
            if pp_name == np_name and abs(diff) < 0.05 and abs(age_in_years) < 0.25:
                continue

            for aspect_name, target_angle in ALL_ASPECT_ANGLES.items():
                orb = abs(diff - target_angle)
                is_major_asp = aspect_name in MAJOR_ASPECTS
                limit = major_limit if is_major_asp else minor_limit
                if orb > limit:
                    continue

                is_tier_major = (
                    is_major_asp
                    and (pp_name in MOVING_MAJOR_PROGRESSED)
                    and (np_name in CORE_POINTS)
                )

                raw_aspects.append(
                    {
                        "progressed_point": pp_name,
                        "natal_point": np_name,
                        "aspect": aspect_name,
                        "angle": target_angle,
                        "orb": round(orb, 4),
                        "exactness": round(max(0.0, 1.0 - orb / limit), 2),
                        "is_major": is_major_asp,
                        "tier": "major" if is_tier_major else "minor",
                        "_pp_pos": float(pp_pos),
                        "_pp_speed": pp_speed,
                        "_np_pos": float(np_pos),
                        "_limit": limit,
                    }
                )

    raw_aspects.sort(
        key=lambda a: (
            0 if a["tier"] == "major" else 1,
            _MIRROR_ASPECT_PRIORITY.get(a["aspect"], 99),
            _ANGLE_PREFERENCE.get(a["natal_point"], 99),
            _ANGLE_PREFERENCE.get(a["progressed_point"], 99),
            a["orb"],
        )
    )

    deduped: List[Dict[str, Any]] = []
    seen_keys = set()
    seen_mirrors = set()

    for a in raw_aspects:
        pp_name = a["progressed_point"]
        np_name = a["natal_point"]
        key = (pp_name, a["aspect"], np_name)
        if key in seen_keys:
            continue
        seen_keys.add(key)

        if pp_name in _MIRROR_AXIS_OF_POINT or np_name in _MIRROR_AXIS_OF_POINT:
            p_ax = _MIRROR_AXIS_OF_POINT.get(pp_name, pp_name)
            n_ax = _MIRROR_AXIS_OF_POINT.get(np_name, np_name)
            m_key = (p_ax, n_ax, _MIRROR_FAMILY.get(a["aspect"], a["aspect"]))
            if m_key in seen_mirrors:
                continue
            seen_mirrors.add(m_key)

        axis_scope = None
        if a["aspect"] == "Square":
            if np_name in _MIRROR_AXIS_OF_POINT:
                axis_scope = _AXIS_SCOPE_TAG.get(_MIRROR_AXIS_OF_POINT[np_name])
            elif pp_name in _MIRROR_AXIS_OF_POINT:
                axis_scope = _AXIS_SCOPE_TAG.get(_MIRROR_AXIS_OF_POINT[pp_name])

        if a["tier"] == "major":
            ex_date, ex_month, is_app = _estimate_major_aspect_timing(
                pp_name,
                a["_pp_pos"],
                a["_pp_speed"],
                a["_np_pos"],
                a["angle"],
                prog_jd_utc,
                natal_jd_utc,
                natal_sun_ra,
                natal_armc,
                lat,
                hsys_code,
                target_date_str,
            )
        else:
            ex_date, ex_month, is_app = None, None, False

        is_angular = (pp_name in CORE_ANGLES) or (np_name in CORE_ANGLES)
        p_score = _compute_priority_score(pp_name, np_name, a["aspect"], a["orb"], a["_limit"], a["tier"])
        spheres = compute_sphere_codes(pp_name, np_name, a["aspect"], natal_houses_map)

        deduped.append(
            {
                "progressed_point": pp_name,
                "natal_point": np_name,
                "aspect": a["aspect"],
                "angle": a["angle"],
                "orb": a["orb"],
                "exactness": a["exactness"],
                "is_major": a["is_major"],
                "tier": a["tier"],
                "is_angular": is_angular,
                "axis_scope": axis_scope,
                "is_applying": is_app,
                "exact_date": ex_date,
                "exact_month": ex_month,
                "priority_score": p_score,
                "sphere_codes": spheres,
            }
        )

    deduped.sort(key=lambda item: (-item["priority_score"], item["orb"]))
    return deduped


def compute_progressed_lunar_phase(
    prog_moon_lon: float,
    prog_sun_lon: float,
    prog_jd_utc: float,
    natal_jd_utc: float,
) -> Dict[str, Any]:
    """Computes the 29.5-year Progressed Soli-Lunar phase + next exact New/Full Moon."""
    angle = (prog_moon_lon - prog_sun_lon) % 360.0
    phase_idx = int(angle // 45.0) % 8
    phase_id = LUNAR_PHASE_NAMES[phase_idx]
    cycle_progress_pct = round((angle / 360.0) * 100.0, 1)

    # Find next major lunation (0° = new_moon or 180° = full_moon) forward in time
    target_angle = 180.0 if angle < 180.0 else 0.0
    lun_type = "full_moon" if target_angle == 180.0 else "new_moon"

    def _signed_phase_err(jd_val: float) -> float:
        m_l, _ = _swe_body_lon_speed(jd_val, "Moon")
        s_l, _ = _swe_body_lon_speed(jd_val, "Sun")
        ang = (m_l - s_l) % 360.0
        return _signed_mod_diff(ang, target_angle)

    lo = prog_jd_utc
    hi = prog_jd_utc + 18.0
    e_lo = _signed_phase_err(lo)
    found_jd = prog_jd_utc + ((target_angle - angle) % 360.0) / 12.19
    for step in range(1, 37):
        cur = prog_jd_utc + step * 0.5
        e_cur = _signed_phase_err(cur)
        if e_lo <= 0.0 <= e_cur and abs(e_cur - e_lo) < 90.0:
            a, b = cur - 0.5, cur
            for _ in range(8):
                mid = 0.5 * (a + b)
                if _signed_phase_err(mid) <= 0.0:
                    a = mid
                else:
                    b = mid
            found_jd = 0.5 * (a + b)
            break
        lo, e_lo = cur, e_cur

    exact_date, exact_age = _jd_to_target_date(found_jd, natal_jd_utc)
    years_ahead = max(0.0, round(found_jd - prog_jd_utc, 1))
    return {
        "phase_id": phase_id,
        "phase_index": phase_idx,
        "angle_deg": round(angle, 2),
        "cycle_progress_pct": cycle_progress_pct,
        "next_major_lunation": {
            "type": lun_type,
            "exact_date": exact_date,
            "exact_month": exact_date[:7],
            "years_ahead": years_ahead,
            "age_years": exact_age,
        },
    }


def _bisect_crossing(lo: float, hi: float, fn, target_sign_val: Optional[int] = None) -> float:
    a, b = lo, hi
    val_a = fn(a)
    for _ in range(7):
        mid = 0.5 * (a + b)
        val_m = fn(mid)
        if val_m == val_a:
            a = mid
        else:
            b = mid
    return 0.5 * (a + b)


def compute_progressed_ingresses_and_stations(
    natal_planets: List[Dict[str, Any]],
    natal_houses: List[Dict[str, Any]],
    natal_jd_utc: float,
    prog_jd_utc: float,
    natal_sun_ra: float,
    natal_armc: float,
    lat: float,
    hsys_code: str,
    target_date: str,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Optional[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Computes in one fast pass:
    1. sign ingresses across 5-year window [target_year-1 .. target_year+3]
    2. house ingresses across 5-year window
    3. nearest upcoming sign ingress if 5-year window has none
    4. retrograde/direct station turns in +-5 years + natal-vs-progressed retro shifts
    """
    target_str = norm_date(target_date)[:10]
    target_year = int(target_str[:4])

    jd_y_lo = swe.julday(target_year - 1, 1, 1, 0.0)
    jd_y_hi = swe.julday(target_year + 3, 12, 31, 23.9)
    pjd_lo = natal_jd_utc + (jd_y_lo - natal_jd_utc) / TROPICAL_YEAR
    pjd_hi = natal_jd_utc + (jd_y_hi - natal_jd_utc) / TROPICAL_YEAR

    n_samples = 24
    dt_step = (pjd_hi - pjd_lo) / n_samples

    sign_ingresses: List[Dict[str, Any]] = []
    house_ingresses: List[Dict[str, Any]] = []

    for body in INGRESS_BODIES:
        prev_jd = pjd_lo
        prev_lon, _ = _prog_lon_at_jd(prev_jd, body, natal_jd_utc, natal_sun_ra, natal_armc, lat, hsys_code)
        prev_sign = int(prev_lon // 30) % 12
        prev_house = get_house_for_degree(prev_lon, natal_houses)

        for i in range(1, n_samples + 1):
            cur_jd = pjd_lo + i * dt_step
            cur_lon, _ = _prog_lon_at_jd(cur_jd, body, natal_jd_utc, natal_sun_ra, natal_armc, lat, hsys_code)
            cur_sign = int(cur_lon // 30) % 12
            cur_house = get_house_for_degree(cur_lon, natal_houses)

            if cur_sign != prev_sign:
                def _sign_fn(t_jd: float, b=body) -> int:
                    l_v, _ = _prog_lon_at_jd(t_jd, b, natal_jd_utc, natal_sun_ra, natal_armc, lat, hsys_code)
                    return int(l_v // 30) % 12

                cross_jd = _bisect_crossing(prev_jd, cur_jd, _sign_fn)
                ex_date, ex_age = _jd_to_target_date(cross_jd, natal_jd_utc)
                yr = int(ex_date[:4])
                if target_year - 1 <= yr <= target_year + 3:
                    sign_ingresses.append(
                        {
                            "kind": "sign_ingress",
                            "planet": body,
                            "from_sign": SIGNS_SHORT[prev_sign],
                            "to_sign": SIGNS_SHORT[cur_sign],
                            "exact_date": ex_date,
                            "exact_month": ex_date[:7],
                            "year": yr,
                            "is_current_year": yr == target_year,
                            "is_applying": bool(ex_date >= target_str),
                            "age_years": ex_age,
                        }
                    )

            if cur_house != prev_house:
                def _house_fn(t_jd: float, b=body) -> int:
                    l_v, _ = _prog_lon_at_jd(t_jd, b, natal_jd_utc, natal_sun_ra, natal_armc, lat, hsys_code)
                    return get_house_for_degree(l_v, natal_houses)

                cross_jd = _bisect_crossing(prev_jd, cur_jd, _house_fn)
                ex_date, ex_age = _jd_to_target_date(cross_jd, natal_jd_utc)
                yr = int(ex_date[:4])
                if target_year - 1 <= yr <= target_year + 3:
                    cusp_sign = ""
                    if 1 <= cur_house <= len(natal_houses):
                        cusp_sign = str(natal_houses[cur_house - 1].get("sign") or "")
                    house_ingresses.append(
                        {
                            "kind": "house_ingress",
                            "planet": body,
                            "from_house": prev_house,
                            "to_house": cur_house,
                            "cusp_sign": cusp_sign,
                            "exact_date": ex_date,
                            "exact_month": ex_date[:7],
                            "year": yr,
                            "is_current_year": yr == target_year,
                            "is_applying": bool(ex_date >= target_str),
                            "age_years": ex_age,
                        }
                    )

            prev_jd, prev_sign, prev_house = cur_jd, cur_sign, cur_house

    sign_ingresses.sort(key=lambda item: item["exact_date"])
    house_ingresses.sort(key=lambda item: item["exact_date"])

    # Nearest upcoming sign ingress (from 5-year list if present, else forward scan up to 35 years)
    nearest_ingress: Optional[Dict[str, Any]] = next(
        (item for item in sign_ingresses if item.get("is_applying")),
        sign_ingresses[0] if sign_ingresses else None,
    )
    if nearest_ingress is None:
        for body in ("Moon", "Sun", "Venus", "Mercury", "Ascendant"):
            lon_now, _ = _prog_lon_at_jd(prog_jd_utc, body, natal_jd_utc, natal_sun_ra, natal_armc, lat, hsys_code)
            s_now = int(lon_now // 30) % 12
            step_d = 0.5 if body == "Moon" else 2.0
            max_span = 35.0
            t_cur = prog_jd_utc
            while t_cur - prog_jd_utc < max_span:
                t_nxt = t_cur + step_d
                lon_nxt, _ = _prog_lon_at_jd(t_nxt, body, natal_jd_utc, natal_sun_ra, natal_armc, lat, hsys_code)
                s_nxt = int(lon_nxt // 30) % 12
                if s_nxt != s_now:
                    def _ns_fn(t_jd: float, b=body) -> int:
                        l_v, _ = _prog_lon_at_jd(t_jd, b, natal_jd_utc, natal_sun_ra, natal_armc, lat, hsys_code)
                        return int(l_v // 30) % 12

                    c_jd = _bisect_crossing(t_cur, t_nxt, _ns_fn)
                    ex_date, ex_age = _jd_to_target_date(c_jd, natal_jd_utc)
                    cand = {
                        "kind": "sign_ingress",
                        "planet": body,
                        "from_sign": SIGNS_SHORT[s_now],
                        "to_sign": SIGNS_SHORT[s_nxt],
                        "exact_date": ex_date,
                        "exact_month": ex_date[:7],
                        "year": int(ex_date[:4]),
                        "is_current_year": False,
                        "is_applying": True,
                        "age_years": ex_age,
                    }
                    if nearest_ingress is None or cand["exact_date"] < nearest_ingress["exact_date"]:
                        nearest_ingress = cand
                    break
                t_cur = t_nxt

    # Stations & natal-vs-progressed retro turns (+-5 years around prog_jd_utc)
    natal_retro_map = {str(p.get("name")): bool(p.get("is_retro")) for p in natal_planets}
    stations_turns: List[Dict[str, Any]] = []
    planet_retro_shifts: List[Dict[str, Any]] = []

    st_lo = prog_jd_utc - 5.0
    st_hi = prog_jd_utc + 5.0
    st_steps = 40
    st_dt = (st_hi - st_lo) / st_steps

    for body in STATION_BODIES:
        _, prog_spd_now = _swe_body_lon_speed(prog_jd_utc, body)
        prog_retro_now = prog_spd_now < 0.0
        natal_retro = natal_retro_map.get(body, False)
        if prog_retro_now != natal_retro:
            planet_retro_shifts.append(
                {
                    "planet": body,
                    "natal_is_retro": natal_retro,
                    "progressed_is_retro": prog_retro_now,
                    "direction": "retro_to_direct" if natal_retro else "direct_to_retro",
                }
            )

        prev_t = st_lo
        _, prev_s = _swe_body_lon_speed(prev_t, body)
        for j in range(1, st_steps + 1):
            cur_t = st_lo + j * st_dt
            _, cur_s = _swe_body_lon_speed(cur_t, body)
            if (prev_s < 0.0 <= cur_s) or (prev_s >= 0.0 > cur_s):
                turn_type = "retro_to_direct" if prev_s < 0.0 else "direct_to_retro"
                a_t, b_t = prev_t, cur_t
                for _ in range(8):
                    mid_t = 0.5 * (a_t + b_t)
                    _, mid_s = _swe_body_lon_speed(mid_t, body)
                    if (mid_s < 0.0) == (prev_s < 0.0):
                        a_t = mid_t
                    else:
                        b_t = mid_t
                exact_jd = 0.5 * (a_t + b_t)
                ex_date, ex_age = _jd_to_target_date(exact_jd, natal_jd_utc)
                yr = int(ex_date[:4])
                stations_turns.append(
                    {
                        "planet": body,
                        "turn_type": turn_type,
                        "natal_is_retro": natal_retro,
                        "progressed_is_retro": prog_retro_now,
                        "exact_date": ex_date,
                        "exact_month": ex_date[:7],
                        "year": yr,
                        "age_years": ex_age,
                        "years_from_target": round(exact_jd - prog_jd_utc, 1),
                        "is_applying": bool(ex_date >= target_str),
                        "is_current_year": yr == target_year,
                    }
                )
            prev_t, prev_s = cur_t, cur_s

    stations_turns.sort(key=lambda item: abs(float(item.get("years_from_target") or 0.0)))
    return sign_ingresses, house_ingresses, nearest_ingress, stations_turns, planet_retro_shifts


def scan_progressions_five_year_timeline(
    natal_planets: List[Dict[str, Any]],
    natal_houses_map: Dict[str, int],
    natal_jd_utc: float,
    natal_sun_ra: float,
    natal_armc: float,
    lat: float,
    hsys_code: str,
    target_date: str,
    sign_ingresses: List[Dict[str, Any]],
    house_ingresses: List[Dict[str, Any]],
    stations_turns: List[Dict[str, Any]],
    lunar_phase: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    Fast 5-year timeline [target_year - 1 .. target_year + 3] for progressed-to-natal exacts + Moon ingresses + stations + lunation.
    """
    target_year = int(norm_date(target_date)[:4])
    years = list(range(target_year - 1, target_year + 4))
    jd_start = swe.julday(years[0], 1, 1, 0.0)
    jd_end = swe.julday(years[-1], 12, 31, 23.9)
    pjd_lo = natal_jd_utc + (jd_start - natal_jd_utc) / TROPICAL_YEAR
    pjd_hi = natal_jd_utc + (jd_end - natal_jd_utc) / TROPICAL_YEAR

    core_natal = [
        (str(p["name"]), float(p["abs_pos"]) % 360.0)
        for p in natal_planets
        if p.get("name") in CORE_POINTS and p.get("abs_pos") is not None
    ]

    # Sample positions over 5 years in 20 steps (~0.25 yr resolution; Moon moves ~3°/step, Sun ~0.25°/step)
    n_steps = 20
    dt = (pjd_hi - pjd_lo) / n_steps
    jds = [pjd_lo + i * dt for i in range(n_steps + 1)]
    tracks: Dict[str, List[float]] = {
        b: [
            _prog_lon_at_jd(j, b, natal_jd_utc, natal_sun_ra, natal_armc, lat, hsys_code)[0]
            for j in jds
        ]
        for b in INGRESS_BODIES
    }

    raw_hits: List[Dict[str, Any]] = []
    seen_hits = set()

    for pp_name, pos_seq in tracks.items():
        for np_name, np_lon in core_natal:
            for aspect_name, angle in MAJOR_ASPECT_ANGLES.items():
                signed_targets = (0.0,) if angle == 0.0 else ((180.0,) if angle == 180.0 else (angle, -angle))
                for sa in signed_targets:
                    errs = [_signed_mod_diff(_signed_mod_diff(p_l, np_lon), sa) for p_l in pos_seq]
                    for i in range(n_steps):
                        e0, e1 = errs[i], errs[i + 1]
                        if (e0 <= 0.0 <= e1 or e1 <= 0.0 <= e0) and abs(e1 - e0) < 90.0:
                            frac = abs(e0) / max(abs(e1 - e0), 1e-6)
                            est_jd = jds[i] + frac * dt
                            # 1 refinement
                            lon_r, spd_r = _prog_lon_at_jd(est_jd, pp_name, natal_jd_utc, natal_sun_ra, natal_armc, lat, hsys_code)
                            if abs(spd_r) > 0.05:
                                err_r = _signed_mod_diff(_signed_mod_diff(lon_r, np_lon), sa)
                                est_jd -= err_r / spd_r
                            if not (pjd_lo <= est_jd <= pjd_hi):
                                continue
                            ex_date, ex_age = _jd_to_target_date(est_jd, natal_jd_utc)
                            yr = int(ex_date[:4])
                            if yr not in years:
                                continue
                            if pp_name == np_name and abs(ex_age) < 0.25 and angle == 0.0:
                                continue
                            dkey = (pp_name, aspect_name, np_name, ex_date[:7])
                            if dkey in seen_hits:
                                continue
                            seen_hits.add(dkey)

                            is_ang = (pp_name in CORE_ANGLES) or (np_name in CORE_ANGLES)
                            is_moon = pp_name == "Moon"
                            has_lum = (pp_name in LUMINARY_PLANETS) or (np_name in LUMINARY_PLANETS)
                            base_w = 24.0 if is_ang else (16.0 if is_moon else (18.0 if has_lum else 11.0))
                            asp_m = 1.2 if aspect_name == "Conjunction" else (1.1 if aspect_name in ("Opposition", "Square") else 1.0)
                            raw_hits.append(
                                {
                                    "progressed_point": pp_name,
                                    "natal_point": np_name,
                                    "aspect": aspect_name,
                                    "exact_date": ex_date,
                                    "exact_month": ex_date[:7],
                                    "year": yr,
                                    "is_angular": is_ang,
                                    "sphere_codes": compute_sphere_codes(pp_name, np_name, aspect_name, natal_houses_map),
                                    "weight": round(base_w * asp_m, 1),
                                }
                            )

    # Mirror collapse per year/month
    raw_hits.sort(
        key=lambda h: (
            _MIRROR_ASPECT_PRIORITY.get(h["aspect"], 99),
            _ANGLE_PREFERENCE.get(h["natal_point"], 99),
            _ANGLE_PREFERENCE.get(h["progressed_point"], 99),
            h["exact_date"],
        )
    )
    all_hits: List[Dict[str, Any]] = []
    seen_mirror = set()
    for h in raw_hits:
        pp, np_ = h["progressed_point"], h["natal_point"]
        if pp in _MIRROR_AXIS_OF_POINT or np_ in _MIRROR_AXIS_OF_POINT:
            mk = (
                _MIRROR_AXIS_OF_POINT.get(pp, pp),
                _MIRROR_AXIS_OF_POINT.get(np_, np_),
                _MIRROR_FAMILY.get(h["aspect"], h["aspect"]),
                h["year"],
            )
            if mk in seen_mirror:
                continue
            seen_mirror.add(mk)
        all_hits.append(h)

    next_lun = lunar_phase.get("next_major_lunation") or {}
    next_lun_year = int(str(next_lun.get("exact_date") or "0")[:4] or 0)

    yearly_peaks: List[Dict[str, Any]] = []
    for y in years:
        y_hits = sorted([h for h in all_hits if h["year"] == y], key=lambda h: (-h["weight"], h["exact_date"]))
        y_moon_ing = [i for i in sign_ingresses if i.get("year") == y and i.get("planet") == "Moon"]
        y_other_ing = [i for i in sign_ingresses if i.get("year") == y and i.get("planet") != "Moon"]
        y_house_ing = [i for i in house_ingresses if i.get("year") == y]
        y_stations = [s for s in stations_turns if s.get("year") == y]
        has_lunation = next_lun_year == y

        raw_w = (
            sum(h["weight"] for h in y_hits)
            + len(y_moon_ing) * 8.0
            + len(y_other_ing) * 12.0
            + len(y_house_ing) * 5.0
            + len(y_stations) * 16.0
            + (18.0 if has_lunation else 0.0)
        )
        ang_cnt = sum(1 for h in y_hits if h["is_angular"])
        eff_raw = raw_w + ang_cnt * 18.0
        if eff_raw > 0:
            # Smooth saturating Hill curve so typical years fall in 35-65% and true peak years reach 80-95%
            sat = (eff_raw ** 1.75) / ((eff_raw ** 1.75) + (112.0 ** 1.75))
            intensity = int(round(max(20.0, min(95.0, 14.0 + 82.0 * sat))))
        else:
            intensity = 20

        yearly_peaks.append(
            {
                "year": y,
                "intensity": intensity,
                "exact_count": len(y_hits),
                "angular_count": ang_cnt,
                "moon_ingresses_count": len(y_moon_ing),
                "stations_count": len(y_stations),
                "has_major_lunation": has_lunation,
                "exacts": y_hits[:6],
            }
        )

    return yearly_peaks


def calculate_secondary_progressions_fast(natal_inp: BirthInput, target_date: str) -> Dict[str, Any]:
    """
    Fast (< 25ms) Swiss-Ephemeris Secondary Progressions engine:
    - RAMC progressed houses/angles via Solar Arc in RA + swe.houses_armc (no 360°/yr jump)
    - Strict progressed orbs (<=1.0°, Moon <=1.5°), clean progressed_to_natal schema
    - 29.5-yr Soli-Lunar phase, Moon/personal ingresses, retro<->direct station turns, 5-year timeline
    - No natal-only therapeutic/psychosomatic bloat
    """
    clean_target_date = norm_date(target_date)[:10]
    lat = float(natal_inp.lat)
    lon = float(natal_inp.lon)
    node_type = natal_inp.node_type or "true"

    hs_config = determine_house_system(latitude=lat, preferred_system=natal_inp.house_system or "P")
    hsys_code = hs_config.house_system_code

    natal_jd_utc = get_utc_jd_from_input(natal_inp)
    prog_jd_utc, age_in_years = _target_date_to_prog_jd(clean_target_date, natal_jd_utc)

    # 1. Natal chart base (fast direct swisseph)
    natal_planets, natal_houses, natal_armc = _build_swe_chart(
        natal_jd_utc, lat, lon, hsys_code, node_type, armc_override=None
    )
    natal_houses_map = {
        str(p["name"]): int(p["house"])
        for p in natal_planets
        if p.get("house")
    }

    # 2. Progressed RAMC via Solar Arc in Right Ascension
    natal_sun_ra = _swe_sun_ra(natal_jd_utc)
    prog_sun_ra = _swe_sun_ra(prog_jd_utc)
    delta_ra = (prog_sun_ra - natal_sun_ra) % 360.0
    prog_armc = (natal_armc + delta_ra) % 360.0

    # 3. Progressed planets + progressed houses
    prog_planets, prog_houses, _ = _build_swe_chart(
        prog_jd_utc, lat, lon, hsys_code, node_type, armc_override=prog_armc
    )

    # Enrich progressed planets with natal house placement + build overlays
    prog_in_natal_houses: List[Dict[str, Any]] = []
    for p in prog_planets:
        in_natal_h = get_house_for_degree(float(p["abs_pos"]), natal_houses)
        p["in_natal_house"] = in_natal_h
        h_sign = natal_houses[in_natal_h - 1]["sign"] if 1 <= in_natal_h <= len(natal_houses) else ""
        prog_in_natal_houses.append(
            {
                "planet": p["name"],
                "name": p["name"],
                "layer": p["layer"],
                "sign": p["sign"],
                "degree": p["degree"],
                "abs_pos": p["abs_pos"],
                "in_natal_house": in_natal_h,
                "house_sign": h_sign,
            }
        )

    # 4. Progressed-to-Natal strict aspects
    prog_to_natal_aspects = calculate_progressed_aspects(
        prog_planets=prog_planets,
        natal_planets=natal_planets,
        natal_houses_map=natal_houses_map,
        prog_jd_utc=prog_jd_utc,
        natal_jd_utc=natal_jd_utc,
        natal_sun_ra=natal_sun_ra,
        natal_armc=natal_armc,
        lat=lat,
        hsys_code=hsys_code,
        target_date_str=clean_target_date,
        age_in_years=age_in_years,
    )

    # 5. Four signature progression features
    p_sun = next((p for p in prog_planets if p["name"] == "Sun"), {})
    p_moon = next((p for p in prog_planets if p["name"] == "Moon"), {})
    lunar_phase = compute_progressed_lunar_phase(
        prog_moon_lon=float(p_moon.get("abs_pos") or 0.0),
        prog_sun_lon=float(p_sun.get("abs_pos") or 0.0),
        prog_jd_utc=prog_jd_utc,
        natal_jd_utc=natal_jd_utc,
    )
    sign_ingresses, house_ingresses, nearest_ingress, stations_turns, planet_retro_shifts = (
        compute_progressed_ingresses_and_stations(
            natal_planets=natal_planets,
            natal_houses=natal_houses,
            natal_jd_utc=natal_jd_utc,
            prog_jd_utc=prog_jd_utc,
            natal_sun_ra=natal_sun_ra,
            natal_armc=natal_armc,
            lat=lat,
            hsys_code=hsys_code,
            target_date=clean_target_date,
        )
    )
    yearly_peaks = scan_progressions_five_year_timeline(
        natal_planets=natal_planets,
        natal_houses_map=natal_houses_map,
        natal_jd_utc=natal_jd_utc,
        natal_sun_ra=natal_sun_ra,
        natal_armc=natal_armc,
        lat=lat,
        hsys_code=hsys_code,
        target_date=clean_target_date,
        sign_ingresses=sign_ingresses,
        house_ingresses=house_ingresses,
        stations_turns=stations_turns,
        lunar_phase=lunar_phase,
    )

    target_year = int(clean_target_date[:4])
    active_peak = next((yp for yp in yearly_peaks if yp["year"] == target_year), None)
    year_intensity_score = int(active_peak["intensity"]) if active_peak else 25

    y_p, m_p, d_p, h_p = swe.revjul(prog_jd_utc)
    dt_prog = datetime.datetime(y_p, m_p, d_p) + datetime.timedelta(hours=h_p)

    return {
        "meta": {
            "type": "secondary_progressions",
            "algo_version": PROGRESSIONS_ALGO_VERSION,
            "target_date": clean_target_date,
            "progressed_utc_datetime": dt_prog.strftime("%Y-%m-%dT%H:%M:%S"),
            "age_in_years": round(age_in_years, 2),
            "subject": natal_inp.name,
            "house_system": hsys_code,
            "house_system_used": hs_config.system_name,
            "is_system_auto_switched": hs_config.is_auto_switched,
            "house_system_reason": hs_config.reason,
            "year_intensity_score": year_intensity_score,
        },
        "house_system_used": hs_config.system_name,
        "is_system_auto_switched": hs_config.is_auto_switched,
        "house_system_reason": hs_config.reason,
        "house_system_code": hsys_code,
        "natal_chart": {
            "planets": natal_planets,
            "houses": natal_houses,
        },
        "planets": prog_planets,
        "houses": prog_houses,
        "lunar_phase": lunar_phase,
        "ingresses": sign_ingresses,
        "house_ingresses": house_ingresses,
        "nearest_ingress": nearest_ingress,
        "stations_turns": stations_turns,
        "planet_retro_shifts": planet_retro_shifts,
        "yearly_peaks": yearly_peaks,
        "overlays": {
            "progressed_planets_in_natal_houses": prog_in_natal_houses,
            "progressed_to_natal_aspects": prog_to_natal_aspects,
        },
    }

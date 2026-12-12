"""
Универсальный движок авторектификации — Strict Aspect & Ruler Matrix.

Ключевые принципы:
  1. Только жёсткие аспекты (0°, 90°, 180°) для переменных углов карты.
     Мягкие аспекты (трин, секстиль) не могут надёжно зафиксировать событие.
  2. Каждый тип события привязан к строго определённым домам/планетам.
     Ненужные планеты не участвуют → шум снижается кратно.
  3. Штраф за шум: если у кандидата нет ни одного «ключевого» аспекта
     (управитель главного дома события к углам карты), его балл занижается.
  4. Динамические управители: куспиды пересчитываются для каждой минуты
     — критично для высоких широт и «иллюзии полудня».
"""
import math
import swisseph as swe
import datetime
import pytz
from typing import Dict, List, Any, Optional, Tuple

from app.engine.core.models import BirthInput
from app.engine.calculators.directions_calc import calculate_direction_arc
from app.engine.core.utils import parse_ymd, tz_to_pytz
from app.engine.core.constants import SIGNS_SHORT


def lon_to_sign(lon: float) -> str:
    SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"]
    idx = int((lon % 360.0) // 30)
    deg = int((lon % 360.0) % 30)
    return f"{SIGNS[idx]} {deg}°"


# ─────────────────────────────────────────────────────────────────────────────
#  Управители знаков (классическая + современная система)
# ─────────────────────────────────────────────────────────────────────────────
SIGN_RULERS: Dict[str, str] = {
    "Aries": "Mars",       "Taurus": "Venus",      "Gemini": "Mercury",
    "Cancer": "Moon",      "Leo": "Sun",            "Virgo": "Mercury",
    "Libra": "Venus",      "Scorpio": "Pluto",      "Sagittarius": "Jupiter",
    "Capricorn": "Saturn", "Aquarius": "Uranus",    "Pisces": "Neptune",
    # Трёхбуквенные алиасы
    "Ari": "Mars",  "Tau": "Venus",  "Gem": "Mercury", "Can": "Moon",
    "Leo": "Sun",   "Vir": "Mercury","Lib": "Venus", "Sco": "Pluto",
    "Sag": "Jupiter", "Cap": "Saturn", "Aqu": "Uranus","Pis": "Neptune",
}

# Двойные соуправители (классика + современность) для динамического сканирования куспидов
SIGN_CO_RULERS: Dict[str, List[str]] = {
    "Aries": ["Mars", "Pluto"],     "Taurus": ["Venus"],             "Gemini": ["Mercury"],
    "Cancer": ["Moon"],             "Leo": ["Sun"],                  "Virgo": ["Mercury"],
    "Libra": ["Venus"],             "Scorpio": ["Pluto", "Mars"],    "Sagittarius": ["Jupiter"],
    "Capricorn": ["Saturn"],        "Aquarius": ["Uranus", "Saturn"],"Pisces": ["Neptune", "Jupiter"],
    "Ari": ["Mars", "Pluto"],       "Tau": ["Venus"],                "Gem": ["Mercury"],
    "Can": ["Moon"],                "Leo": ["Sun"],                  "Vir": ["Mercury"],
    "Lib": ["Venus"],               "Sco": ["Pluto", "Mars"],        "Sag": ["Jupiter"],
    "Cap": ["Saturn"],              "Aqu": ["Uranus", "Saturn"],     "Pis": ["Neptune", "Jupiter"],
}

GAUSS_SIGMA: float = 0.35
TRANSIT_GAUSS_SIGMA: float = 0.6
TRANSIT_MAX_ORB: float = 1.5
MIN_PEAK_GAP_MIN: int = 12
MAX_CLUSTERED_HYPOTHESES: int = 7
RECTIFICATION_ALGO_VERSION: str = "v7_solar_arc_prog"
SCORING_MODEL_VERSION: str = RECTIFICATION_ALGO_VERSION

# Только 10 классических/высших планет (без фиктивных точек и астероидов)
CORE_PLANETS: frozenset[str] = frozenset({
    "Sun", "Moon", "Mercury", "Venus", "Mars",
    "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto",
})
HOUSE_CUSP_5DEG_RULE: float = 5.0

SLOW_TRANSIT_PLANETS: Tuple[Tuple[str, int], ...] = (
    ("Jupiter", swe.JUPITER),
    ("Saturn",  swe.SATURN),
    ("Uranus",  swe.URANUS),
    ("Neptune", swe.NEPTUNE),
    ("Pluto",   swe.PLUTO),
)

TRANSIT_ASPECTS: List[Dict[str, Any]] = [
    {"name": "Conjunction", "angle": 0.0,   "weight": 1.0},
    {"name": "Opposition",  "angle": 180.0, "weight": 0.95},
    {"name": "Square",      "angle": 90.0,  "weight": 0.90},
    {"name": "Trine",       "angle": 120.0, "weight": 0.60},
]


def _gaussian_orb_weight(orb: float, sigma: float = GAUSS_SIGMA) -> float:
    return math.exp(-((orb / sigma) ** 2))


# ─────────────────────────────────────────────────────────────────────────────
#  Сбалансированная матрица аспектов (с пониженным весом гармоничного шума)
# ─────────────────────────────────────────────────────────────────────────────
ALL_ASPECTS: List[Dict[str, Any]] = [
    {"name": "Conjunction", "angle": 0.0,   "weight": 1.0},   # Точный старт / включение
    {"name": "Opposition",  "angle": 180.0, "weight": 0.9},   # Кульминация / кризис
    {"name": "Square",      "angle": 90.0,  "weight": 0.9},   # Событийный излом
    {"name": "Trine",       "angle": 120.0, "weight": 0.65},  # Гармоничное событие
    {"name": "Sextile",     "angle": 60.0,  "weight": 0.50},  # Возможность
]

# Только ASC и MC — персональные оси карты, чувствительные к времени рождения.
# DSC и IC — антиподы, не добавляют информации при проверке Hard-аспектов.
DIRECTED_ANGLES = ["Ascendant", "Medium_Coeli"]

# ─────────────────────────────────────────────────────────────────────────────
#  Строгая схема событий
#
#  Структура:
#    "event_type": {
#        "primary_houses": [N, ...]   — главные дома события,
#                                       управители которых ОБЯЗАТЕЛЬНЫ для ключевого аспекта
#        "secondary_houses": [N, ...] — вспомогательные дома
#        "universal": ["Planet", ...]  — универсальные маркеры (если управитель не найден)
#        "primary_weight": float       — вес первичных управителей
#        "secondary_weight": float     — вес вторичных управителей
#    }
# ─────────────────────────────────────────────────────────────────────────────
EVENT_MATRIX: Dict[str, Dict] = {
    "marriage": {
        "primary_houses":   [7],
        "secondary_houses": [1],
        "universal":        ["Venus", "Moon", "Sun"],
        "axis_weights":     {"Ascendant": 1.0, "Descendant": 1.0, "Imum_Coeli": 0.75, "Medium_Coeli": 0.7},
        "primary_weight":   3.0,
        "secondary_weight": 1.5,
        "universal_weight": 1.3,
    },
    "childbirth": {
        "primary_houses":   [5],
        "secondary_houses": [4],
        "universal":        ["Moon", "Sun", "Venus", "Jupiter"],
        "axis_weights":     {5: 1.0, "Imum_Coeli": 0.95, "Ascendant": 0.8, "Medium_Coeli": 0.7},
        "primary_weight":   3.0,
        "secondary_weight": 1.5,
        "universal_weight": 1.5,
    },
    "military_service": {
        "primary_houses":   [12],
        "secondary_houses": [6],
        "universal":        ["Saturn", "Mars"],
        "axis_weights":     {"Ascendant": 1.0, "Medium_Coeli": 0.9, 12: 0.8, 6: 0.7},
        "primary_weight":   3.0,
        "secondary_weight": 1.2,
        "universal_weight": 1.5,
    },
    "isolation": {
        "primary_houses":   [12],
        "secondary_houses": [8],
        "universal":        ["Saturn", "Pluto"],
        "axis_weights":     {"Ascendant": 1.0, "Medium_Coeli": 0.85, 12: 0.85},
        "primary_weight":   3.0,
        "secondary_weight": 1.2,
        "universal_weight": 1.5,
    },
    "hospital": {
        "primary_houses":   [12, 6],
        "secondary_houses": [8],
        "universal":        ["Saturn", "Mars"],
        "axis_weights":     {"Ascendant": 1.0, 6: 0.85, 12: 0.85, "Medium_Coeli": 0.7},
        "primary_weight":   2.5,
        "secondary_weight": 1.2,
        "universal_weight": 1.2,
    },
    "career_peak": {
        "primary_houses":   [10],
        "secondary_houses": [2],
        "universal":        ["Sun", "Jupiter", "Saturn"],
        "axis_weights":     {"Medium_Coeli": 1.0, "Ascendant": 0.85, 2: 0.75},
        "primary_weight":   3.0,
        "secondary_weight": 1.2,
        "universal_weight": 1.2,
    },
    "relocation": {
        "primary_houses":   [4],
        "secondary_houses": [9],
        "universal":        ["Moon", "Uranus"],
        "axis_weights":     {"Imum_Coeli": 1.0, "Ascendant": 0.9, 9: 0.8, "Medium_Coeli": 0.8},
        "primary_weight":   2.5,
        "secondary_weight": 1.5,
        "universal_weight": 1.0,
    },
    "loss": {
        "primary_houses":   [8],
        "secondary_houses": [12],
        "universal":        ["Saturn", "Pluto"],
        "axis_weights":     {"Ascendant": 1.0, "Medium_Coeli": 0.9, 8: 0.85, "Imum_Coeli": 0.75},
        "primary_weight":   3.0,
        "secondary_weight": 1.2,
        "universal_weight": 1.5,
    },
    "divorce": {
        "primary_houses":   [7],
        "secondary_houses": [12],
        "universal":        ["Mars", "Uranus", "Saturn"],
        "axis_weights":     {"Descendant": 1.0, "Ascendant": 0.95, "Medium_Coeli": 0.75, 12: 0.7},
        "primary_weight":   3.0,
        "secondary_weight": 1.0,
        "universal_weight": 1.2,
    },
    "financial_gain": {
        "primary_houses":   [2, 8],
        "secondary_houses": [10, 11],
        "universal":        ["Jupiter", "Venus", "Sun", "Pluto"],
        "axis_weights":     {2: 1.0, "Medium_Coeli": 0.9, "Ascendant": 0.85, 8: 0.8},
        "primary_weight":   3.0,
        "secondary_weight": 1.3,
        "universal_weight": 1.2,
    },
    "accident": {
        "primary_houses":   [1, 8],
        "secondary_houses": [6, 12],
        "universal":        ["Mars", "Uranus", "Saturn", "Pluto"],
        "axis_weights":     {"Ascendant": 1.0, 8: 0.85, "Medium_Coeli": 0.8, 6: 0.75},
        "primary_weight":   3.0,
        "secondary_weight": 1.2,
        "universal_weight": 1.4,
    },
    "death_family": {
        "primary_houses":   [4, 8],
        "secondary_houses": [10, 12],
        "universal":        ["Saturn", "Pluto", "Moon", "Sun"],
        "axis_weights":     {"Imum_Coeli": 1.0, "Medium_Coeli": 0.9, "Ascendant": 0.85, 8: 0.85},
        "primary_weight":   3.0,
        "secondary_weight": 1.2,
        "universal_weight": 1.4,
    },
    "other": {
        "primary_houses":   [1, 10],
        "secondary_houses": [],
        "universal":        ["Sun", "Moon"],
        "primary_weight":   2.0,
        "secondary_weight": 1.0,
        "universal_weight": 0.8,
    },
    # Универсальный fallback
    "_default": {
        "primary_houses":   [1, 10],
        "secondary_houses": [],
        "universal":        ["Sun", "Moon"],
        "primary_weight":   2.0,
        "secondary_weight": 1.0,
        "universal_weight": 0.8,
    },
}

# Коэффициент штрафа за шум: если у кандидата нет ни одного ключевого аспекта
# (т.е. управитель первичного дома не задействован), балл умножается на NOISE_PENALTY.
NOISE_PENALTY: float = 0.25


# ─────────────────────────────────────────────────────────────────────────────
#  Вспомогательные функции
# ─────────────────────────────────────────────────────────────────────────────

def _time_to_minutes(t_str: str) -> int:
    try:
        h, m = map(int, t_str.split(":"))
        return h * 60 + m
    except Exception:
        return 0


def _check_aspect(pos_a: float, pos_b: float, aspects: List[Dict], max_orb: float) -> Optional[Tuple[Dict, float]]:
    """
    Проверяет, есть ли между двумя позициями хотя бы один аспект из списка.
    Возвращает (aspect_dict, orb) первого найденного совпадения или None.
    """
    diff = abs(pos_a - pos_b)
    if diff > 180.0:
        diff = 360.0 - diff
    for asp in aspects:
        orb = abs(diff - asp["angle"])
        if orb <= max_orb:
            return asp, orb
    return None


_ANGLE_POINTS = {"Ascendant", "Medium_Coeli", "Descendant", "Imum_Coeli"}


def _extract_house_occupants(
    minute_cusps: Dict[int, float],
    planet_map: Dict[str, float],
) -> Dict[int, List[str]]:
    """
    Определяет, какие из 10 основных планет стоят в каждом доме для конкретной минуты,
    с учётом классического правила 5° перед следующим куспидом.
    """
    occupants: Dict[int, List[str]] = {h: [] for h in range(1, 13)}
    if len(minute_cusps) < 12:
        return occupants
    for p_name, pos in planet_map.items():
        if p_name in _ANGLE_POINTS or p_name not in CORE_PLANETS:
            continue
        p_lon = float(pos) % 360.0
        for h in range(1, 13):
            next_h = 1 if h == 12 else h + 1
            c_curr = minute_cusps.get(h)
            c_next = minute_cusps.get(next_h)
            if c_curr is None or c_next is None:
                continue
            span = (float(c_next) - float(c_curr)) % 360.0
            rel = (p_lon - float(c_curr)) % 360.0
            if rel < span:
                dist_to_next = (float(c_next) - p_lon) % 360.0
                target_h = next_h if (0.0 <= dist_to_next <= HOUSE_CUSP_5DEG_RULE and dist_to_next < span) else h
                occupants[target_h].append(p_name)
                break
    return occupants


def build_strict_targets(
    event_type: str,
    minute_rulers: Dict[int, Any],
    planet_map: Dict[str, float],
    house_occupants: Optional[Dict[int, List[str]]] = None,
) -> Tuple[List[Dict], List[str]]:
    """
    Строит список целей (planet_name, natal_pos, weight, is_primary)
    по EVENT_MATRIX: соуправители нужных домов + планеты в этих домах + универсальные маркеры.
    Строго ограничен 10 основными планетами (CORE_PLANETS).
    """
    schema = EVENT_MATRIX.get(event_type, EVENT_MATRIX["_default"])
    targets: List[Dict] = []
    seen: Dict[str, float] = {}      # name → max weight
    primary_planets: List[str] = []

    def _add(name: Optional[str], weight: float, is_primary: bool):
        if not name or name not in CORE_PLANETS or name not in planet_map:
            return
        if name not in seen or weight > seen[name]:
            seen[name] = weight
        if is_primary and name not in primary_planets:
            primary_planets.append(name)

    # Первичные дома — соуправители (классика + современность) и планеты в доме
    for house_num in schema["primary_houses"]:
        raw_rulers = minute_rulers.get(house_num)
        ruler_list = raw_rulers if isinstance(raw_rulers, (list, tuple)) else [raw_rulers]
        for ruler in ruler_list:
            _add(ruler, schema["primary_weight"], is_primary=True)
        if house_occupants:
            occ_weight = max(schema["secondary_weight"], round(schema["primary_weight"] * 0.72, 2))
            for occ_planet in house_occupants.get(house_num, ()):
                _add(occ_planet, occ_weight, is_primary=False)

    # Вторичные дома — соуправители и планеты в доме
    for house_num in schema["secondary_houses"]:
        raw_rulers = minute_rulers.get(house_num)
        ruler_list = raw_rulers if isinstance(raw_rulers, (list, tuple)) else [raw_rulers]
        for ruler in ruler_list:
            _add(ruler, schema["secondary_weight"], is_primary=False)
        if house_occupants:
            occ_weight = max(1.0, round(schema["secondary_weight"] * 0.85, 2))
            for occ_planet in house_occupants.get(house_num, ()):
                _add(occ_planet, occ_weight, is_primary=False)

    # Универсальные маркеры
    for planet in schema["universal"]:
        _add(planet, schema["universal_weight"], is_primary=False)

    for name, weight in seen.items():
        targets.append({
            "name":       name,
            "abs_pos":    planet_map[name],
            "weight":     weight,
            "is_primary": name in primary_planets,
        })

    return targets, primary_planets


# ─────────────────────────────────────────────────────────────────────────────
#  Генератор сетки домов (1440 минут или заданное окно)
# ─────────────────────────────────────────────────────────────────────────────

def _resolve_rectification_house_system(lat: float, preferred_system: Optional[str]) -> tuple[str, str, bool]:
    """
    Нормализует систему домов и автоматически переключает северные карты (> 60°)
    на Равнодомную от Асцендента ('E'), сохраняя ручной выбор ('E' или 'W').
    """
    requested = str(preferred_system or "P").strip().upper()
    if requested == "A":
        requested = "E"
    if requested not in {"P", "W", "K", "R", "E"}:
        requested = "P"

    is_polar = abs(float(lat)) > 60.0
    if is_polar and requested not in {"E", "W"}:
        return requested, "E", True
    return requested, requested, False


def _build_curve_buckets(
    score_by_minute: Dict[int, float],
    start_min: int,
    end_min: int,
    step_minutes: int = 30,
) -> List[Dict[str, Any]]:
    """Агрегирует поминутные баллы в грубые 30-минутные бакеты (максимум внутри окна)."""
    start_clamped = max(0, min(1439, start_min))
    end_clamped = min(1439, max(start_clamped, end_min))
    first_bucket = (start_clamped // step_minutes) * step_minutes
    # Если конец окна (напр. 18:00 = 1080) попадает ровно на границу бакета,
    # включаем граничную минуту в последний бакет 17:30–18:00, не плодя лишний 18:00–18:30.
    exact_boundary_end = end_clamped > first_bucket and (end_clamped % step_minutes == 0)

    buckets: List[Dict[str, Any]] = []
    b_start = first_bucket
    while (b_start < end_clamped) if exact_boundary_end else (b_start <= end_clamped):
        next_boundary = b_start + step_minutes
        if exact_boundary_end and next_boundary == end_clamped:
            b_end_inclusive = end_clamped
        else:
            b_end_inclusive = min(end_clamped, next_boundary - 1)
        label_end_hh, label_end_mm = (
            (23, 59) if next_boundary >= 1440 else (next_boundary // 60, next_boundary % 60)
        )
        window_label = f"{b_start // 60:02d}:{b_start % 60:02d}–{label_end_hh:02d}:{label_end_mm:02d}"

        max_score = 0.0
        for m in range(b_start, b_end_inclusive + 1):
            val = score_by_minute.get(m, 0.0)
            if val > max_score:
                max_score = val

        buckets.append({
            "window_label": window_label,
            "score": round(max_score, 1),
        })
        b_start += step_minutes

    return buckets


def _build_timeline_curve(
    score_by_minute: Dict[int, float],
    start_min: int,
    end_min: int,
    kept_peaks_by_minute: Dict[int, str],
) -> List[Dict[str, Any]]:
    """
    Строит детализированную кривую вероятности для интерактивного графика в ЛК
    (шаг 5 мин для интервала до 8 часов, иначе 10 мин).
    """
    start_clamped = max(0, min(1439, start_min))
    end_clamped = min(1439, max(start_clamped, end_min))
    window_minutes = max(1, end_clamped - start_clamped + 1)
    step_minutes = 5 if window_minutes <= 480 else 10

    first_bucket = (start_clamped // step_minutes) * step_minutes
    exact_boundary_end = end_clamped > first_bucket and (end_clamped % step_minutes == 0)

    curve: List[Dict[str, Any]] = []
    b_start = first_bucket
    while (b_start < end_clamped) if exact_boundary_end else (b_start <= end_clamped):
        next_boundary = b_start + step_minutes
        if exact_boundary_end and next_boundary == end_clamped:
            b_end_inclusive = end_clamped
        else:
            b_end_inclusive = min(end_clamped, next_boundary - 1)

        eff_start = max(start_clamped, b_start)
        eff_end = min(end_clamped, b_end_inclusive)
        if eff_end < eff_start:
            b_start += step_minutes
            continue

        max_score = -1.0
        peak_min = eff_start
        matched_hyp_time: Optional[str] = None
        for m in range(eff_start, eff_end + 1):
            val = score_by_minute.get(m, 0.0)
            if val > max_score:
                max_score = val
                peak_min = m
            if m in kept_peaks_by_minute and matched_hyp_time is None:
                matched_hyp_time = kept_peaks_by_minute[m]

        curve.append({
            "minute": peak_min,
            "time": f"{peak_min // 60:02d}:{peak_min % 60:02d}",
            "start_time": f"{eff_start // 60:02d}:{eff_start % 60:02d}",
            "end_time": f"{eff_end // 60:02d}:{eff_end % 60:02d}",
            "score": round(max(0.0, max_score), 1),
            "hypothesis_time": matched_hyp_time,
        })
        b_start += step_minutes

    return curve


def _build_single_minute_grid(
    y: int,
    m: int,
    d: int,
    minute: int,
    local_tz: Any,
    lat: float,
    lon: float,
    house_sys_byte: bytes,
) -> Optional[Dict[str, Any]]:
    hh = minute // 60
    mm = minute % 60
    local_dt = local_tz.localize(datetime.datetime(y, m, d, hh, mm, 0))
    utc_dt = local_dt.astimezone(pytz.utc)

    jd = swe.julday(
        utc_dt.year, utc_dt.month, utc_dt.day,
        utc_dt.hour + utc_dt.minute / 60.0 + utc_dt.second / 3600.0,
    )
    try:
        cusps, ascmc = swe.houses(jd, lat, lon, house_sys_byte)
    except Exception:
        return None

    rulers: Dict[int, List[str]] = {}
    for i, c_pos in enumerate(cusps[:12]):
        sign_id = int(c_pos // 30) % 12
        sign_name = SIGNS_SHORT[sign_id]
        rulers[i + 1] = SIGN_CO_RULERS.get(sign_name, [SIGN_RULERS.get(sign_name, "Sun")])

    asc = ascmc[0]
    mc = ascmc[1]
    cusp_map = {i + 1: float(c_pos) for i, c_pos in enumerate(cusps[:12])}
    return {
        "minute": minute,
        "time": f"{hh:02d}:{mm:02d}",
        "Ascendant": asc,
        "Medium_Coeli": mc,
        "Descendant": (asc + 180.0) % 360.0,
        "Imum_Coeli": (mc + 180.0) % 360.0,
        "rulers": rulers,
        "cusps": cusp_map,
    }


def generate_window_grids(natal_inp: BirthInput, start_min: int, end_min: int) -> List[Dict[str, Any]]:
    """
    Для каждой минуты окна [start_min, end_min] вычисляет:
    - ASC, MC, DSC, IC
    - динамических управителей всех 12 куспидов
    """
    y, m, d = parse_ymd(natal_inp.date)
    tz_str = tz_to_pytz(str(natal_inp.tz))
    local_tz = pytz.timezone(tz_str)
    lat = float(natal_inp.lat)
    lon = float(natal_inp.lon)

    _, effective_hs, _ = _resolve_rectification_house_system(lat, natal_inp.house_system)
    house_sys_byte = effective_hs.encode("ascii")

    end_min = min(1439, max(start_min, end_min))
    grid = []

    for minute in range(start_min, end_min + 1):
        entry = _build_single_minute_grid(y, m, d, minute, local_tz, lat, lon, house_sys_byte)
        if entry is not None:
            grid.append(entry)

    return grid


def _compute_luminary_interpolation(natal_inp: BirthInput) -> Dict[str, Tuple[float, float]]:
    """
    Вычисляет позиции Луны и Солнца на локальные 00:00 и 24:00 даты рождения (2 вызова эфемерид)
    для линейной интерполяции истинной долготы на каждую проверяемую минуту суток (< 0.02°).
    """
    try:
        y, m, d = parse_ymd(natal_inp.date)
        tz_str = tz_to_pytz(str(natal_inp.tz))
        local_tz = pytz.timezone(tz_str)
        local_midnight = local_tz.localize(datetime.datetime(y, m, d, 0, 0, 0))
        utc_midnight = local_midnight.astimezone(pytz.utc)
        jd_00 = swe.julday(
            utc_midnight.year,
            utc_midnight.month,
            utc_midnight.day,
            utc_midnight.hour + utc_midnight.minute / 60.0 + utc_midnight.second / 3600.0,
        )
        jd_24 = jd_00 + 1.0
        flags = swe.FLG_SWIEPH

        out: Dict[str, Tuple[float, float]] = {}
        for body_name, body_id in (("Moon", swe.MOON), ("Sun", swe.SUN)):
            pos_00 = float(swe.calc_ut(jd_00, body_id, flags)[0][0])
            pos_24 = float(swe.calc_ut(jd_24, body_id, flags)[0][0])
            daily_speed = (pos_24 - pos_00) % 360.0
            out[body_name] = (pos_00, daily_speed)
        return out
    except Exception:
        return {}


def _compute_event_transits(target_date_str: str) -> Dict[str, float]:
    """
    Один раз до цикла по минутам вычисляет эклиптические долготы 5 медленных
    планет (Jupiter, Saturn, Uranus, Neptune, Pluto) на 12:00 UTC даты события.
    """
    try:
        ty, tm, td = parse_ymd(target_date_str)
        jd_tr = swe.julday(ty, tm, td, 12.0)
        flags = swe.FLG_SWIEPH
        return {
            pname: float(swe.calc_ut(jd_tr, body_id, flags)[0][0]) % 360.0
            for pname, body_id in SLOW_TRANSIT_PLANETS
        }
    except Exception:
        return {}


# ─────────────────────────────────────────────────────────────────────────────
#  Главная функция
# ─────────────────────────────────────────────────────────────────────────────

def _prepare_events(
    natal_inp: BirthInput,
    events: List[Dict[str, Any]],
    mode: str,
) -> List[Dict[str, Any]]:
    prepared: List[Dict[str, Any]] = []
    for ev in events:
        try:
            arc_deg, _ = calculate_direction_arc(natal_inp, ev["target_date"], mode=mode)
            transit_positions = _compute_event_transits(ev["target_date"])
            prepared.append({
                "event":             ev,
                "arc_deg":           arc_deg,
                "weight":            float(ev.get("weight", 1.0)),
                "event_type":        ev["event_type"],
                "transit_positions": transit_positions,
            })
        except Exception as exc:
            print(f"[RECTIFY] Ошибка расчёта дуги для {ev.get('target_date')}: {exc}")
    return prepared


def _evaluate_grid_against_events(
    grid: Dict[str, Any],
    base_planet_map: Dict[str, float],
    prepared_events: List[Dict[str, Any]],
    mode: str,
    max_orb: float,
    lum_interp: Dict[str, Tuple[float, float]],
    base_sun_12: Optional[float],
    hs_used: str = "P",
) -> Optional[Dict[str, Any]]:
    minute_rulers = grid["rulers"]
    minute_cusps = grid.get("cusps") or {}
    t_frac = float(grid["minute"]) / 1440.0
    skip_intermediate_cusps = hs_used in ("W", "E")

    minute_planet_map = {k: v for k, v in base_planet_map.items() if k in CORE_PLANETS}
    if "Moon" in lum_interp:
        m0, ms = lum_interp["Moon"]
        minute_planet_map["Moon"] = (m0 + ms * t_frac) % 360.0
    if "Sun" in lum_interp:
        s0, ss = lum_interp["Sun"]
        minute_planet_map["Sun"] = (s0 + ss * t_frac) % 360.0

    house_occupants = _extract_house_occupants(minute_cusps, minute_planet_map)
    dir_raw_total = 0.0
    tr_raw_total = 0.0
    dir_matches: List[Dict[str, Any]] = []
    tr_matches: List[Dict[str, Any]] = []
    had_key_hit = False
    matched_dir_events: set[int] = set()
    matched_tr_events: set[int] = set()

    for ev_idx, prep in enumerate(prepared_events):
        ev_type = prep["event_type"]
        arc_deg = prep["arc_deg"]
        ev_weight = prep["weight"]

        schema = EVENT_MATRIX.get(ev_type, EVENT_MATRIX["_default"])
        raw_axis_weights = schema.get("axis_weights")
        if isinstance(raw_axis_weights, dict) and raw_axis_weights:
            axis_weights = raw_axis_weights
        else:
            axis_weights = {"Ascendant": 1.0, "Medium_Coeli": 1.0}
            for h_num in schema["primary_houses"]:
                if h_num not in (1, 10):
                    axis_weights[h_num] = 0.7

        axis_specs: List[Tuple[str, float, float, str]] = []
        for ax_key, ax_w in axis_weights.items():
            if ax_key in ("Ascendant", "Medium_Coeli", "Descendant", "Imum_Coeli"):
                ax_pos = grid.get(ax_key)
                if ax_pos is None:
                    continue
                axis_id = "ASC_DSC" if ax_key in ("Ascendant", "Descendant") else "MC_IC"
                eff_ax_w = max(float(ax_w), 0.95) if (skip_intermediate_cusps and ax_key == "Ascendant") else float(ax_w)
                axis_specs.append((ax_key, float(ax_pos), eff_ax_w, axis_id))
            elif isinstance(ax_key, int):
                # В Whole Sign и Equal не дублируем углы через производные куспиды H2–H12 (напр. H5 = ASC + 120°)
                if skip_intermediate_cusps and ax_key not in (1, 4, 7, 10):
                    continue
                ax_pos = minute_cusps.get(ax_key)
                if ax_pos is None:
                    continue
                if ax_key == 1:
                    ax_label, axis_id = "Ascendant", "ASC_DSC"
                elif ax_key == 10:
                    ax_label, axis_id = "Medium_Coeli", "MC_IC"
                elif ax_key == 7:
                    ax_label, axis_id = "Descendant", "ASC_DSC"
                elif ax_key == 4:
                    ax_label, axis_id = "Imum_Coeli", "MC_IC"
                else:
                    ax_label, axis_id = f"Cusp {ax_key}", f"H{ax_key}"
                axis_specs.append((ax_label, float(ax_pos), float(ax_w), axis_id))

        targets, _ = build_strict_targets(
            ev_type,
            minute_rulers,
            minute_planet_map,
            house_occupants=house_occupants,
        )

        best_by_pair: Dict[Tuple[str, str], Dict[str, Any]] = {}

        for target in targets:
            p_name = target["name"]
            nat_pos = target["abs_pos"]
            t_weight = target["weight"]
            is_prim = target["is_primary"]
            dir_planet = (nat_pos + arc_deg) % 360.0

            for ax_label, ax_pos, ax_w, axis_id in axis_specs:
                pair_key = (axis_id, p_name)

                dir_axis = (ax_pos + arc_deg) % 360.0
                res_a = _check_aspect(dir_axis, nat_pos, ALL_ASPECTS, max_orb)
                if res_a:
                    asp, orb = res_a
                    hit = _gaussian_orb_weight(orb, GAUSS_SIGMA) * asp["weight"] * t_weight * ev_weight * ax_w
                    prev = best_by_pair.get(pair_key)
                    if prev is None or hit > prev["score"]:
                        best_by_pair[pair_key] = {
                            "event_type":  ev_type,
                            "target_date": prep["event"]["target_date"],
                            "directed":    f"Dir {ax_label}",
                            "natal":       f"Nat {p_name}",
                            "aspect":      asp["name"],
                            "arc_deg":     round(arc_deg, 3),
                            "orb":         round(orb, 4),
                            "score":       round(hit, 4),
                            "key":         is_prim,
                            "layer":       "direction",
                        }

                res_b = _check_aspect(dir_planet, ax_pos, ALL_ASPECTS, max_orb)
                if res_b:
                    asp, orb = res_b
                    hit = _gaussian_orb_weight(orb, GAUSS_SIGMA) * asp["weight"] * t_weight * ev_weight * ax_w * 0.85
                    prev = best_by_pair.get(pair_key)
                    if prev is None or hit > prev["score"]:
                        best_by_pair[pair_key] = {
                            "event_type":  ev_type,
                            "target_date": prep["event"]["target_date"],
                            "directed":    f"Dir {p_name}",
                            "natal":       f"Nat {ax_label}",
                            "aspect":      asp["name"],
                            "arc_deg":     round(arc_deg, 3),
                            "orb":         round(orb, 4),
                            "score":       round(hit, 4),
                            "key":         is_prim,
                            "layer":       "direction",
                        }

        event_hits = sorted(best_by_pair.values(), key=lambda x: x["score"], reverse=True)
        if event_hits:
            raw_ev_score = event_hits[0]["score"] + (0.25 * event_hits[1]["score"] if len(event_hits) > 1 else 0.0)
            # Приводим дирекции к одной шкале с транзитами (~0..1.25 * ev_weight),
            # чтобы primary_weight=3.0 не подавлял вклад реальных транзитов.
            dir_scale_denom = max(1.0, float(schema["primary_weight"]))
            norm_ev_score = raw_ev_score / dir_scale_denom
            dir_raw_total += norm_ev_score
            if norm_ev_score >= 0.25 * min(1.0, ev_weight):
                matched_dir_events.add(ev_idx)
            top_ev_hits = event_hits[:2]
            if any(h["key"] for h in top_ev_hits):
                had_key_hit = True
            dir_matches.extend(top_ev_hits)

        tr_positions = prep.get("transit_positions") or {}
        if tr_positions:
            tr_points: List[Tuple[str, float, str, float]] = [
                ("Ascendant", float(grid["Ascendant"]), "ASC_DSC", 1.0),
                ("Medium_Coeli", float(grid["Medium_Coeli"]), "MC_IC", 1.0),
            ]
            profile_cusp_candidates = (
                []
                if skip_intermediate_cusps
                else [
                    h for h in (schema["primary_houses"] + schema["secondary_houses"]) if h not in (1, 4, 7, 10)
                ]
            )
            if profile_cusp_candidates:
                ph = profile_cusp_candidates[0]
                ph_pos = minute_cusps.get(ph)
                if ph_pos is not None:
                    if ph == 7:
                        ph_label, ph_axis_id = "Descendant", "ASC_DSC"
                    elif ph == 4:
                        ph_label, ph_axis_id = "Imum_Coeli", "MC_IC"
                    else:
                        ph_label, ph_axis_id = f"Cusp {ph}", f"H{ph}"
                    tr_points.append((ph_label, float(ph_pos), ph_axis_id, 0.85))

            best_tr_by_pair: Dict[Tuple[str, str], Dict[str, Any]] = {}
            for tr_planet, tr_pos in tr_positions.items():
                for pt_label, pt_pos, pt_axis_id, pt_weight in tr_points:
                    res_tr = _check_aspect(tr_pos, pt_pos, TRANSIT_ASPECTS, TRANSIT_MAX_ORB)
                    if res_tr:
                        asp, orb = res_tr
                        tr_hit = _gaussian_orb_weight(orb, TRANSIT_GAUSS_SIGMA) * asp["weight"] * ev_weight * pt_weight
                        pair_key = (pt_axis_id, tr_planet)
                        prev_tr = best_tr_by_pair.get(pair_key)
                        if prev_tr is None or tr_hit > prev_tr["score"]:
                            best_tr_by_pair[pair_key] = {
                                "event_type":  ev_type,
                                "target_date": prep["event"]["target_date"],
                                "directed":    f"Tr {tr_planet}",
                                "natal":       f"Nat {pt_label}",
                                "aspect":      asp["name"],
                                "orb":         round(orb, 4),
                                "score":       round(tr_hit, 4),
                                "key":         False,
                                "layer":       "transit",
                            }

            tr_hits = sorted(best_tr_by_pair.values(), key=lambda x: x["score"], reverse=True)
            if tr_hits:
                tr_ev_score = tr_hits[0]["score"] + (0.25 * tr_hits[1]["score"] if len(tr_hits) > 1 else 0.0)
                tr_raw_total += tr_ev_score
                if tr_ev_score >= 0.25 * min(1.0, ev_weight):
                    matched_tr_events.add(ev_idx)
                tr_matches.extend(tr_hits[:2])

    if dir_raw_total > 0 and not had_key_hit:
        dir_raw_total *= NOISE_PENALTY
        for m in dir_matches:
            m["noise_penalty"] = True

    total_ev_cnt = len(prepared_events)
    matched_dir_cnt = len(matched_dir_events)
    if matched_dir_cnt >= total_ev_cnt:
        dir_cov_mult = 1.0
    elif matched_dir_cnt == total_ev_cnt - 1:
        dir_cov_mult = 0.55
    else:
        dir_cov_mult = 0.20

    matched_tr_cnt = len(matched_tr_events)
    tr_cov_ratio = matched_tr_cnt / total_ev_cnt if total_ev_cnt > 0 else 0.0
    if matched_tr_cnt >= total_ev_cnt:
        tr_cov_mult = 1.0
    elif (total_ev_cnt >= 2 and matched_tr_cnt == total_ev_cnt - 1) or tr_cov_ratio >= 0.65:
        tr_cov_mult = 0.60
    else:
        tr_cov_mult = 0.20

    dir_total = dir_raw_total * dir_cov_mult
    tr_total = tr_raw_total * tr_cov_mult
    total_score = 0.65 * dir_total + 0.35 * tr_total

    dir_matches.sort(key=lambda x: x["score"], reverse=True)
    tr_matches.sort(key=lambda x: x["score"], reverse=True)
    all_matches = dir_matches + tr_matches
    all_matches.sort(key=lambda x: (0 if x.get("layer") == "direction" else 1, -x["score"]))

    matched_ev_cnt = len(matched_dir_events | matched_tr_events)
    coverage_ratio = matched_ev_cnt / total_ev_cnt if total_ev_cnt > 0 else 0.0

    return {
        "minute":               grid["minute"],
        "time":                 grid["time"],
        "Ascendant":            round(grid["Ascendant"], 4),
        "Medium_Coeli":         round(grid["Medium_Coeli"], 4),
        "Descendant":           round(grid["Descendant"], 4),
        "Imum_Coeli":           round(grid["Imum_Coeli"], 4),
        "ascendant_sign":       lon_to_sign(grid["Ascendant"]),
        "asc_sign":             lon_to_sign(grid["Ascendant"]),
        "mc_sign":              lon_to_sign(grid["Medium_Coeli"]),
        "total_score":          round(total_score, 4),
        "raw_score":            round(total_score, 4),
        "dir_score":            round(dir_total, 4),
        "transit_score":        round(tr_total, 4),
        "rank_score":           round(total_score, 4),
        "matched_events_count": matched_ev_cnt,
        "matched_dir_count":    matched_dir_cnt,
        "matched_tr_count":     matched_tr_cnt,
        "total_events_count":   total_ev_cnt,
        "coverage_ratio":       round(coverage_ratio, 2),
        "had_key_hit":          had_key_hit,
        "matches":              all_matches,
    }


def _cluster_peaks_nms(
    minute_scores: List[Dict[str, Any]],
    score_by_minute: Dict[int, float],
    min_gap_min: int = MIN_PEAK_GAP_MIN,
    max_peaks: int = MAX_CLUSTERED_HYPOTHESES,
) -> Tuple[List[Dict[str, Any]], Dict[int, str]]:
    """
    Non-Maximum Suppression: оставляет не более max_peaks действительно разных гипотез
    с минимальным интервалом >= min_gap_min минут, добавляя диапазон кластера cluster_range.
    """
    ordered = sorted(
        minute_scores,
        key=lambda x: (float(x.get("score") or 0.0), float(x.get("total_score") or 0.0)),
        reverse=True,
    )
    kept: List[Dict[str, Any]] = []
    kept_minutes: List[int] = []
    kept_by_minute: Dict[int, str] = {}

    for entry in ordered:
        m_min = entry.get("_minute_int")
        if not isinstance(m_min, int):
            m_min = _time_to_minutes(str(entry.get("time") or "00:00"))
        if any(abs(m_min - km) < min_gap_min for km in kept_minutes):
            continue

        peak_score = float(entry.get("score") or 0.0)
        plateau_floor = max(1.0, peak_score * 0.75)
        lo = m_min
        while (m_min - lo) < 5 and score_by_minute.get(lo - 1, 0.0) >= plateau_floor:
            lo -= 1
        hi = m_min
        while (hi - m_min) < 5 and score_by_minute.get(hi + 1, 0.0) >= plateau_floor:
            hi += 1

        cluster_range = (
            f"{lo // 60:02d}:{lo % 60:02d}–{hi // 60:02d}:{hi % 60:02d}"
            if hi > lo
            else f"{lo // 60:02d}:{lo % 60:02d}"
        )

        cleaned = dict(entry)
        cleaned.pop("_minute_int", None)
        cleaned["cluster_range"] = cluster_range
        kept.append(cleaned)
        kept_minutes.append(m_min)
        kept_by_minute[m_min] = str(cleaned["time"])

        if len(kept) >= max_peaks:
            break

    return kept, kept_by_minute


def calculate_rectification(
    natal_inp:     BirthInput,
    natal_planets: List[Dict[str, Any]],
    natal_houses:  List[Dict[str, Any]],   # совместимость с вызывающим кодом
    events:        List[Dict[str, Any]],
    ai_signatures: Optional[Dict[str, List[Dict[str, Any]]]] = None,
    mode:          str   = "symbolic",
    max_orb:       float = 1.0,
    start_time:    str   = "00:00",
    end_time:      str   = "23:59",
) -> Dict[str, Any]:
    """
    Двухслойный матричный скоринг:
      1. Символические дирекции / Solar Arc с гауссовым весом орбиса,
         дедупликацией по (axis_id, planet) и защитой от стеллиум-инфляции.
      2. Реальные транзиты медленных планет (Jupiter–Pluto) на дату события
         к ASC, MC и главному профильному куспиду события.
    """
    planet_map = {
        p["name"]: p["abs_pos"]
        for p in natal_planets
        if "abs_pos" in p and p.get("name") in CORE_PLANETS
    }
    start_min  = _time_to_minutes(start_time)
    end_min    = _time_to_minutes(end_time)
    hs_requested, hs_used, hs_auto_switched = _resolve_rectification_house_system(
        float(natal_inp.lat), natal_inp.house_system
    )

    prepared_events = _prepare_events(natal_inp, events, mode)

    if not prepared_events:
        return {
            "meta": {
                "type": "rectification_strict",
                "scoring_model": SCORING_MODEL_VERSION,
                "house_system_requested": hs_requested,
                "house_system_used": hs_used,
                "house_system_auto_switched": hs_auto_switched,
            },
            "top_hypotheses": [],
            "curve_buckets": _build_curve_buckets({}, start_min, end_min),
            "timeline_curve": _build_timeline_curve({}, start_min, end_min, {}),
        }

    lum_interp = _compute_luminary_interpolation(natal_inp)
    base_sun_12 = planet_map.get("Sun")
    daily_grids = generate_window_grids(natal_inp, start_min, end_min)
    minute_scores: List[Dict] = []

    for grid in daily_grids:
        evaluated = _evaluate_grid_against_events(
            grid=grid,
            base_planet_map=planet_map,
            prepared_events=prepared_events,
            mode=mode,
            max_orb=max_orb,
            lum_interp=lum_interp,
            base_sun_12=base_sun_12,
            hs_used=hs_used,
        )
        if evaluated and evaluated["total_score"] > 0:
            minute_scores.append(evaluated)

    minute_scores.sort(key=lambda x: x["rank_score"], reverse=True)

    window_minutes = max(1, end_min - start_min + 1)
    total_events_cnt = len(prepared_events)
    is_wide_window_low_events = window_minutes >= 720 and total_events_cnt <= 3

    score_by_minute: Dict[int, float] = {}
    top_matched_events_cnt = 0
    top_coverage_ratio = 0.0

    if minute_scores:
        top_entry = minute_scores[0]
        top_rank = top_entry["rank_score"]
        top_matched_events_cnt = int(top_entry.get("matched_events_count") or 0)
        top_coverage_ratio = float(top_entry.get("coverage_ratio") or 0.0)

        if is_wide_window_low_events:
            wide_ceiling = 76.0 if total_events_cnt <= 2 else 84.0
        else:
            wide_ceiling = 98.0 if total_events_cnt >= 5 else 95.0

        for m in minute_scores:
            m_cov = float(m.get("coverage_ratio") or 0.0)
            m_ceiling = min(wide_ceiling, round(98.0 * m_cov, 1)) if m_cov < 1.0 else wide_ceiling
            rel = min(1.0, (m["rank_score"] / top_rank)) if top_rank > 0 else 0.0
            honest_score = round(rel * m_ceiling, 1)

            m["score"] = honest_score
            m.pop("rank_score", None)
            minute_idx = m.pop("minute", None)
            if isinstance(minute_idx, int):
                score_by_minute[minute_idx] = honest_score
                m["_minute_int"] = minute_idx

    clustered_hypotheses, kept_by_minute = _cluster_peaks_nms(
        minute_scores=minute_scores,
        score_by_minute=score_by_minute,
        min_gap_min=MIN_PEAK_GAP_MIN,
        max_peaks=MAX_CLUSTERED_HYPOTHESES,
    )
    curve_buckets = _build_curve_buckets(score_by_minute, start_min, end_min)
    timeline_curve = _build_timeline_curve(score_by_minute, start_min, end_min, kept_by_minute)

    top2_gap_pct: Optional[float] = None
    is_close_hypotheses = False
    if len(clustered_hypotheses) >= 2:
        s1 = float(clustered_hypotheses[0].get("score") or 0.0)
        s2 = float(clustered_hypotheses[1].get("score") or 0.0)
        top2_gap_pct = round(max(0.0, s1 - s2), 1)
        gap_ratio = (s1 - s2) / s1 if s1 > 0 else 0.0
        is_close_hypotheses = top2_gap_pct < 5.0 or gap_ratio < 0.05

    return {
        "meta": {
            "type":                       "rectification_strict",
            "scoring_model":              SCORING_MODEL_VERSION,
            "target":                     natal_inp.name,
            "mode":                       mode,
            "max_orb":                    max_orb,
            "window":                     f"{start_time} – {end_time}",
            "window_minutes":             window_minutes,
            "events_processed":           total_events_cnt,
            "top_matched_events_count":   top_matched_events_cnt,
            "top_coverage_ratio":         top_coverage_ratio,
            "top2_gap_pct":               top2_gap_pct,
            "is_close_hypotheses":        is_close_hypotheses,
            "is_wide_window_low_events":  is_wide_window_low_events,
            "noise_penalty":              NOISE_PENALTY,
            "min_peak_gap_min":           MIN_PEAK_GAP_MIN,
            "house_system_requested":     hs_requested,
            "house_system_used":          hs_used,
            "house_system_auto_switched": hs_auto_switched,
        },
        "top_hypotheses": clustered_hypotheses,
        "curve_buckets":  curve_buckets,
        "timeline_curve": timeline_curve,
    }


def verify_rectification_minutes(
    natal_inp:       BirthInput,
    natal_planets:   List[Dict[str, Any]],
    candidate_times: List[str],
    events:          List[Dict[str, Any]],
    mode:            str = "symbolic",
    max_orb:         float = 1.0,
) -> Dict[str, Any]:
    """
    Быстрая точечная проверка конкретных минут рождения (без сканирования окна и LLM):
      - Режим 1: доводка ±5 мин (1 целевое время + все события)
      - Режим 2: проверка 1 контрольного события на списке найденных гипотез
    """
    planet_map = {
        p["name"]: p["abs_pos"]
        for p in natal_planets
        if "abs_pos" in p and p.get("name") in CORE_PLANETS
    }
    hs_requested, hs_used, hs_auto_switched = _resolve_rectification_house_system(
        float(natal_inp.lat), natal_inp.house_system
    )
    prepared_events = _prepare_events(natal_inp, events, mode)
    lum_interp = _compute_luminary_interpolation(natal_inp)
    base_sun_12 = planet_map.get("Sun")

    y, m, d = parse_ymd(natal_inp.date)
    tz_str = tz_to_pytz(str(natal_inp.tz))
    local_tz = pytz.timezone(tz_str)
    lat = float(natal_inp.lat)
    lon = float(natal_inp.lon)
    house_sys_byte = hs_used.encode("ascii")

    candidates_out: List[Dict[str, Any]] = []
    seen_times: set[str] = set()

    for raw_t in candidate_times[:10]:
        m_min = _time_to_minutes(str(raw_t or "12:00"))
        norm_time = f"{m_min // 60:02d}:{m_min % 60:02d}"
        if norm_time in seen_times:
            continue
        seen_times.add(norm_time)

        grid = _build_single_minute_grid(y, m, d, m_min, local_tz, lat, lon, house_sys_byte)
        if grid is None:
            continue

        evaluated = _evaluate_grid_against_events(
            grid=grid,
            base_planet_map=planet_map,
            prepared_events=prepared_events,
            mode=mode,
            max_orb=max_orb,
            lum_interp=lum_interp,
            base_sun_12=base_sun_12,
            hs_used=hs_used,
        )
        if evaluated is None:
            continue

        evaluated.pop("rank_score", None)
        evaluated.pop("minute", None)
        cov = float(evaluated.get("coverage_ratio") or 0.0)
        # Индикативный процент качества для точечной проверки одного/нескольких событий
        raw_total = float(evaluated.get("total_score") or 0.0)
        if prepared_events and raw_total > 0:
            approx_pct = round(min(98.0, max(12.0, (raw_total / max(1, len(prepared_events))) * 100.0 * (0.55 + 0.45 * cov))), 1)
        else:
            approx_pct = 0.0
        evaluated["score"] = approx_pct
        candidates_out.append(evaluated)

    return {
        "meta": {
            "scoring_model":              SCORING_MODEL_VERSION,
            "mode":                       mode,
            "max_orb":                    max_orb,
            "events_processed":           len(prepared_events),
            "house_system_requested":     hs_requested,
            "house_system_used":          hs_used,
            "house_system_auto_switched": hs_auto_switched,
        },
        "candidates": candidates_out,
    }
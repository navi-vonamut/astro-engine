import re
import time
from datetime import datetime
from functools import lru_cache
from typing import Optional
import pytz
import swisseph as swe

_get_pytz_tz = lru_cache(maxsize=256)(pytz.timezone)

_OFFSET_RE = re.compile(r"^(?:UTC|GMT)?\s*([+-])\s*(\d{1,2})(?::(\d{2})|\.(\d{1,2}))?$", re.IGNORECASE)
_BARE_FLOAT_RE = re.compile(r"^[+-]?\d{1,2}(?:\.\d+)?$")

def norm_date(s: str) -> str:
    """Приводит дату к стандарту YYYY-MM-DD"""
    s = (s or "").strip().replace("/", "-")
    return s

def tz_to_pytz(tz: str) -> str:
    """Конвертирует строковый таймзону (например, +03:00, +3, UTC+3) в формат pytz (Etc/GMT-3)"""
    tz = (tz or "").strip()
    if not tz: return "UTC"
    if "/" in tz and not tz.startswith(("+", "-")): return tz
    m = _OFFSET_RE.match(tz)
    if not m:
        try:
            pytz.timezone(tz)
            return tz
        except Exception:
            return "UTC"
    sign = m.group(1)
    hh = int(m.group(2))
    mm = int(m.group(3)) if m.group(3) else 0
    if mm != 0: return "UTC"
    if sign == "+": return f"Etc/GMT-{hh}"
    return f"Etc/GMT+{hh}"

def parse_ymd(date_str: str) -> tuple[int, int, int]:
    """Разбивает строку даты на год, месяц и день"""
    d = norm_date(date_str)
    y, m, day = d.split("-")
    return int(y), int(m), int(day)

def parse_hm(time_str: str) -> tuple[int, int]:
    """Разбивает строку времени на часы и минуты. При отсутствии или некорректном формате возвращает 12:00 (полдень)"""
    t = (time_str or "").strip()
    if not t or t.lower() in ("unknown", "none", "null", "undefined"):
        return 12, 0
    parts = t.split(":")
    try:
        if len(parts) == 1:
            h = int(parts[0])
            return (h if 0 <= h < 24 else 12), 0
        h = int(parts[0])
        m = int(parts[1])
        return (h if 0 <= h < 24 else 12), (m if 0 <= m < 60 else 0)
    except (ValueError, TypeError):
        return 12, 0

def get_house_for_degree(degree: float, houses: list[dict]) -> int:
    """Определяет, в какой дом попадает конкретный градус (0-360)"""
    deg = degree % 360
    for i in range(len(houses)):
        curr_h = houses[i]
        next_h = houses[(i + 1) % len(houses)]
        c1 = curr_h["abs_pos"]
        c2 = next_h["abs_pos"]
        if c1 > c2: 
            if deg >= c1 or deg < c2: return curr_h["house"]
        else:
            if c1 <= deg < c2: return curr_h["house"]
    return 1

def measure_time(func):
    """Декоратор для замера времени выполнения функции."""
    def wrapper(*args, **kwargs):
        start = time.time()
        result = func(*args, **kwargs)
        end = time.time()
        # print(f"[{func.__name__}] took {end - start:.4f} seconds") # Раскомментировать для дебага
        return result
    return wrapper

def parse_fixed_tz_offset_hours(tz_str: str) -> Optional[float]:
    """
    Если tz_str задан как фиксированный UTC-оффсет ('+03:00', '+05:30', 'UTC+3', '3.0', '5.5'),
    возвращает число часов смещения; для IANA-таймзон ('Europe/Moscow') возвращает None.
    """
    tz = (tz_str or "").strip()
    if not tz:
        return None
    if "/" in tz and not tz.startswith(("+", "-")):
        return None
    if tz.upper() in ("UTC", "GMT", "Z"):
        return 0.0
    m = _OFFSET_RE.match(tz)
    if m:
        sign = -1.0 if m.group(1) == "-" else 1.0
        hh = int(m.group(2))
        if m.group(3):
            mm = int(m.group(3))
            return round(sign * (hh + mm / 60.0), 4)
        if m.group(4):
            return round(sign * float(f"{hh}.{m.group(4)}"), 4)
        return float(sign * hh)
    if _BARE_FLOAT_RE.match(tz):
        try:
            val = float(tz)
            if -12.0 <= val <= 14.0:
                return round(val, 4)
        except ValueError:
            pass
    return None


def resolve_tz_offset_hours(tz_str: str, y: int, m: int, d: int, hh: int = 12, mm: int = 0) -> float:
    """
    Универсальное определение сдвига часов от UTC для заданной даты/времени:
    поддерживает как фиксированные оффсеты ('+03:00', '+05:30', 'UTC+3', '5.5'),
    так и исторические IANA-зоны ('Europe/Moscow').
    """
    fixed = parse_fixed_tz_offset_hours(tz_str)
    if fixed is not None:
        return fixed
    if tz_str:
        try:
            tz = _get_pytz_tz(str(tz_str).strip())
            dt_local = datetime(y, m, d, hh, mm, 0)
            dt_aware = tz.localize(dt_local)
            offset_duration = dt_aware.utcoffset()
            if offset_duration is not None:
                return round(offset_duration.total_seconds() / 3600.0, 4)
        except Exception as e:
            print(f"⚠️ Timezone Error ({tz_str}): {e}. Using UTC.")
    return 0.0


def get_utc_jd_from_input(inp) -> float:
    """Универсальный расчет Юлианского дня (UTC) из BirthInput с учетом IANA и фиксированного UTC-оффсета."""
    y, m, d = parse_ymd(inp.date)

    try:
        t_parts = str(inp.time or "12:00").split(':')
        h = int(t_parts[0])
        mn = int(t_parts[1]) if len(t_parts) > 1 else 0
        s = float(t_parts[2]) if len(t_parts) > 2 else 0.0
    except Exception:
        h, mn, s = 12, 0, 0.0

    offset_hours = resolve_tz_offset_hours(str(getattr(inp, "tz", "") or ""), y, m, d, h, mn)
    hour_decimal_local = h + (mn / 60.0) + (s / 3600.0)
    hour_decimal_utc = hour_decimal_local - offset_hours

    return swe.julday(y, m, d, hour_decimal_utc)


_POST_SOVIET_TZ_PREFIXES = (
    "Europe/Moscow", "Europe/Samara", "Europe/Kaliningrad", "Europe/Volgograd",
    "Europe/Saratov", "Europe/Kirov", "Europe/Astrakhan", "Europe/Ulyanovsk",
    "Europe/Kiev", "Europe/Kyiv", "Europe/Minsk", "Europe/Chisinau", "Europe/Riga",
    "Europe/Tallinn", "Europe/Vilnius", "Europe/Simferopol",
    "Asia/Yekaterinburg", "Asia/Omsk", "Asia/Novosibirsk", "Asia/Barnaul",
    "Asia/Tomsk", "Asia/Novokuznetsk", "Asia/Krasnoyarsk", "Asia/Irkutsk",
    "Asia/Chita", "Asia/Yakutsk", "Asia/Khandyga", "Asia/Vladivostok",
    "Asia/Ust-Nera", "Asia/Magadan", "Asia/Sakhalin", "Asia/Srednekolymsk",
    "Asia/Kamchatka", "Asia/Anadyr", "Asia/Almaty", "Asia/Qyzylorda",
    "Asia/Tashkent", "Asia/Bishkek", "Asia/Dushanbe", "Asia/Ashgabat",
    "Asia/Baku", "Asia/Tbilisi", "Asia/Yerevan",
)

_RU_SU_DST_WINDOWS = (
    ("1981-04-01", "1984-09-30"),
    ("1991-03-31", "1992-01-19"),
    ("2011-03-27", "2014-10-26"),
)


def parse_utc_override_value(raw_val: object) -> Optional[float]:
    if raw_val is None or isinstance(raw_val, bool):
        return None
    if isinstance(raw_val, (int, float)):
        val = round(float(raw_val), 2)
        return val if -12.0 <= val <= 14.0 else None
    return parse_fixed_tz_offset_hours(str(raw_val))


def format_fixed_offset_str(offset_hours: float) -> str:
    sign = "-" if offset_hours < 0 else "+"
    total_mins = int(round(abs(offset_hours) * 60))
    hh, mm = divmod(total_mins, 60)
    return f"{sign}{hh:02d}:{mm:02d}"


def check_tz_warning(date_str: str, lat: float = 0.0, lon: float = 0.0, tz_str: Optional[str] = None) -> bool:
    if abs(float(lat or 0.0)) >= 60.0:
        return True
    clean_d = norm_date(date_str)[:10]
    if len(clean_d) < 10:
        return False
    in_dst_window = any(lo <= clean_d <= hi for lo, hi in _RU_SU_DST_WINDOWS)
    if not in_dst_window:
        return False
    tz_clean = str(tz_str or "").strip()
    is_su_tz = tz_clean in _POST_SOVIET_TZ_PREFIXES
    is_su_geo = (41.0 <= float(lat or 0.0) <= 82.0) and (19.0 <= float(lon or 0.0) <= 180.0)
    return is_su_tz or is_su_geo


def compute_tz_metadata(
    date_str: str,
    time_str: Optional[str] = None,
    tz_str: Optional[str] = None,
    lat: float = 0.0,
    lon: float = 0.0,
    utc_offset_override: object = None,
) -> dict:
    """Computes resolved_utc_offset (hours), utc_source ('auto_iana' | 'manual_override'), and tz_warning."""
    manual_val = parse_utc_override_value(utc_offset_override)
    if manual_val is not None:
        resolved = round(float(manual_val), 2)
        source = "manual_override"
    else:
        fixed = parse_fixed_tz_offset_hours(str(tz_str or ""))
        if fixed is not None:
            resolved = round(float(fixed), 2)
            tz_up = str(tz_str or "").strip().upper()
            source = "auto_iana" if tz_up in ("UTC", "GMT", "Z", "") else "manual_override"
        else:
            try:
                y, m, d = parse_ymd(date_str)
                hh, mm = parse_hm(time_str or "12:00")
                resolved = round(float(resolve_tz_offset_hours(str(tz_str or "UTC"), y, m, d, hh, mm)), 2)
            except Exception:
                resolved = 0.0
            source = "auto_iana"
    return {
        "resolved_utc_offset": resolved,
        "utc_source": source,
        "tz_warning": check_tz_warning(date_str, lat=lat, lon=lon, tz_str=tz_str),
    }
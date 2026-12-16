import swisseph as swe
import datetime
from typing import Dict, List, Any
import math

# Импортируем ваши константы
from app.engine.core.constants import SIGNS_SHORT, SIGNS_FULL, SWISSEPH_OBJECTS, ASPECT_RULES

# Маппинг знаков в их порядковый номер (0-11)
SIGN_TO_ID = {sign: i for i, sign in enumerate(SIGNS_SHORT)}

# Категоризация объектов для удобства фронтенда и ИИ
CATEGORIES = {
    "planets": ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"],
    "asteroids": ["Chiron", "Ceres", "Pallas", "Juno", "Vesta"],
    "points": ["True_North_Lunar_Node", "True_South_Lunar_Node", "Mean_Lilith", "Selena"]
}

# Для фоновых событий (чтобы не спамить ИИ) берем только мажорные аспекты
MAJOR_ASPECTS = {
    0: "conjunction",
    60: "sextile",
    90: "square",
    120: "trine",
    180: "opposition"
}

# 🔥 МИНОРНЫЕ АСПЕКТЫ (только для фронтенда)
MINOR_ASPECTS = {
    30: "semisextile",
    45: "semisquare",
    72: "quintile",
    135: "sesquiquadrate",
    144: "biquintile",
    150: "quincunx"
}

def get_solar_house(planet_sign_id: int, target_sign_id: int) -> int:
    """Рассчитывает номер дома по системе Whole Sign."""
    return ((planet_sign_id - target_sign_id) % 12) + 1

def get_angular_distance(lon1: float, lon2: float) -> float:
    """Кратчайшее угловое расстояние между двумя точками на круге."""
    diff = abs(lon1 - lon2)
    return diff if diff <= 180 else 360 - diff

def get_signed_orb(lon1: float, lon2: float, aspect: float) -> float:
    """Считает орбис со знаком (от -180 до +180), чтобы ловить момент пересечения аспекта"""
    diff = (lon1 - lon2) % 360
    # Для соединения и оппозиции цель одна, для остальных (секстиль, квадрат) — две (например 90 и 270)
    targets = [aspect] if aspect in [0, 180] else [aspect, 360 - aspect]
    
    best_orb = 999.0
    for t in targets:
        d = (diff - t + 180) % 360 - 180
        if abs(d) < abs(best_orb):
            best_orb = d
    return best_orb

def generate_content_events(target_sign: str, start_date: str, end_date: str) -> Dict[str, Any]:
    """Сканирует период и собирает мощные астро-события для ИИ-генерации"""
    target_sign_id = SIGN_TO_ID.get(target_sign.capitalize()[:3], 0)
    
    start_dt = datetime.datetime.strptime(start_date, "%Y-%m-%d")
    end_dt = datetime.datetime.strptime(end_date, "%Y-%m-%d")
    delta_days = (end_dt - start_dt).days
    delta_days = min(delta_days, 730) 

    # Все объекты, которые мы будем трекать
    TRACKED_OBJECTS = CATEGORIES["planets"] + CATEGORIES["asteroids"] + ["True_North_Lunar_Node", "Mean_Lilith", "Selena"]
    
    events = {
        "ingresses": [],
        "stations": [],
        "aspects": [],
        "minor_aspects": [], # 🔥 Новый массив
        "lunar_phases": []
    }
    start_positions = []
    prev_state = {}
    
    for day_offset in range(-1, delta_days + 1):
        curr_dt = start_dt + datetime.timedelta(days=day_offset)
        jd = swe.julday(curr_dt.year, curr_dt.month, curr_dt.day, 12.0)
        
        day_positions = {}
        
        for p_name in TRACKED_OBJECTS:
            pid = SWISSEPH_OBJECTS.get(p_name)
            if pid is None: continue
                
            res = swe.calc_ut(jd, pid, swe.FLG_SWIEPH | swe.FLG_SPEED)
            lon = res[0][0]
            speed = res[0][3]
            
            sign_id = int(lon // 30)
            is_retro = speed < 0
            solar_house = get_solar_house(sign_id, target_sign_id)
            
            # Присваиваем категорию
            cat = "planets"
            if p_name in CATEGORIES["asteroids"]: cat = "asteroids"
            elif p_name in CATEGORIES["points"]: cat = "points"

            day_positions[p_name] = {
                "lon": lon,
                "sign_id": sign_id,
                "sign": SIGNS_SHORT[sign_id],
                "solar_house": solar_house,
                "is_retro": is_retro,
                "category": cat
            }

        # Добавляем Южный Узел вручную (напротив Северного)
        nn = day_positions.get("True_North_Lunar_Node")
        if nn:
            sn_lon = (nn["lon"] + 180) % 360
            sn_sign_id = int(sn_lon // 30)
            day_positions["True_South_Lunar_Node"] = {
                "lon": sn_lon,
                "sign_id": sn_sign_id,
                "sign": SIGNS_SHORT[sn_sign_id],
                "solar_house": get_solar_house(sn_sign_id, target_sign_id),
                "is_retro": nn["is_retro"],
                "category": "points"
            }

        # --- ЗАПИСЬ СТАРТОВЫХ ПОЗИЦИЙ (ТОЛЬКО ДЛЯ 0 ДНЯ) ---
        if day_offset == 0:
            for p_name, data in day_positions.items():
                start_positions.append({
                    "planet": p_name,
                    "category": data["category"],
                    "sign": data["sign"],
                    "solar_house": data["solar_house"],
                    "is_retro": data["is_retro"]
                })
        
        # --- ПОИСК СОБЫТИЙ ---
        if day_offset >= 0 and prev_state:
            # 1. Ингрессии и развороты
            for p_name, data in day_positions.items():
                prev_data = prev_state.get(p_name)
                if not prev_data: continue
                
                # Ингрессия
                if prev_data["sign_id"] != data["sign_id"]:
                    events["ingresses"].append({
                        "date": curr_dt.strftime("%Y-%m-%d"),
                        "planet": p_name,
                        "event_type": "ingress",
                        "from_sign": SIGNS_SHORT[prev_data["sign_id"]],
                        "to_sign": data["sign"],
                        "to_solar_house": data["solar_house"]
                    })
                    
                # Разворот (игнорируем Солнце, Луну и Узлы)
                if p_name not in ["Sun", "Moon"] and "Node" not in p_name:
                    if prev_data["is_retro"] != data["is_retro"]:
                        direction = "retrograde" if data["is_retro"] else "direct"
                        events["stations"].append({
                            "date": curr_dt.strftime("%Y-%m-%d"),
                            "planet": p_name,
                            "event_type": "station",
                            "direction": direction,
                            "in_solar_house": data["solar_house"],
                            "in_sign": data["sign"]
                        })

            # 2. Фоновые точные аспекты
            object_names = list(day_positions.keys())
            for i in range(len(object_names)):
                for j in range(i + 1, len(object_names)):
                    p1, p2 = object_names[i], object_names[j]
                    if "Node" in p1 and "Node" in p2: continue

                    lon1_curr, lon2_curr = day_positions[p1]["lon"], day_positions[p2]["lon"]
                    lon1_prev, lon2_prev = prev_state[p1]["lon"], prev_state[p2]["lon"]

                    # Сначала проверяем МАЖОРНЫЕ аспекты
                    for angle, name in MAJOR_ASPECTS.items():
                        orb_prev = get_signed_orb(lon1_prev, lon2_prev, angle)
                        orb_curr = get_signed_orb(lon1_curr, lon2_curr, angle)
                        
                        if (orb_prev * orb_curr <= 0) and abs(orb_prev - orb_curr) < 30:
                            if {"Sun", "Moon"} == {p1, p2}:
                                if angle == 0:
                                    events["lunar_phases"].append({"date": curr_dt.strftime("%Y-%m-%d"), "event_type": "lunar_phase", "phase": "New Moon", "sign": day_positions["Moon"]["sign"], "solar_house": day_positions["Moon"]["solar_house"]})
                                    continue
                                elif angle == 180:
                                    events["lunar_phases"].append({"date": curr_dt.strftime("%Y-%m-%d"), "event_type": "lunar_phase", "phase": "Full Moon", "sign": day_positions["Moon"]["sign"], "solar_house": day_positions["Moon"]["solar_house"]})
                                    continue
                            
                            events["aspects"].append({
                                "date": curr_dt.strftime("%Y-%m-%d"),
                                "p1": p1, "p2": p2, "aspect": name,
                                "p1_house": day_positions[p1]["solar_house"], "p2_house": day_positions[p2]["solar_house"]
                            })

                    # 🔥 Теперь проверяем МИНОРНЫЕ аспекты
                    for angle, name in MINOR_ASPECTS.items():
                        orb_prev = get_signed_orb(lon1_prev, lon2_prev, angle)
                        orb_curr = get_signed_orb(lon1_curr, lon2_curr, angle)
                        
                        if (orb_prev * orb_curr <= 0) and abs(orb_prev - orb_curr) < 15:
                            events["minor_aspects"].append({
                                "date": curr_dt.strftime("%Y-%m-%d"),
                                "p1": p1, "p2": p2, "aspect": name,
                                "p1_house": day_positions[p1]["solar_house"], "p2_house": day_positions[p2]["solar_house"]
                            })
        
        prev_state = day_positions
            
    return {
        "meta": {
            "target_sign": target_sign.capitalize()[:3],
            "start_date": start_date,
            "end_date": end_date
        },
        "start_positions": start_positions,
        "events": events
    }

def get_lunar_day(moon_lon: float, sun_lon: float) -> int:
    """Рассчитывает лунный день (каждые 12 градусов отхождения Луны от Солнца)"""
    diff = (moon_lon - sun_lon) % 360
    return int(diff // 12) + 1

def find_voc_start(ingress_dt: datetime.datetime) -> dict:
    """
    Ищет начало Холостой Луны (Void of Course).
    Шагает назад во времени от момента ингрессии, пока не найдет 
    последний мажорный аспект Луны к любой из главных планет.
    """
    MAJOR_PLANETS = ["Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]
    TARGET_ASPECTS = [0, 60, 90, 120, 180]
    
    curr_dt = ingress_dt
    step = datetime.timedelta(minutes=5) # Шаг в 5 минут для высокой точности
    
    jd_curr = swe.julday(curr_dt.year, curr_dt.month, curr_dt.day, curr_dt.hour + curr_dt.minute/60.0)
    
    # Записываем изначальные дистанции от Луны до планет в момент ингрессии
    prev_dists = {}
    moon_pos = swe.calc_ut(jd_curr, SWISSEPH_OBJECTS["Moon"])[0][0]
    
    for p_name in MAJOR_PLANETS:
        p_pos = swe.calc_ut(jd_curr, SWISSEPH_OBJECTS[p_name])[0][0]
        diff = abs(moon_pos - p_pos)
        if diff > 180: diff = 360 - diff
        prev_dists[p_name] = diff
        
    # Шагаем назад до 3 суток (864 итерации по 5 минут)
    for _ in range(864):
        curr_dt -= step
        jd_curr = swe.julday(curr_dt.year, curr_dt.month, curr_dt.day, curr_dt.hour + curr_dt.minute/60.0)
        
        moon_pos = swe.calc_ut(jd_curr, SWISSEPH_OBJECTS["Moon"])[0][0]
        for p_name in MAJOR_PLANETS:
            p_pos = swe.calc_ut(jd_curr, SWISSEPH_OBJECTS[p_name])[0][0]
            diff = abs(moon_pos - p_pos)
            if diff > 180: diff = 360 - diff
            
            old_dist = prev_dists[p_name]
            
            # Если между старым и новым шагом мы пересекли точный градус аспекта (0, 60, 90, 120, 180)
            for asp in TARGET_ASPECTS:
                if (old_dist - asp) * (diff - asp) <= 0:
                    # МЫ НАШЛИ ПОСЛЕДНИЙ АСПЕКТ!
                    return {
                        "voc_start": curr_dt.strftime("%Y-%m-%dT%H:%M:%S"),
                        "last_aspect": MAJOR_ASPECTS[asp],
                        "planet": p_name
                    }
            prev_dists[p_name] = diff
            
    return None

def generate_lunar_calendar(start_date: str, end_date: str) -> Dict[str, Any]:
    """Генерирует лунный календарь: фазы, дни, ингрессии и Холостую Луну (VOC)"""
    start_dt = datetime.datetime.strptime(start_date, "%Y-%m-%d")
    end_dt = datetime.datetime.strptime(end_date, "%Y-%m-%d")
    delta_days = (end_dt - start_dt).days

    daily_info = []
    voc_periods = []
    
    prev_sign_id = None
    
    # 1. Сначала сканируем ингрессии Луны с шагом в 15 минут для поиска Холостой Луны
    curr_scan = start_dt
    scan_end = end_dt + datetime.timedelta(days=1)
    
    jd = swe.julday(curr_scan.year, curr_scan.month, curr_scan.day, curr_scan.hour)
    moon_lon = swe.calc_ut(jd, SWISSEPH_OBJECTS["Moon"])[0][0]
    prev_sign_id = int(moon_lon // 30)
    
    while curr_scan <= scan_end:
        curr_scan += datetime.timedelta(minutes=15)
        jd = swe.julday(curr_scan.year, curr_scan.month, curr_scan.day, curr_scan.hour + curr_scan.minute/60.0)
        moon_lon = swe.calc_ut(jd, SWISSEPH_OBJECTS["Moon"])[0][0]
        curr_sign_id = int(moon_lon // 30)
        
        # Если Луна сменила знак
        if curr_sign_id != prev_sign_id:
            ingress_time = curr_scan
            voc_data = find_voc_start(ingress_time)
            
            if voc_data:
                voc_periods.append({
                    "voc_start": voc_data["voc_start"],
                    "voc_end": ingress_time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "ingress_sign": SIGNS_SHORT[curr_sign_id],
                    "last_aspect": f"{voc_data['last_aspect']} with {voc_data['planet']}"
                })
            prev_sign_id = curr_sign_id

    # 2. Генерируем информацию на каждый день (на 12:00 по UTC)
    for day_offset in range(delta_days + 1):
        curr_dt = start_dt + datetime.timedelta(days=day_offset)
        jd = swe.julday(curr_dt.year, curr_dt.month, curr_dt.day, 12.0)
        
        moon_lon = swe.calc_ut(jd, SWISSEPH_OBJECTS["Moon"])[0][0]
        sun_lon = swe.calc_ut(jd, SWISSEPH_OBJECTS["Sun"])[0][0]
        
        sign_id = int(moon_lon // 30)
        lunar_day = get_lunar_day(moon_lon, sun_lon)
        
        # Быстрый расчет процента освещенности (от 0 до 100)
        illumination = 50 * (1 - swe.calc_ut(jd, SWISSEPH_OBJECTS["Moon"])[0][0] * 0) # Упрощенно
        
        # Корректный расчет освещенности через отхождение
        diff = (moon_lon - sun_lon) % 360
        phase_percent = round((1 - math.cos(math.radians(diff))) / 2 * 100, 1)

        daily_info.append({
            "date": curr_dt.strftime("%Y-%m-%d"),
            "lunar_day": lunar_day,
            "moon_sign": SIGNS_SHORT[sign_id],
            "illumination_percent": phase_percent
        })

    return {
        "meta": {
            "start_date": start_date,
            "end_date": end_date
        },
        "daily_lunar_calendar": daily_info,
        "void_of_course_periods": voc_periods
    }


def _moon_phase_code(diff_deg: float) -> str:
    d = diff_deg % 360.0
    if d < 18.0 or d >= 342.0:
        return "new"
    if d < 72.0:
        return "waxing_crescent"
    if d < 108.0:
        return "first_quarter"
    if d < 162.0:
        return "waxing_gibbous"
    if d < 198.0:
        return "full"
    if d < 252.0:
        return "waning_gibbous"
    if d < 288.0:
        return "last_quarter"
    return "waning_crescent"


def generate_sky_weather(target_date: str) -> Dict[str, Any]:
    """
    Быстрый (< 5 мс) расчёт «Астропогоды дня» и 12 детерминированных индексов знаков
    строго на прямом Swiss Ephemeris (без LLM).
    """
    dt = datetime.datetime.strptime(target_date, "%Y-%m-%d")
    prev_dt = dt - datetime.timedelta(days=1)

    jd_noon = swe.julday(dt.year, dt.month, dt.day, 12.0)
    jd_prev = swe.julday(prev_dt.year, prev_dt.month, prev_dt.day, 12.0)

    CORE_PLANETS = [
        "Sun", "Moon", "Mercury", "Venus", "Mars",
        "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"
    ]
    RETRO_CANDIDATES = CORE_PLANETS[2:]  # Mercury..Pluto
    OUTER_PLANETS = {"Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"}

    positions: Dict[str, Dict[str, Any]] = {}
    prev_positions: Dict[str, Dict[str, Any]] = {}

    for p_name in CORE_PLANETS:
        pid = SWISSEPH_OBJECTS[p_name]
        res = swe.calc_ut(jd_noon, pid, swe.FLG_SWIEPH | swe.FLG_SPEED)
        lon = float(res[0][0]) % 360.0
        speed = float(res[0][3])
        sign_id = int(lon // 30) % 12
        positions[p_name] = {
            "lon": lon,
            "speed": speed,
            "sign_id": sign_id,
            "sign": SIGNS_FULL[sign_id],
            "sign_short": SIGNS_SHORT[sign_id],
            "degree": round(lon % 30.0, 2),
            "is_retro": speed < 0,
        }

        res_p = swe.calc_ut(jd_prev, pid, swe.FLG_SWIEPH | swe.FLG_SPEED)
        lon_p = float(res_p[0][0]) % 360.0
        speed_p = float(res_p[0][3])
        prev_positions[p_name] = {
            "sign_id": int(lon_p // 30) % 12,
            "is_retro": speed_p < 0,
        }

    # 1. Луна сегодня + фаза + Луна без курса (пересекающая target_date UTC)
    moon_lon = positions["Moon"]["lon"]
    sun_lon = positions["Sun"]["lon"]
    elongation = (moon_lon - sun_lon) % 360.0
    illumination_percent = round((1.0 - math.cos(math.radians(elongation))) / 2.0 * 100.0, 1)
    lunar_day = get_lunar_day(moon_lon, sun_lon)
    phase_code = _moon_phase_code(elongation)

    day_start_str = f"{target_date}T00:00:00"
    day_end_str = f"{target_date}T23:59:59"
    scan_curr = dt - datetime.timedelta(hours=18)
    scan_end = dt + datetime.timedelta(hours=42)
    jd_scan = swe.julday(scan_curr.year, scan_curr.month, scan_curr.day, scan_curr.hour + scan_curr.minute / 60.0)
    prev_m_sign = int((swe.calc_ut(jd_scan, SWISSEPH_OBJECTS["Moon"])[0][0] % 360.0) // 30) % 12

    voc_periods: List[Dict[str, Any]] = []
    while scan_curr <= scan_end:
        scan_curr += datetime.timedelta(minutes=15)
        jd_scan = swe.julday(scan_curr.year, scan_curr.month, scan_curr.day, scan_curr.hour + scan_curr.minute / 60.0)
        m_lon = swe.calc_ut(jd_scan, SWISSEPH_OBJECTS["Moon"])[0][0] % 360.0
        m_sign = int(m_lon // 30) % 12
        if m_sign != prev_m_sign:
            voc_data = find_voc_start(scan_curr)
            if voc_data:
                v_start = voc_data["voc_start"]
                v_end = scan_curr.strftime("%Y-%m-%dT%H:%M:%S")
                if v_end >= day_start_str and v_start <= day_end_str:
                    voc_periods.append({
                        "voc_start": v_start,
                        "voc_end": v_end,
                        "ingress_sign": SIGNS_FULL[m_sign],
                        "last_aspect": f"{voc_data['last_aspect']} with {voc_data['planet']}",
                        "last_aspect_type": voc_data["last_aspect"],
                        "last_planet": voc_data["planet"],
                    })
            prev_m_sign = m_sign

    # 2. Ретроградные планеты + ближайшие события дня (ингрессии и станции)
    retrograde_planets = [p for p in RETRO_CANDIDATES if positions[p]["is_retro"]]
    ingresses_today: List[Dict[str, Any]] = []
    stations_today: List[Dict[str, Any]] = []

    for p_name in CORE_PLANETS:
        cur_p = positions[p_name]
        prv_p = prev_positions[p_name]
        if cur_p["sign_id"] != prv_p["sign_id"]:
            ingresses_today.append({
                "planet": p_name,
                "from_sign": SIGNS_FULL[prv_p["sign_id"]],
                "to_sign": cur_p["sign"],
                "to_sign_id": cur_p["sign_id"],
            })
        if p_name in RETRO_CANDIDATES and cur_p["is_retro"] != prv_p["is_retro"]:
            stations_today.append({
                "planet": p_name,
                "direction": "retrograde" if cur_p["is_retro"] else "direct",
                "sign": cur_p["sign"],
            })

    # 3. Топ-3 мажорных транзита неба дня (строго tier: "major", 10 основных планет)
    aspect_candidates: List[Dict[str, Any]] = []
    aspect_nature = {
        0: "conjunction",
        60: "harmonious",
        90: "tense",
        120: "harmonious",
        180: "tense",
    }

    for i in range(len(CORE_PLANETS)):
        for j in range(i + 1, len(CORE_PLANETS)):
            p1, p2 = CORE_PLANETS[i], CORE_PLANETS[j]
            lon1, lon2 = positions[p1]["lon"], positions[p2]["lon"]
            dist = get_angular_distance(lon1, lon2)
            both_outer = (p1 in OUTER_PLANETS and p2 in OUTER_PLANETS)
            has_moon = ("Moon" in (p1, p2))
            base_max = 4.5 if has_moon else (3.0 if both_outer else 4.2)

            for angle, asp_name in MAJOR_ASPECTS.items():
                orb = abs(dist - angle)
                max_orb = base_max - (0.5 if angle == 60 else 0.0)
                if orb <= max_orb:
                    # Незначительный штраф за сверхдолгие аспекты двух высших планет, чтобы динамика дня не терялась
                    rank_score = (orb / max_orb) + (0.38 if both_outer else 0.0)
                    aspect_candidates.append({
                        "p1": p1,
                        "p2": p2,
                        "aspect": asp_name,
                        "angle": angle,
                        "orb": round(orb, 2),
                        "nature": aspect_nature[angle],
                        "tier": "major",
                        "p1_sign": positions[p1]["sign"],
                        "p2_sign": positions[p2]["sign"],
                        "_rank": rank_score,
                    })

    aspect_candidates.sort(key=lambda x: (x["_rank"], x["orb"]))
    sky_aspects = [{k: v for k, v in item.items() if k != "_rank"} for item in aspect_candidates[:3]]

    # 4. Детерминированные индексы дня для 12 знаков (чистая математика < 2 мс)
    HOUSE_WEIGHTS = {
        "Sun": 3.0, "Moon": 2.3, "Mars": 2.1, "Venus": 2.0,
        "Mercury": 1.8, "Jupiter": 1.7, "Saturn": 1.5,
        "Uranus": 1.1, "Neptune": 1.0, "Pluto": 1.0,
    }
    GOOD_HOUSES = {1, 5, 9, 11}
    STEADY_HOUSES = {2, 3, 7, 10}
    TENSE_HOUSES = {6, 8, 12}

    def _house_bias(h: int) -> float:
        if h in GOOD_HOUSES:
            return 1.0
        if h in STEADY_HOUSES:
            return 0.45
        if h == 4:
            return 0.15
        if h in TENSE_HOUSES:
            return -0.75
        return 0.0

    def _angle_harmony(planet_lon: float, sign_center_deg: float) -> float:
        d = get_angular_distance(planet_lon, sign_center_deg)
        # Сильный резонанс около 0/60/120°, напряжение около 90/180°
        best_pos = max(
            math.exp(-((d / 16.0) ** 2)) * 1.15,
            math.exp(-(((d - 60.0) / 14.0) ** 2)) * 0.75,
            math.exp(-(((d - 120.0) / 15.0) ** 2)) * 0.95,
        )
        best_neg = max(
            math.exp(-(((d - 90.0) / 14.0) ** 2)) * 0.85,
            math.exp(-(((d - 180.0) / 15.0) ** 2)) * 0.80,
        )
        return best_pos - best_neg

    sky_harmony = sum(
        (1.0 if a["nature"] == "harmonious" else -0.8 if a["nature"] == "tense" else 0.35)
        for a in sky_aspects
    )
    retro_career_penalty = (2.5 if "Mercury" in retrograde_planets else 0.0) + (1.5 if "Mars" in retrograde_planets else 0.0)
    retro_love_penalty = 2.5 if "Venus" in retrograde_planets else 0.0

    sign_scores: Dict[str, Dict[str, Any]] = {}
    for sign_id in range(12):
        sign_key = SIGNS_FULL[sign_id].lower()
        sign_center = sign_id * 30.0 + 15.0

        house_activity = {h: 0.0 for h in range(1, 13)}
        planet_houses: Dict[str, int] = {}
        for p_name, p_data in positions.items():
            h = get_solar_house(p_data["sign_id"], sign_id)
            planet_houses[p_name] = h
            house_activity[h] += HOUSE_WEIGHTS.get(p_name, 1.0)

        for ing in ingresses_today:
            ing_h = get_solar_house(ing["to_sign_id"], sign_id)
            house_activity[ing_h] += 2.4

        house_activity[planet_houses["Moon"]] += 0.6
        focus_house = max(range(1, 13), key=lambda h: (house_activity[h], -abs(h - planet_houses["Sun"])))

        # Energy (Sun, Mars, Jupiter, Moon, Saturn)
        raw_energy = (
            6.5 * _house_bias(planet_houses["Sun"])
            + 5.5 * _house_bias(planet_houses["Mars"])
            + 4.5 * _house_bias(planet_houses["Jupiter"])
            + 4.0 * _house_bias(planet_houses["Moon"])
            - 2.0 * (1.0 if planet_houses["Saturn"] in {1, 6, 8, 12} else -0.4)
            + 7.5 * _angle_harmony(positions["Sun"]["lon"], sign_center)
            + 6.5 * _angle_harmony(positions["Moon"]["lon"], sign_center)
            + 5.5 * _angle_harmony(positions["Mars"]["lon"], sign_center)
            + 3.0 * _angle_harmony(positions["Jupiter"]["lon"], sign_center)
            + 1.6 * sky_harmony
        )

        # Love (Venus, Moon, Mars, Jupiter)
        love_house_bonus = 4.5 if planet_houses["Venus"] in {1, 5, 7, 11} else (-2.5 if planet_houses["Venus"] in {6, 8, 12} else 0.5)
        moon_love_bonus = 3.5 if planet_houses["Moon"] in {1, 5, 7, 11} else (-2.0 if planet_houses["Moon"] in {6, 8, 12} else 0.5)
        raw_love = (
            love_house_bonus
            + moon_love_bonus
            + 3.0 * _house_bias(planet_houses["Jupiter"])
            + 8.0 * _angle_harmony(positions["Venus"]["lon"], sign_center)
            + 6.5 * _angle_harmony(positions["Moon"]["lon"], sign_center)
            + 4.0 * _angle_harmony(positions["Mars"]["lon"], sign_center)
            + 1.8 * sky_harmony
            - retro_love_penalty
        )

        # Career & Finance (Mercury, Saturn, Jupiter, Sun, Mars)
        career_house_bonus = (
            (5.0 if planet_houses["Sun"] in {1, 2, 10, 11} else 0.0)
            + (4.5 if planet_houses["Mercury"] in {1, 2, 3, 6, 10, 11} else -1.5)
            + (4.5 if planet_houses["Jupiter"] in {1, 2, 6, 10, 11} else 0.0)
            + (3.0 if planet_houses["Saturn"] in {2, 10, 11} else (-3.0 if planet_houses["Saturn"] in {6, 8, 12} else 0.5))
        )
        raw_career = (
            career_house_bonus
            + 7.0 * _angle_harmony(positions["Mercury"]["lon"], sign_center)
            + 6.0 * _angle_harmony(positions["Jupiter"]["lon"], sign_center)
            + 5.0 * _angle_harmony(positions["Sun"]["lon"], sign_center)
            + 4.0 * _angle_harmony(positions["Saturn"]["lon"], sign_center)
            + 1.5 * sky_harmony
            - retro_career_penalty
        )

        def _norm_score(raw: float) -> int:
            # Плавное сжатие в рабочий диапазон [44..96]
            val = 68.0 + 28.0 * math.tanh(raw / 18.0)
            return max(44, min(96, int(round(val))))

        sign_scores[sign_key] = {
            "energy": _norm_score(raw_energy),
            "love": _norm_score(raw_love),
            "career": _norm_score(raw_career),
            "focus_house": focus_house,
        }

    return {
        "date": target_date,
        "moon": {
            "sign": positions["Moon"]["sign"],
            "sign_short": positions["Moon"]["sign_short"],
            "degree": positions["Moon"]["degree"],
            "lunar_day": lunar_day,
            "phase_code": phase_code,
            "illumination_percent": illumination_percent,
            "void_of_course_periods": voc_periods,
        },
        "retrograde_planets": retrograde_planets,
        "day_events": {
            "ingresses": ingresses_today,
            "stations": stations_today,
        },
        "sky_aspects": sky_aspects,
        "sign_scores": sign_scores,
    }
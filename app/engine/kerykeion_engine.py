from __future__ import annotations
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import math

from kerykeion import AstrologicalSubjectFactory
from kerykeion.chart_data_factory import ChartDataFactory
import swisseph as swe

from app.engine.core.models import BirthInput
from app.engine.core.utils import norm_date, tz_to_pytz, parse_ymd, parse_hm, parse_fixed_tz_offset_hours
from app.engine.render.svg_builder import build_natal_svg
from app.engine.core.utils import get_house_for_degree

from app.engine.core.constants import (
    SWISSEPH_OBJECTS, KERYKEION_HOUSES, SIGNS_SHORT, TARGET_POINTS_BASE, SIGN_RULERS_BY_ID
)

from app.engine.calculators.synastry_calc import (
    calculate_fast_synastry_payload,
    get_synastry_aspects,
    calculate_house_overlays,
)
from app.engine.calculators.composite_calc import (
    calculate_composite_fast,
    get_composite_planets,
    get_composite_houses,
)
from app.engine.calculators.solar_calc import calculate_solar_return_input
from app.engine.calculators.lunar_calc import calculate_lunar_return_input
from app.engine.calculators.progression_calc import (
    calculate_progressed_input,
    calculate_secondary_progressions_fast,
)
from app.engine.calculators.directions_calc import (
    calculate_direction_arc,
    calculate_directed_chart,
    calculate_directional_aspects,
    compute_house_ingresses,
    compute_sign_ingresses,
    compute_year_intensity_score,
    find_nearest_sign_ingress,
    get_natal_jd_utc,
    scan_five_year_timeline,
)
from app.engine.calculators.rectification_calc import (
    calculate_rectification,
    verify_rectification_minutes,
)
from app.engine.calculators.transits_calc import (
    calculate_annual_gantt_fast,
    calculate_graphical_ephemeris_fast,
    calculate_transits_fast,
)
from app.engine.calculators.electional_calc import run_electional_search
from app.engine.calculators.aspects_calc import calculate_natal_aspects
from app.engine.analyzers.scoring import get_compensatory_data
from app.engine.analyzers.jones_patterns import calculate_jones_pattern
from app.engine.analyzers.dominants import calculate_dominants
from app.engine.analyzers.aspect_patterns import calculate_aspect_patterns
from app.engine.analyzers.compensatory_node_finder import find_compensatory_patterns
from app.engine.analyzers.psychosomatic_loop_detector import detect_psychosomatic_loop
from app.engine.analyzers.elemental_therapy_engine import calculate_therapeutic_profile
from app.engine.analyzers.house_system_router import (
    determine_house_system,
    HouseSystemRouter,
    HouseSystemConfig,
    UserChartData,
    CRITICAL_LATITUDE,
)
from app.engine.analyzers.house_linkage_parser import (
    HouseLinkageParser,
    parse_house_linkages,
    LinkageGraph,
    HouseLink,
)
from app.engine.analyzers.planet_status import calculate_planet_status, calculate_planet_status_split
from app.engine.analyzers.mineral_profile import build_chart_mineral_profile
from app.engine.analyzers.houses_analyzer import analyze_houses
from app.engine.calculators.content_calc import generate_content_events, generate_lunar_calendar, generate_sky_weather
from app.engine.analyzers.synastry_scoring import calculate_synastry_indices

# Объекты и точки, которые астрологически НЕ могут быть ретроградными или стационарными
# (Светила, лунные узлы, фиктивные кармические точки и угловые куспиды)
NON_RETRO_OBJECTS = {
    "Sun", "Moon",
    "True_North_Lunar_Node", "Mean_North_Lunar_Node",
    "True_South_Lunar_Node", "Mean_South_Lunar_Node",
    "North_Node", "South_Node", "Node",
    "Lilith", "Mean_Lilith", "True_Lilith",
    "Selena", "White_Moon",
    "Vertex", "Fortune",
    "Ascendant", "Descendant", "Medium_Coeli", "Imum_Coeli"
}

# Реальные планеты, для которых рассчитывается статус Казими / Сожжение / Под лучами Солнца
# (исключены само Солнце, фиктивные точки Лилит/Селена/Узлы, Хирон, Вертекс, Фортуна и углы карты)
SOLAR_CONDITION_PLANETS = {
    "Moon", "Mercury", "Venus", "Mars", "Jupiter",
    "Saturn", "Uranus", "Neptune", "Pluto"
}

CORE_LAYER_OBJECTS = {
    "Sun", "Moon", "Mercury", "Venus", "Mars",
    "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto",
    "Ascendant", "Descendant", "Medium_Coeli", "Imum_Coeli",
}

AVG_PLANET_SPEED = {
    "Mercury": 1.38,
    "Venus": 1.20,
    "Mars": 0.52,
    "Jupiter": 0.083,
    "Saturn": 0.033,
    "Uranus": 0.0117,
    "Neptune": 0.006,
    "Pluto": 0.004,
    "Chiron": 0.02,
    "Ceres": 0.21,
    "Pallas": 0.21,
    "Juno": 0.22,
    "Vesta": 0.26,
}

OUTER_STATIONARY_LIMITS = {
    "Uranus": 0.004,
    "Neptune": 0.004,
    "Pluto": 0.0035,
}

CARDINAL_SIGNS = {"Ari", "Can", "Lib", "Cap"}
FIXED_SIGNS = {"Tau", "Leo", "Sco", "Aqu"}
MUTABLE_SIGNS = {"Gem", "Vir", "Sag", "Pis"}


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


def _detect_critical_degree(sign: str, deg: float) -> Optional[str]:
    s = str(sign or "")[:3]
    d = float(deg or 0.0)
    if d >= 29.0:
        return "anaretic_29"
    if d < 1.0:
        return "anaretic_0"
    if s in CARDINAL_SIGNS and any(abs(d - c) <= 0.5 for c in (0.0, 13.0, 26.0)):
        return "cardinal_critical"
    if s in FIXED_SIGNS and any(abs(d - c) <= 0.5 for c in (9.0, 21.0)):
        return "fixed_critical"
    if s in MUTABLE_SIGNS and any(abs(d - c) <= 0.5 for c in (4.0, 17.0)):
        return "mutable_critical"
    return None

class KerykeionEngine:
    def __init__(self):
        # 🔥 Жестко указываем путь к системной папке с эфемеридами,
        # чтобы переопределить дефолтные настройки Kerykeion
        import shutil, os, kerykeion
        kery_sweph_dir = os.path.join(os.path.dirname(kerykeion.__file__), 'sweph')
        os.makedirs(kery_sweph_dir, exist_ok=True)
        if os.path.exists('/app/data/swisseph/seorbel.txt'):
            for dst in ('/usr/share/swisseph/seorbel.txt', os.path.join(kery_sweph_dir, 'seorbel.txt')):
                try:
                    if not os.path.exists(dst):
                        shutil.copy('/app/data/swisseph/seorbel.txt', dst)
                except Exception:
                    pass
        if os.path.exists('/usr/share/swisseph'):
            for fname in os.listdir('/usr/share/swisseph'):
                src = os.path.join('/usr/share/swisseph', fname)
                dst = os.path.join(kery_sweph_dir, fname)
                if os.path.isfile(src) and not os.path.exists(dst):
                    try:
                        shutil.copy(src, dst)
                    except Exception:
                        pass
        swe.set_ephe_path('/usr/share/swisseph')
    def build_subject(self, inp: BirthInput):
        y, m, d = parse_ymd(inp.date)
        hh, mm = parse_hm(inp.time)
        hs_config = determine_house_system(latitude=float(inp.lat), preferred_system=inp.house_system)
        effective_h_sys = "A" if hs_config.house_system_code == "E" else hs_config.house_system_code
        fixed_offset = parse_fixed_tz_offset_hours(str(inp.tz or ""))
        if fixed_offset is not None:
            local_dt = datetime(y, m, d, hh, mm, 0)
            utc_dt = local_dt - timedelta(minutes=int(round(fixed_offset * 60)))
            subj = AstrologicalSubjectFactory.from_birth_data(
                name=inp.name,
                year=utc_dt.year, month=utc_dt.month, day=utc_dt.day,
                hour=utc_dt.hour, minute=utc_dt.minute,
                lng=float(inp.lon), lat=float(inp.lat),
                tz_str="UTC", houses_system_identifier=effective_h_sys, online=False,
            )
        else:
            subj = AstrologicalSubjectFactory.from_birth_data(
                name=inp.name, year=y, month=m, day=d, hour=hh, minute=mm,
                lng=float(inp.lon), lat=float(inp.lat),
                tz_str=tz_to_pytz(str(inp.tz)), houses_system_identifier=effective_h_sys, online=False,
            )
        swe.set_ephe_path('/usr/share/swisseph')
        return subj
    
    def _get_swisseph_speed(self, jd: float, p_name: str) -> float:
        pid = SWISSEPH_OBJECTS.get(p_name)
        if pid is None: return 0.0
        try:
            res = swe.calc_ut(jd, pid, 2 | 256) 
            return res[0][3]
        except:
            if p_name in ("Selena", "White_Moon"):
                return 5143.5418158 / 36525.0
            return 0.0

    def _extract_planet(self, subject, attr_name: str, display_name: str) -> Optional[Dict[str, Any]]:
        attr_lower = attr_name.lower()
        point = getattr(subject, attr_lower, None)
        
        # Умный поиск по алиасам для Kerykeion
        if not point:
            if display_name == "Mean_Lilith":
                point = getattr(subject, "mean_apogee", None) or getattr(subject, "lilith", None)
            elif display_name == "True_North_Lunar_Node":
                point = getattr(subject, "true_north_lunar_node", None) or getattr(subject, "true_node", None) or getattr(subject, "north_node", None)
            elif display_name == "Mean_North_Lunar_Node":
                point = getattr(subject, "mean_node", None)
                
        # Если Kerykeion справился:
        if point:
            real_speed = self._get_swisseph_speed(subject.julian_day, display_name)
            house_val = getattr(point, "house", None)
            if isinstance(house_val, str):
                house_map = {"First_House": 1, "Second_House": 2, "Third_House": 3, "Fourth_House": 4, 
                             "Fifth_House": 5, "Sixth_House": 6, "Seventh_House": 7, "Eighth_House": 8, 
                             "Ninth_House": 9, "Tenth_House": 10, "Eleventh_House": 11, "Twelfth_House": 12}
                house_val = house_map.get(house_val, 1)

            is_non_retro = display_name in NON_RETRO_OBJECTS
            is_retro = False if is_non_retro else getattr(point, "retrograde", real_speed < 0)
            is_stationary = _compute_is_stationary(display_name, real_speed)

            return {
                "name": display_name,
                "layer": "core" if display_name in CORE_LAYER_OBJECTS else "karmic_extra",
                "sign": getattr(point, "sign", ""),
                "sign_id": getattr(point, "sign_num", 0),
                "degree": getattr(point, "position", 0.0),
                "abs_pos": getattr(point, "abs_pos", 0.0),
                "house": house_val,
                "is_retro": is_retro,
                "speed": real_speed,
                "is_stationary": is_stationary
            }
            
        # === 100% ЖЕЛЕЗОБЕТОННЫЙ ФОЛЛБЕК НА SWISSEPH ===
        if display_name in SWISSEPH_OBJECTS:
            pid = SWISSEPH_OBJECTS[display_name]
            try:
                res = swe.calc_ut(subject.julian_day, pid, swe.FLG_SWIEPH | swe.FLG_SPEED)
                lon = res[0][0]
                speed = res[0][3]
            except Exception:
                if display_name in ("Selena", "White_Moon"):
                    # Точная аналитическая формула Селены (Белой Луны) J2000
                    T = (subject.julian_day - 2451545.0) / 36525.0
                    lon = (242.2205555 + 5143.5418158 * T) % 360
                    speed = 5143.5418158 / 36525.0
                else:
                    raise
            
            sign_id = int(lon // 30)
            
            is_non_retro = display_name in NON_RETRO_OBJECTS
            is_retro = False if is_non_retro else (speed < 0)
            is_stationary = _compute_is_stationary(display_name, speed)

            return {
                "name": display_name,
                "layer": "core" if display_name in CORE_LAYER_OBJECTS else "karmic_extra",
                "sign": SIGNS_SHORT[sign_id],
                "sign_id": sign_id,
                "degree": lon % 30,
                "abs_pos": lon,
                "house": None,
                "is_retro": is_retro,
                "speed": speed,
                "is_stationary": is_stationary
            }
            
        return None

    def _enrich_natal_flags(self, planets_list: List[Dict[str, Any]], houses_list: List[Dict[str, Any]]) -> None:
        """Добавляет layer, критические градусы и флаг правила 5° до куспида следующего дома."""
        cusp_by_house: Dict[int, float] = {}
        for idx, h in enumerate(houses_list or []):
            try:
                h_num = int(h.get("house") or (idx + 1))
                if 1 <= h_num <= 12 and h.get("abs_pos") is not None:
                    cusp_by_house[h_num] = float(h["abs_pos"]) % 360.0
            except (TypeError, ValueError):
                continue

        for p in planets_list:
            if not isinstance(p, dict):
                continue
            p_name = str(p.get("name") or "")
            p["layer"] = "core" if p_name in CORE_LAYER_OBJECTS else "karmic_extra"

            crit = _detect_critical_degree(str(p.get("sign") or ""), float(p.get("degree") or 0.0))
            p["is_critical_degree"] = bool(crit)
            if crit:
                p["critical_degree_type"] = crit

            p["within_5_deg_of_cusp"] = False
            h_cur = p.get("house")
            abs_pos = p.get("abs_pos")
            if isinstance(h_cur, int) and 1 <= h_cur <= 12 and abs_pos is not None:
                next_h = (h_cur % 12) + 1
                next_cusp = cusp_by_house.get(next_h)
                if next_cusp is not None:
                    dist = (next_cusp - (float(abs_pos) % 360.0)) % 360.0
                    if 0.0 < dist <= 5.0:
                        p["within_5_deg_of_cusp"] = True
                        p["cusp_proximity_house"] = next_h
                        p["cusp_proximity_deg"] = round(dist, 2)

    def _is_combust(self, planet_abs_pos: float, sun_abs_pos: float) -> bool:
        diff = abs((float(planet_abs_pos) - float(sun_abs_pos) + 180.0) % 360.0 - 180.0)
        return 0.283 < diff <= 8.5

    def _apply_solar_status(self, planets_list: List[Dict[str, Any]]) -> None:
        """
        Рассчитывает солнечные условия (Казими / Сожжение / Под лучами) строго по
        кратчайшей дуге эклиптической долготы (0..360°) и только для реальных планет.
        """
        sun = next((p for p in planets_list if isinstance(p, dict) and p.get("name") == "Sun"), None)
        sun_pos = sun.get("abs_pos") if sun else None

        for p in planets_list:
            if not isinstance(p, dict):
                continue
            p["is_combust"] = False
            p["is_cazimi"] = False
            p["is_under_beams"] = False
            p["solar_status"] = None

            p_name = p.get("name")
            p_pos = p.get("abs_pos")
            if p_name not in SOLAR_CONDITION_PLANETS or sun_pos is None or p_pos is None:
                continue

            diff = abs((float(p_pos) - float(sun_pos) + 180.0) % 360.0 - 180.0)
            if diff <= 0.283:
                p["is_cazimi"] = True
                p["solar_status"] = "cazimi"
            elif diff <= 8.5:
                p["is_combust"] = True
                p["solar_status"] = "combust"
            elif diff <= 17.0:
                p["is_under_beams"] = True
                p["solar_status"] = "under_beams"

    def _get_aspect_state(self, t_pos: float, t_speed: float, n_pos: float, aspect_angle: float) -> str:
        def get_orb(p1, p2):
            diff = abs(p1 - p2)
            if diff > 180: diff = 360 - diff
            return abs(diff - aspect_angle)

        current_orb = get_orb(t_pos, n_pos)
        
        # Сдвигаем транзитную планету вперед на 0.1 дня (учитывая ее реальную скорость)
        next_pos = (t_pos + (t_speed * 0.1)) % 360
        next_orb = get_orb(next_pos, n_pos)

        if current_orb < 0.1: 
            return "exact" # Экзакт (Точный)
        if next_orb < current_orb: 
            return "retrograde_applying" if t_speed < 0 else "applying" # Сходится
        return "retrograde_separating" if t_speed < 0 else "separating" # Расходится

    # === ГЛАВНЫЙ МЕТОД СОЛЯРА ===
    def solar_return(self, natal_inp: BirthInput, year: int, loc_lat: float, loc_lon: float, loc_tz: str, precession_corrected: bool = False, lite: bool = False) -> Dict[str, Any]:
        print(f"\n[ENGINE] Соляр для {natal_inp.name}. Год: {year}. Локация: {loc_lat}, {loc_lon}. Прецессия: {precession_corrected} (lite={lite})")
        
        # 1. Получаем точную дату и время соляра
        solar_input = calculate_solar_return_input(natal_inp, year, loc_lat, loc_lon, loc_tz, precession_corrected)
        print(f"[ENGINE] Дата Соляра (Local): {solar_input.date} {solar_input.time}")
        
        # 2. Строим карту Соляра
        solar_chart = self.natal(solar_input, lite=lite)
        
        # 3. Строим Натальную карту (чтобы получить сетку домов и координаты планет)
        natal_chart = self.natal(natal_inp, lite=True)
        
        # 4. 🔥 МАГИЯ: Считаем наложения (Соляр на Натал)
        # Нам нужно знать, куда попали солярные точки (особенно ASC и MC) в натале
        solar_in_natal_houses = calculate_house_overlays(solar_chart["planets"], natal_chart["houses"])
        
        # И какие аспекты солярные планеты делают к натальным
        solar_to_natal_aspects = get_synastry_aspects(solar_chart["planets"], natal_chart["planets"])

        # Обогащаем мета-данные
        solar_chart["meta"]["type"] = "solar_return"
        solar_chart["meta"]["solar_year"] = year
        solar_chart["meta"]["location_name"] = f"{loc_lat}, {loc_lon}" 
        solar_chart["meta"]["birth_date"] = str(natal_inp.date)
        solar_chart["meta"]["name"] = natal_inp.name
        
        # Достаем самое важное для ИИ - где находится Солярный Асцендент в Натале
        solar_asc_overlay = next((o for o in solar_in_natal_houses if o["planet"] == "Ascendant"), None)
        if solar_asc_overlay:
            solar_chart["meta"]["solar_asc_in_natal_house"] = solar_asc_overlay["in_partner_house"]
            solar_chart["meta"]["solar_asc_in_natal_sign"] = solar_asc_overlay["partner_house_sign"]

        # 5. Добавляем блок наложений и натальную карту в ответ
        solar_chart["natal_chart"] = natal_chart
        solar_chart["overlays"] = {
            "solar_planets_in_natal_houses": solar_in_natal_houses,
            "solar_to_natal_aspects": solar_to_natal_aspects
        }
        
        solar_chart["meta"]["is_precession_corrected"] = precession_corrected
        
        return solar_chart
    
    # === ГЛАВНЫЙ МЕТОД ЛУНАРА ===
    def lunar_return(self, natal_inp: BirthInput, target_date: str, loc_lat: float, loc_lon: float, loc_tz: str, lite: bool = False) -> Dict[str, Any]:
        print(f"\n[ENGINE] Лунар для {natal_inp.name}. Отправная дата: {target_date}. Локация: {loc_lat}, {loc_lon} (lite={lite})")
        
        # 1. Получаем точную дату и время лунара
        lunar_input = calculate_lunar_return_input(natal_inp, target_date, loc_lat, loc_lon, loc_tz)
        print(f"[ENGINE] Дата Лунара (Local): {lunar_input.date} {lunar_input.time}")
        
        # 2. Строим карту Лунара
        lunar_chart = self.natal(lunar_input, lite=lite)
        
        # 3. Строим Натальную карту
        natal_chart = self.natal(natal_inp, lite=True)
        
        # 4. Наложения Лунара на Натал (Используем наши мощные синастрические функции)
        lunar_in_natal_houses = calculate_house_overlays(lunar_chart["planets"], natal_chart["houses"])
        lunar_to_natal_aspects = get_synastry_aspects(lunar_chart["planets"], natal_chart["planets"])

        # Обогащаем мета-данные
        lunar_chart["meta"]["type"] = "lunar_return"
        lunar_chart["meta"]["target_date"] = target_date
        lunar_chart["meta"]["location_name"] = f"{loc_lat}, {loc_lon}" 
        
        # Важнейший маркер для ИИ - в какой дом натала попал Асцендент Лунара
        lunar_asc_overlay = next((o for o in lunar_in_natal_houses if o["planet"] == "Ascendant"), None)
        if lunar_asc_overlay:
            lunar_chart["meta"]["lunar_asc_in_natal_house"] = lunar_asc_overlay["in_partner_house"]

        # 5. Добавляем блок наложений в ответ
        lunar_chart["overlays"] = {
            "lunar_planets_in_natal_houses": lunar_in_natal_houses,
            "lunar_to_natal_aspects": lunar_to_natal_aspects
        }
        
        return lunar_chart

    # === ГЛАВНЫЙ МЕТОД ПРОГРЕССИЙ ===
    def secondary_progressions(self, natal_inp: BirthInput, target_date: str) -> Dict[str, Any]:
        return calculate_secondary_progressions_fast(natal_inp, target_date)
    
    # === ГЛАВНЫЙ МЕТОД ЭЛЕКТИВА (АСТРО-ПЛАНИРОВЩИК на прямом Swiss Ephemeris) ===
    def electional_search(
        self,
        start_date: str,
        end_date: str,
        lat: float,
        lon: float,
        tz: str,
        category: str = "business",
        house_system: str = "P",
        natal_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        return run_electional_search(
            start_date=start_date,
            end_date=end_date,
            lat=lat,
            lon=lon,
            tz=tz,
            category=category or "business",
            house_system=house_system or "P",
            natal_data=natal_data,
        )

    # === ГЛАВНЫЙ МЕТОД НАТАЛА (С ПОДДЕРЖКОЙ LITE-РЕЖИМА) ===
    def natal(self, inp: BirthInput, lite: bool = False) -> Dict[str, Any]:
        subject = self.build_subject(inp)

        node_key = "True_North_Lunar_Node" if inp.node_type == "true" else "Mean_North_Lunar_Node"
        target_points = TARGET_POINTS_BASE + [(node_key, node_key)]
        
        planets_list = []
        for attr, label in target_points:
            p = self._extract_planet(subject, attr, label)
            if p: planets_list.append(p)

        houses_list = []
        for i, h_attr in enumerate(KERYKEION_HOUSES):
            h_obj = getattr(subject, h_attr, None)
            if h_obj:
                houses_list.append({
                    "house": i + 1,
                    "sign": getattr(h_obj, "sign", ""),
                    "degree": getattr(h_obj, "position", 0.0),
                    "abs_pos": getattr(h_obj, "abs_pos", 0.0)
                })

        # Патч для домов (нужен всегда для корректных оверлеев)
        for p in planets_list:
            if p.get("house") is None:
                p["house"] = get_house_for_degree(p["abs_pos"], houses_list)

        # Южный Узел (нужен всегда для аспектной сетки)
        north_node = next((p for p in planets_list if p["name"] in ["True_North_Lunar_Node", "Mean_North_Lunar_Node"]), None)
        if north_node:
            sn_abs_pos = (north_node["abs_pos"] + 180) % 360
            sn_sign_id = int(sn_abs_pos // 30)
            sn_label = "True_South_Lunar_Node" if inp.node_type == "true" else "Mean_South_Lunar_Node"
            planets_list.append({
                "name": sn_label,
                "sign": SIGNS_SHORT[sn_sign_id], 
                "sign_id": sn_sign_id,
                "degree": sn_abs_pos % 30,
                "abs_pos": sn_abs_pos,
                "house": get_house_for_degree(sn_abs_pos, houses_list) if houses_list else None,
                "is_retro": False,
                "speed": north_node.get("speed", 0.0),
                "is_stationary": False
            })

        # Вычисляем Владыку Рождения (Chart Ruler)
        chart_ruler = None
        if houses_list:
            asc_sign_id = int(houses_list[0]["abs_pos"] // 30)
            chart_ruler = SIGN_RULERS_BY_ID.get(asc_sign_id)

        try:
            cusps, ascmc = swe.houses(subject.julian_day, inp.lat, inp.lon, str(inp.house_system).encode('ascii'))
            vertex_abs = ascmc[3]
            planets_list.append({
                "name": "Vertex",
                "sign": SIGNS_SHORT[int(vertex_abs // 30)], 
                "sign_id": int(vertex_abs // 30),
                "degree": vertex_abs % 30,
                "abs_pos": vertex_abs,
                "house": get_house_for_degree(vertex_abs, houses_list), 
                "is_retro": False, "speed": 0.0, "is_stationary": False
            })

            asc_obj = getattr(subject, "first_house", None)
            sun_obj = getattr(subject, "sun", None)
            moon_obj = getattr(subject, "moon", None)
            
            if asc_obj and sun_obj and moon_obj:
                day_houses = ["Seventh_House", "Eighth_House", "Ninth_House", "Tenth_House", "Eleventh_House", "Twelfth_House"]
                is_day_chart = getattr(sun_obj, "house", "") in day_houses
                if is_day_chart:
                    pf_abs = (asc_obj.abs_pos + moon_obj.abs_pos - sun_obj.abs_pos) % 360
                else:
                    pf_abs = (asc_obj.abs_pos + sun_obj.abs_pos - moon_obj.abs_pos) % 360
                    
                planets_list.append({
                    "name": "Fortune",
                    "sign": SIGNS_SHORT[int(pf_abs // 30)], 
                    "sign_id": int(pf_abs // 30),
                    "degree": pf_abs % 30,
                    "abs_pos": pf_abs,
                    "house": get_house_for_degree(pf_abs, houses_list),
                    "is_retro": False, "speed": 0.0, "is_stationary": False
                })
        except Exception as e:
            print(f"[ENGINE ERROR] Ошибка расчета фиктивных точек: {e}")

        # 🔥 ВСТАВЛЯЕМ УГЛЫ КАРТЫ ОБРАТНО (используем истинную меридианную долготу MC/IC из Swiss Ephemeris,
        # критично для Equal и Whole Sign, где X дом не совпадает с астрономическим MC)
        true_mc_abs: Optional[float] = None
        true_asc_abs: Optional[float] = None
        try:
            _, ascmc_true = swe.houses(subject.julian_day, float(inp.lat), float(inp.lon), b"E")
            if len(ascmc_true) >= 2:
                true_asc_abs = float(ascmc_true[0]) % 360.0
                true_mc_abs = float(ascmc_true[1]) % 360.0
        except Exception:
            pass

        angles = [
            ("Ascendant", getattr(subject, "first_house", None), true_asc_abs),
            ("Descendant", getattr(subject, "seventh_house", None), (true_asc_abs + 180.0) % 360.0 if true_asc_abs is not None else None),
            ("Medium_Coeli", getattr(subject, "tenth_house", None), true_mc_abs),
            ("Imum_Coeli", getattr(subject, "fourth_house", None), (true_mc_abs + 180.0) % 360.0 if true_mc_abs is not None else None),
        ]
        for ang_name, ang_obj, exact_abs in angles:
            if ang_obj is not None or exact_abs is not None:
                ang_abs = exact_abs if exact_abs is not None else float(getattr(ang_obj, "abs_pos", 0.0)) % 360.0
                ang_sign_id = int(ang_abs // 30) % 12
                planets_list.append({
                    "name": ang_name,
                    "sign": SIGNS_SHORT[ang_sign_id],
                    "sign_id": ang_sign_id,
                    "degree": ang_abs % 30.0,
                    "abs_pos": ang_abs,
                    "house": None, "is_retro": False, "speed": 0.0, "is_stationary": False
                })

        # Маршрутизация системы домов (Whole Sign при |lat| >= 60.0)
        hs_config = determine_house_system(latitude=float(inp.lat), preferred_system=inp.house_system)
        from app.engine.core.utils import compute_tz_metadata
        tz_meta = compute_tz_metadata(
            date_str=inp.date,
            time_str=inp.time,
            tz_str=getattr(inp, "iana_tz", None) or inp.tz,
            lat=float(inp.lat),
            lon=float(inp.lon),
            utc_offset_override=getattr(inp, "utc_offset_override", None),
        )

        # Собираем базовый результат
        res = {
            "meta": {
                "engine": "kerykeion_v5",
                "subject": inp.name,
                "datetime": f"{norm_date(inp.date)}T{inp.time}",
                "location": {"lat": inp.lat, "lon": inp.lon},
                "chart_ruler": chart_ruler,
                "house_system": hs_config.house_system_code,
                "house_system_used": hs_config.system_name,
                "is_system_auto_switched": hs_config.is_auto_switched,
                "house_system_reason": hs_config.reason,
                "resolved_utc_offset": tz_meta["resolved_utc_offset"],
                "utc_source": tz_meta["utc_source"],
                "tz_warning": tz_meta["tz_warning"],
            },
            "resolved_utc_offset": tz_meta["resolved_utc_offset"],
            "utc_source": tz_meta["utc_source"],
            "tz_warning": tz_meta["tz_warning"],
            "house_system_used": hs_config.system_name,
            "is_system_auto_switched": hs_config.is_auto_switched,
            "house_system_reason": hs_config.reason,
            "house_system_code": hs_config.house_system_code,
            "planets": planets_list,
            "houses": houses_list
        }

        # 🔥 ПРИМЕНЯЕМ СИСТЕМУ КООРДИНАТ / АЙАНАМШУ (Tropical, Sidereal, RA, Draconic, Spring Equinox)
        if inp.coord_system:
            self._apply_coord_system(planets_list, houses_list, subject, inp.coord_system)

        # Рассчитываем статусы Казими / Сожжение / Под лучами, слой, критические градусы и правило 5° до куспида
        self._apply_solar_status(planets_list)
        self._enrich_natal_flags(planets_list, houses_list)

        # Быстрая разметка управителей домов и резидентов (O(1), доступна даже в lite-режиме)
        from app.engine.analyzers.houses_analyzer import get_ruler_for_sign, get_co_ruler_for_sign, MAJOR_PLANETS, NON_PLANET_OBJECTS
        _pmap_lite = {p.get("name"): p for p in planets_list if p.get("name")}
        _in_h: Dict[int, List[str]] = {h: [] for h in range(1, 13)}
        _maj_in_h: Dict[int, List[str]] = {h: [] for h in range(1, 13)}
        for _p in planets_list:
            _pn = _p.get("name")
            _ph = _p.get("house")
            if _pn and _pn not in NON_PLANET_OBJECTS and isinstance(_ph, int) and 1 <= _ph <= 12:
                _in_h[_ph].append(_pn)
                if _pn in MAJOR_PLANETS:
                    _maj_in_h[_ph].append(_pn)
        for h_data in houses_list:
            _h_num = int(h_data.get("house") or 0)
            _csign = str(h_data.get("sign") or "")
            _ruler = get_ruler_for_sign(_csign)
            _co_ruler = get_co_ruler_for_sign(_csign)
            _r_obj = _pmap_lite.get(_ruler) or {}
            h_data.update({
                "is_empty": len(_maj_in_h.get(_h_num, [])) == 0,
                "planets": _in_h.get(_h_num, []),
                "cusp_sign": _csign,
                "ruler_planet": _ruler,
                "co_ruler_planet": _co_ruler,
                "ruler_house": _r_obj.get("house"),
                "ruler_sign": _r_obj.get("sign"),
            })

        # 🔥 ВЫХОДИМ, ЕСЛИ НУЖЕН ТОЛЬКО LITE
        if lite:
            return res

        chart_data = ChartDataFactory.create_natal_chart_data(subject)
        chart_dump = chart_data.model_dump(mode="json")
        chart_dump["planets"] = planets_list
        chart_dump["houses"] = houses_list

        # === ТЯЖЕЛЫЕ АНАЛИЗАТОРЫ (выполняются только для полной натальной карты) ===
        clean_aspects = calculate_natal_aspects(planets_list, subject.julian_day, custom_orbs=getattr(inp, "custom_orbs", None))

        # 🔥 АНАЛИЗАТОР ДОМОВ (В houses оставляем компактные метаданные без дубля ruler_aspects)
        houses_analysis = analyze_houses(houses_list, planets_list, clean_aspects)
        for h_data, h_analysis in zip(houses_list, houses_analysis):
            h_data.update({
                "is_empty": h_analysis["is_empty"],
                "planets": h_analysis["planets"],
                "cusp_sign": h_analysis["cusp_sign"],
                "ruler_planet": h_analysis["ruler_planet"],
                "co_ruler_planet": h_analysis["co_ruler_planet"],
            })

        comp_patterns = find_compensatory_patterns(clean_aspects, as_dict=True).get("compensatory_patterns", [])
        psychosomatic_diag = detect_psychosomatic_loop(
            houses_list, planets_list, clean_aspects, compensatory_patterns=comp_patterns
        )
        therapeutic_prof = calculate_therapeutic_profile(
            houses_list, planets_list, clean_aspects
        )
        house_linkage_graph = parse_house_linkages(houses_list, planets_list)
        core_planet_status, extra_planet_status = calculate_planet_status_split(clean_aspects)

        res.update({
            "aspects": clean_aspects,
            "houses_analysis": houses_analysis,
            "jones_pattern": calculate_jones_pattern(planets_list),
            "dominants": calculate_dominants(planets_list, houses_list, clean_aspects),
            "aspect_patterns": calculate_aspect_patterns(clean_aspects),
            "compensatory_patterns": comp_patterns,
            "psychosomatic_diagnosis": psychosomatic_diag.model_dump(exclude_none=True),
            "therapeutic_profile": therapeutic_prof.model_dump(exclude_none=True),
            "house_linkages": house_linkage_graph.model_dump(mode="json"),
            "planet_status": core_planet_status,
            "extra_status": extra_planet_status,
            "compensatory": get_compensatory_data(planets_list, clean_aspects),
            "balance": {
                "elements": chart_dump.get("element_distribution"),
                "qualities": chart_dump.get("quality_distribution")
            }
        })
        res["mineral_profile"] = build_chart_mineral_profile(res)
        
        return res

    def _apply_coord_system(self, planets_list: List[Dict[str, Any]], houses_list: List[Dict[str, Any]], subject, coord_system: str):
        if not coord_system or coord_system == "tropical":
            return

        shift = 0.0
        is_ra = (coord_system == "ra")

        SWISSEPH_AYANAMSAS = {
            "fagan": getattr(swe, "SIDM_FAGAN_BRADLEY", 0),
            "lahiri": getattr(swe, "SIDM_LAHIRI", 1),
            "deluce": getattr(swe, "SIDM_DELUCE", 2),
            "raman": getattr(swe, "SIDM_RAMAN", 3),
            "ushashashi": getattr(swe, "SIDM_USHASHASHI", 4),
            "krishnamurti": getattr(swe, "SIDM_KRISHNAMURTI", 5),
            "djwhalkhul": getattr(swe, "SIDM_DJWHAL_KHUL", 6),
            "yukteshwar": getattr(swe, "SIDM_YUKTESHWAR", 7),
            "jnbhasin": getattr(swe, "SIDM_JN_BHASIN", 8),
            "takra": getattr(swe, "SIDM_BABYL_KUGLER1", 9),
            "hipparchos": getattr(swe, "SIDM_HIPPARCHOS", 15),
            "sassanian": getattr(swe, "SIDM_SASSANIAN", 16),
            "j2000": getattr(swe, "SIDM_J2000", 18),
            "j1900": getattr(swe, "SIDM_J1900", 19),
            "b1950": getattr(swe, "SIDM_B1950", 20),
            "citra": getattr(swe, "SIDM_TRUE_CITRA", 27),
            "revati": getattr(swe, "SIDM_TRUE_REVATI", 28),
            "pushya": getattr(swe, "SIDM_TRUE_PUSHIA", 29),
            "galactic_cmid": getattr(swe, "SIDM_GALCENT_MULA_WILHELM", 30),
            "galactic_ccap": getattr(swe, "SIDM_GALCENT_COCHRANE", 31),
            "galactic_iau": getattr(swe, "SIDM_GALEQ_IAU1958", 32),
            "mula": getattr(swe, "SIDM_TRUE_MULA", 35),
            "galactic0": getattr(swe, "SIDM_GALCENT_0SAG", 36),
            "valens": getattr(swe, "SIDM_VALENS_MOON", 37),
            "aldebaran": getattr(swe, "SIDM_ALDEBARAN_15TAU", 14),
            "larry": getattr(swe, "SIDM_LAHIRI", 1),
            "galactic_cgil": getattr(swe, "SIDM_GALCENT_0SAG", 36),
            "galactic_eq": getattr(swe, "SIDM_GALEQ_IAU1958", 32),
            "galactic": getattr(swe, "SIDM_GALCENT_0SAG", 36),
            "galactic_fio": getattr(swe, "SIDM_GALCENT_0SAG", 36),
            "galactic_mid": getattr(swe, "SIDM_GALCENT_MULA_WILHELM", 30),
        }

        if coord_system == "draconic":
            node = next((p for p in planets_list if p["name"] in ["True_North_Lunar_Node", "Mean_North_Lunar_Node"]), None)
            if node:
                shift = node["abs_pos"]
        elif coord_system.startswith("vlastni_"):
            try:
                deg_offset = float(coord_system.replace("vlastni_", ""))
                shift = deg_offset
            except Exception:
                shift = 0.0
        elif coord_system in SWISSEPH_AYANAMSAS:
            sid_mode = SWISSEPH_AYANAMSAS[coord_system]
            try:
                swe.set_sid_mode(sid_mode)
                shift = swe.get_ayanamsa_ut(subject.julian_day)
            except Exception as e:
                print(f"[ENGINE ERROR] SwissEphem ayanamsa error: {e}")
                shift = 24.13

        eps_rad = (23.439 * math.pi) / 180.0

        def transform_pos(orig_pos: float) -> float:
            if is_ra:
                rad = (orig_pos * math.pi) / 180.0
                y = math.sin(rad) * math.cos(eps_rad)
                x = math.cos(rad)
                ra_deg = (math.atan2(y, x) * 180.0) / math.pi
                return (ra_deg % 360 + 360) % 360
            else:
                return (orig_pos - shift + 360) % 360

        for p in planets_list:
            new_pos = transform_pos(p["abs_pos"])
            p["abs_pos"] = new_pos
            p["sign_id"] = int(new_pos // 30) % 12
            p["sign"] = SIGNS_SHORT[p["sign_id"]]
            p["degree"] = new_pos % 30

        for h in houses_list:
            new_pos = transform_pos(h["abs_pos"])
            h["abs_pos"] = new_pos
            h["sign_id"] = int(new_pos // 30) % 12
            h["sign"] = SIGNS_SHORT[h["sign_id"]]
            h["degree"] = new_pos % 30

# === ГЛАВНЫЙ МЕТОД ТРАНЗИТОВ ===
    def transits(self, natal_inp: BirthInput, transit_date: str, extra_house_grids: Optional[Dict[str, List[Dict]]] = None) -> Dict[str, Any]:
        return calculate_transits_fast(natal_inp, transit_date, extra_house_grids=extra_house_grids)
    
    # === ГЛАВНЫЙ МЕТОД ПРОГНОЗА НА МЕСЯЦ ===
    def monthly_overview(self, natal_inp: BirthInput, year: int, month: int) -> Dict[str, Any]:
        import calendar
        from datetime import datetime, timedelta
        from app.engine.core.utils import get_house_for_degree
        
        print(f"\n[ENGINE START] Monthly Overview for {natal_inp.name} - {year}-{month:02d}")
        
        # 1. Получаем натал пользователя
        natal_data = self.natal(natal_inp)
        natal_houses = natal_data["houses"]
        natal_planets = {p["name"]: p for p in natal_data["planets"]}
        
        num_days = calendar.monthrange(year, month)[1]
        
        ingresses = []
        stations = []
        active_macro_aspects = set() # Используем set, чтобы избежать дубликатов за каждый день
        lunations = []
        
        prev_state = {}
        prev_sun_moon_dist = None
        
        # Медленные планеты и фиктивные точки, задающие фон месяца
        macro_planets = [
            "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto", 
            "True_North_Lunar_Node", "Mean_North_Lunar_Node", "Lilith", "Mean_Lilith", "Selena"
        ]
        
        ASPECT_ANGLES = {"Conjunction": 0, "Sextile": 60, "Square": 90, "Trine": 120, "Opposition": 180}
        
        # 2. Прокручиваем каждый день месяца
        for day in range(1, num_days + 1):
            date_str = f"{year:04d}-{month:02d}-{day:02d}"
            
            # Болванка транзита на середину дня
            t_inp = BirthInput(
                name="Transit", date=date_str, time="12:00:00",
                tz=natal_inp.tz, lat=natal_inp.lat, lon=natal_inp.lon 
            )
            
            t_chart = self.natal(t_inp)
            t_planets = {p["name"]: p for p in t_chart["planets"]}
            
            # --- АНАЛИЗ ИНГРЕССИЙ И РАЗВОРОТОВ ---
            for p_name, p_data in t_planets.items():
                if p_name not in prev_state:
                    prev_state[p_name] = p_data
                    continue
                
                prev_p = prev_state[p_name]
                
                # Ингрессия в Знак (Игнорируем быструю Луну)
                if p_name != "Moon" and p_data.get("sign_id") != prev_p.get("sign_id"):
                    ingresses.append(f"{date_str}: {p_name} входит в знак {p_data.get('sign')}")
                
                # Ингрессия в Натальный Дом (Игнорируем Луну)
                curr_house = get_house_for_degree(p_data["abs_pos"], natal_houses)
                prev_house = get_house_for_degree(prev_p["abs_pos"], natal_houses)
                if p_name != "Moon" and curr_house != prev_house:
                    ingresses.append(f"{date_str}: {p_name} переходит в {curr_house}-й натальный дом")
                
                # Развороты (Ретроградность / Директность)
                if p_data.get("is_retro") != prev_p.get("is_retro"):
                    direction = "начинает ретроградное движение" if p_data.get("is_retro") else "возвращается в прямое движение"
                    stations.append(f"{date_str}: {p_name} {direction}")
                
                prev_state[p_name] = p_data
                
            # --- АНАЛИЗ МАКРО-АСПЕКТОВ ---
            for t_name in macro_planets:
                t_p = t_planets.get(t_name)
                if not t_p: continue
                
                for n_name, n_p in natal_planets.items():
                    # Смотрим аспекты от медленных только к личным планетам и углам
                    if n_name not in ["Sun", "Moon", "Mercury", "Venus", "Mars", "Ascendant", "Medium_Coeli"]:
                        continue
                        
                    for aspect_name, angle in ASPECT_ANGLES.items():
                        dist = abs(t_p["abs_pos"] - n_p["abs_pos"])
                        if dist > 180: dist = 360 - dist
                        
                        # Если аспект точный (орб меньше 1.5 градуса), фиксируем его
                        orb = abs(dist - angle)
                        if orb <= 1.5: 
                            active_macro_aspects.add(f"Транзитный(ая) {t_name} делает {aspect_name} к натальному(ой) {n_name}")

            # --- АНАЛИЗ ЛУНАЦИЙ (Новолуния / Полнолуния) ---
            sun = t_planets.get("Sun")
            moon = t_planets.get("Moon")
            if sun and moon:
                # Дистанция между Луной и Солнцем (от 0 до 360)
                dist = (moon["abs_pos"] - sun["abs_pos"]) % 360
                
                if prev_sun_moon_dist is not None:
                    # Новолуние (пересечение 0 градусов)
                    if prev_sun_moon_dist > 345 and dist < 15:
                        lunation_house = get_house_for_degree(moon["abs_pos"], natal_houses)
                        lunations.append(f"{date_str}: Новолуние в {moon['sign']} ({lunation_house}-й натальный дом)")
                        
                    # Полнолуние (пересечение 180 градусов)
                    if prev_sun_moon_dist < 180 and dist >= 180:
                        lunation_house = get_house_for_degree(moon["abs_pos"], natal_houses)
                        lunations.append(f"{date_str}: Полнолуние в {moon['sign']} ({lunation_house}-й натальный дом)")
                        
                prev_sun_moon_dist = dist

        return {
            "meta": {"type": "monthly_overview", "year": year, "month": month, "target": natal_inp.name},
            "macro_trends": list(active_macro_aspects), # Превращаем set обратно в list для JSON
            "ingresses": ingresses,
            "stations": stations,
            "lunations": lunations
        }

    # === ГЛАВНЫЙ МЕТОД ГРАФИЧЕСКИХ ЭФЕМЕРИД ===
    def graphical_ephemeris(self, natal_inp: BirthInput, start_date: str, end_date: str, step_days: int = 5) -> Dict[str, Any]:
        return calculate_graphical_ephemeris_fast(natal_inp, start_date, end_date, step_days=step_days)

    # === ГЛАВНЫЙ МЕТОД ГОДОВОЙ ДИАГРАММЫ ГАНТА ТРАНЗИТОВ ===
    def annual_gantt_transits(self, natal_inp: BirthInput, year: int, include_minor: bool = False) -> Dict[str, Any]:
        return calculate_annual_gantt_fast(natal_inp, year, include_minor=include_minor)

    # === ГЛАВНЫЙ МЕТОД ХОРАРА ===
    def horary(self, inp: BirthInput, question: str) -> Dict[str, Any]:
        chart = self.natal(inp)
        
        # Находим Солнце, чтобы понять дневная карта или ночная
        sun = next((p for p in chart["planets"] if p["name"] == "Sun"), None)
        sun_pos = sun["abs_pos"] if sun else 0.0
        
        # Дневная карта, если Солнце в домах над горизонтом (с 7 по 12)
        # Обрати внимание: если дом не определился (None), считаем по умолчанию дневной
        is_day_chart = True
        if sun and sun.get("house"):
            is_day_chart = sun["house"] >= 7

        from app.engine.calculators.dignities_calc import get_essential_dignities
        
        self._apply_solar_status(chart["planets"])
        enriched_planets = []

        for p in chart["planets"]:
            p["in_via_combusta"] = False
            if 195.0 <= p["abs_pos"] <= 225.0:
                p["in_via_combusta"] = True
                
            # 🔥 НОВОЕ: Считаем эссенциальные достоинства
            # Считаем только для реальных планет, узлам и фиктивным точкам это не нужно
            if p["name"] in ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]:
                p["dignities"] = get_essential_dignities(p["name"], p["sign_id"], p["degree"], is_day_chart)

            enriched_planets.append(p)
            
        chart["planets"] = enriched_planets
        chart["meta"]["type"] = "horary"
        chart["meta"]["question"] = question
        chart["meta"]["is_day_chart"] = is_day_chart # Отдадим на фронт для справки
        return chart

    # === ГЛАВНЫЙ МЕТОД СИНАСТРИИ (БЫСТРЫЙ DIRECT SWISSEPH + SYN_V4) ===
    def synastry(self, p1: BirthInput, p2: BirthInput, relation_kind: str = "love") -> Dict[str, Any]:
        return calculate_fast_synastry_payload(p1, p2, relation_kind=relation_kind)
    
    # === ГЛАВНЫЙ МЕТОД КОМПОЗИТА (Метод Роберта Хэнда на прямом swisseph) ===
    def composite(self, p1: BirthInput, p2: BirthInput, relation_kind: str = "love") -> Dict[str, Any]:
        return calculate_composite_fast(p1, p2, relation_kind=relation_kind)
    
    # === ГЛАВНЫЙ МЕТОД SVG НАТАЛА ===
    def get_natal_svg(self, inp: BirthInput) -> str:
            subject = self.build_subject(inp)
            return build_natal_svg(subject)
    
    # === ГЛАВНЫЙ МЕТОД КОНТЕНТ-ГОРОСКОПА ПО ЗНАКАМ ===
    def content_horoscope(self, sign: str, start_date: str, end_date: str) -> Dict[str, Any]:
        print(f"\n[ENGINE] Генерация контентных событий для {sign} с {start_date} по {end_date}")
        return generate_content_events(sign, start_date, end_date)
    
    # === ГЛАВНЫЙ МЕТОД ЛУННОГО КАЛЕНДАРЯ ===
    def lunar_calendar(self, start_date: str, end_date: str) -> Dict[str, Any]:
        print(f"\n[ENGINE] Генерация Лунного календаря с {start_date} по {end_date}")
        return generate_lunar_calendar(start_date, end_date)

    # === АСТРОПОГОДА ДНЯ И 12 ИНДЕКСОВ ЗНАКОВ ===
    def sky_weather(self, target_date: str) -> Dict[str, Any]:
        return generate_sky_weather(target_date)
    
    # === ГЛАВНЫЙ МЕТОД ФИРДАРОВ ===
    def firdaria(self, natal_inp: BirthInput, target_date: str) -> Dict[str, Any]:
        print(f"\n[ENGINE] Фирдары для {natal_inp.name} на {target_date}")
        from app.engine.calculators.firdaria_calc import calculate_firdaria
        
        # 1. Получаем натальную карту (lite=True достаточно для определения день/ночь и домов планет)
        chart = self.natal(natal_inp, lite=True)
        
        # 2. Определяем день или ночь
        sun = next((p for p in chart["planets"] if p["name"] == "Sun"), None)
        is_day_chart = True
        if sun and sun.get("house"):
            is_day_chart = sun["house"] >= 7
            
        # 3. Считаем периоды
        firdaria_res = calculate_firdaria(natal_inp.date, target_date, is_day_chart)
        
        # 4. Находим, в каких домах стоят управители периода
        major_house = next((p["house"] for p in chart["planets"] if p["name"] == firdaria_res["major_planet"]), None)
        minor_house = next((p["house"] for p in chart["planets"] if p["name"] == firdaria_res["minor_planet"]), None)
        
        return {
            "meta": {
                "type": "firdaria",
                "target_date": target_date,
                "is_day_chart": is_day_chart,
                "house_system": chart.get("house_system_code") or natal_inp.house_system,
            },
            "current_period": {
                "major_planet": firdaria_res["major_planet"],
                "major_house": major_house,
                "minor_planet": firdaria_res["minor_planet"],
                "minor_house": minor_house,
                "cycle_age": firdaria_res["cycle_age"]
            }
        }

    # === ГЛАВНЫЙ МЕТОД ДИРЕКЦИЙ ===
    def directions(self, natal_inp: BirthInput, target_date: str, mode: str = "symbolic", orb: float = 1.0) -> Dict[str, Any]:
        print(f"\n[ENGINE] Расчет Дирекций для {natal_inp.name} на {target_date} (режим: {mode}, орб: {orb}°)")

        # 1. Получаем натальную карту (lite=True для быстрого расчёта дирекций)
        natal_chart = self.natal(natal_inp, lite=True)
        natal_planets = natal_chart["planets"]
        natal_houses = natal_chart["houses"]

        # 2. Вычисляем дугу дирекций и возраст
        natal_jd_utc = get_natal_jd_utc(natal_inp)
        arc_degrees, age_in_years = calculate_direction_arc(natal_inp, target_date, mode=mode)

        # 3. Рассчитываем дирекционную карту
        directed_chart = calculate_directed_chart(natal_planets, natal_houses, arc_degrees)

        # 4. Быстрая 5-летняя хронология пиков и ингрессии +-1 год (< 10ms)
        yearly_peaks, conv = scan_five_year_timeline(
            natal_planets=natal_planets,
            natal_jd_utc=natal_jd_utc,
            target_date=target_date,
            mode=mode,
        )

        # 5. Рассчитываем дирекционные аспекты с умной приоритизацией и точными месяцами экзактов
        dir_aspects = calculate_directional_aspects(
            directed_planets=directed_chart["planets"],
            directed_houses=directed_chart["houses"],
            natal_planets=natal_planets,
            natal_houses=natal_houses,
            max_orb=orb,
            arc_degrees=arc_degrees,
            conv=conv,
            target_date=target_date,
        )
        ingresses = compute_sign_ingresses(
            natal_planets=natal_planets,
            natal_jd_utc=natal_jd_utc,
            target_date=target_date,
            mode=mode,
            converter=conv,
        )
        house_ingresses = compute_house_ingresses(
            natal_planets=natal_planets,
            natal_houses=natal_houses,
            natal_jd_utc=natal_jd_utc,
            target_date=target_date,
            mode=mode,
            converter=conv,
        )
        nearest_ingress = (
            None
            if ingresses
            else find_nearest_sign_ingress(
                natal_planets=natal_planets,
                natal_jd_utc=natal_jd_utc,
                target_date=target_date,
                mode=mode,
            )
        )
        year_intensity_score = compute_year_intensity_score(
            aspects=dir_aspects,
            ingresses=ingresses,
            yearly_peaks=yearly_peaks,
            target_date=target_date,
        )

        return {
            "meta": {
                "type": "directions",
                "algo_version": "directions_v5",
                "mode": mode,
                "target_date": target_date,
                "age_in_years": round(age_in_years, 2),
                "arc_degrees": round(arc_degrees, 4),
                "max_orb": orb,
                "target": natal_inp.name,
                "house_system": natal_chart.get("house_system_code") or natal_inp.house_system,
                "year_intensity_score": year_intensity_score,
            },
            "natal_chart": {
                "planets": natal_planets,
                "houses": natal_houses,
            },
            "directed_chart": directed_chart,
            "aspects": dir_aspects,
            "ingresses": ingresses,
            "house_ingresses": house_ingresses,
            "nearest_ingress": nearest_ingress,
            "yearly_peaks": yearly_peaks,
        }

# === ГЛАВНЫЙ МЕТОД РЕКТИФИКАЦИИ ===
    def rectify(
        self, 
        natal_inp: BirthInput, 
        events: List[Dict[str, Any]], 
        mode: str = "symbolic", 
        max_orb: float = 1.0,
        start_time: str = "00:00", # 🔥 Принимаем начало окна
        end_time: str = "23:59"     # 🔥 Принимаем конец окна
    ) -> Dict[str, Any]:
        print(f"\n[ENGINE START] Auto-Rectification for {natal_inp.name} (Window: {start_time} - {end_time})")

        noon_inp = BirthInput(
            name=natal_inp.name,
            date=natal_inp.date,
            time="12:00:00",
            tz=natal_inp.tz,
            lat=natal_inp.lat,
            lon=natal_inp.lon,
            house_system=natal_inp.house_system,
            node_type=natal_inp.node_type
        )
        base_chart = self.natal(noon_inp, lite=True)
        natal_planets = base_chart["planets"]
        natal_houses  = base_chart["houses"]

        return calculate_rectification(
            natal_inp=natal_inp,
            natal_planets=natal_planets,
            natal_houses=natal_houses,
            events=events,
            mode=mode,
            max_orb=max_orb,
            start_time=start_time, # 🔥 Прокидываем в калькулятор
            end_time=end_time      # 🔥 Прокидываем в калькулятор
        )

    def verify_rectification(
        self,
        natal_inp: BirthInput,
        candidate_times: List[str],
        events: List[Dict[str, Any]],
        mode: str = "symbolic",
        max_orb: float = 1.0,
        include_natal_chart: bool = False,
    ) -> Dict[str, Any]:
        noon_inp = BirthInput(
            name=natal_inp.name,
            date=natal_inp.date,
            time="12:00:00",
            tz=natal_inp.tz,
            lat=natal_inp.lat,
            lon=natal_inp.lon,
            house_system=natal_inp.house_system,
            node_type=natal_inp.node_type,
        )
        base_chart = self.natal(noon_inp, lite=True)
        result = verify_rectification_minutes(
            natal_inp=natal_inp,
            natal_planets=base_chart["planets"],
            candidate_times=candidate_times,
            events=events,
            mode=mode,
            max_orb=max_orb,
        )
        if include_natal_chart and candidate_times:
            effective_hs = (result.get("meta") or {}).get("house_system_used") or natal_inp.house_system
            target_t = str(candidate_times[0] or "12:00").strip()
            t_full = f"{target_t}:00" if len(target_t) == 5 else target_t
            target_inp = BirthInput(
                name=natal_inp.name,
                date=natal_inp.date,
                time=t_full,
                tz=natal_inp.tz,
                lat=natal_inp.lat,
                lon=natal_inp.lon,
                house_system=effective_hs,
                node_type=natal_inp.node_type,
            )
            result["natal_chart"] = self.natal(target_inp, lite=False)
        return result

    # === ГЛАВНЫЙ МЕТОД ПОИСКА ЛУЧШИХ ГОРОДОВ (ASTRO-RELOCATION) ===
    def search_best_cities(
        self,
        natal_inp: BirthInput,
        goal_key: str = "career_and_business",
        top_n: int = 5,
        country_codes: Optional[List[str]] = None,
        region: Optional[str] = None,
        mode: str = "best",
        precomputed_acg: Optional[Dict[str, Any]] = None,
        precomputed_ls: Optional[Dict[str, Any]] = None,
        precomputed_parans: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        from app.engine.analyzers.astro_goals_matrix import get_goal_profile
        from app.engine.core.utils import get_utc_jd_from_input
        from app.engine.geo_engine import (
            GeoAstroEngine,
            RELOCATION_ALGO_VERSION,
            _KARMIC_EXTRA_PLANETS,
            normalize_atlas_goal,
        )
        from app.geo.regions import get_macroregion, normalize_region

        geo_engine = GeoAstroEngine()
        mode_norm = str(mode or "best").strip().lower()
        goal_norm = normalize_atlas_goal(goal_key)
        region_norm = normalize_region(region) if region else "world"

        # Режимы Атласа стран: caution (зоны осторожности) и country_check (проверка статуса страны / нейтральный фон)
        if mode_norm in ("caution", "country_check"):
            cc_arg = country_codes[0].upper() if country_codes and len(country_codes) > 0 else None
            atlas = geo_engine.build_country_rankings(
                inp=natal_inp,
                goal_key=goal_norm,
                region=region_norm,
                country_code=cc_arg,
            )
            if mode_norm == "caution":
                caution_cities = (atlas.get("caution_zones") or {}).get("top_cities", [])[:top_n]
                if country_codes:
                    up = {c.upper() for c in country_codes}
                    caution_cities = [c for c in caution_cities if c.get("country_code") in up]
                return {
                    "meta": {
                        "type": "caution_zones_search",
                        "mode": "caution",
                        "algo_version": RELOCATION_ALGO_VERSION,
                        "goal_key": goal_norm,
                        "region": region_norm,
                        "country_filters": country_codes,
                    },
                    "top_cities": caution_cities,
                    "caution_zones": atlas.get("caution_zones"),
                }

            sel = atlas.get("selected_country") or {}
            return {
                "meta": {
                    "type": "country_check",
                    "mode": "country_check",
                    "algo_version": RELOCATION_ALGO_VERSION,
                    "goal_key": goal_norm,
                    "region": region_norm,
                    "country_code": sel.get("country_code"),
                    "country_status": sel.get("status"),
                    "is_neutral_background": sel.get("is_neutral_background", False),
                    "best_sphere": sel.get("best_sphere"),
                    "strong_cities_count": sel.get("strong_cities_count", 0),
                },
                "selected_country": sel,
                "top_cities": (sel.get("cities") or [])[:top_n],
                "top_countries": atlas.get("top_countries", []),
            }

        # 1. Получаем профиль цели из матрицы (исключая астероиды вне режима karma)
        profile = get_goal_profile(goal_key)
        raw_target_planets = list(profile.get("target_planets", []))
        if goal_norm != "karma":
            target_planets = [p for p in raw_target_planets if p not in _KARMIC_EXTRA_PLANETS]
        else:
            target_planets = raw_target_planets
        malefics = profile.get("avoid_hard_aspects_from", [])

        # 2. Строим лёгкую натальную карту (lite=True) и только аспекты без тяжёлых анализаторов
        natal_chart = self.natal(natal_inp, lite=True)
        jd_ut = get_utc_jd_from_input(natal_inp)
        natal_aspects = calculate_natal_aspects(natal_chart.get("planets", []), jd_ut)

        # 3. SAFETY CHECK: Ищем пораженные целевые планеты в натале
        afflicted_planets = set()
        safety_warnings = []

        for asp in natal_aspects:
            if asp["type"] in ["square", "opposition"]:  # Нас волнуют только жесткие аспекты
                p1, p2 = asp["p1"], asp["p2"]
                if p1 in target_planets and p2 in malefics:
                    afflicted_planets.add(p1)
                    safety_warnings.append(f"Planet {p1} is afflicted by {p2} ({asp['type']}). Lines of {p1} are considered risky and excluded from scoring.")
                elif p2 in target_planets and p1 in malefics:
                    afflicted_planets.add(p2)
                    safety_warnings.append(f"Planet {p2} is afflicted by {p1} ({asp['type']}). Lines of {p2} are considered risky and excluded from scoring.")

        # 4. Загружаем базу городов (используя кэшированный модуль app.geo.cities)
        from app.geo.cities import get_major_cities
        cities = get_major_cities()
        if not cities:
            print("[ENGINE ERROR] Failed to load major_cities from app.geo.cities")
            return {"error": "Cities database not found"}

        # Фильтрация по странам и/или макрорегиону
        if country_codes:
            upper_codes = {code.upper() for code in country_codes}
            cities = [c for c in cities if c.get("country") in upper_codes]
        elif region_norm != "world":
            cities = [c for c in cities if get_macroregion(c.get("country")) == region_norm]

        if not cities:
            return {
                "meta": {
                    "type": "best_cities_search",
                    "algo_version": RELOCATION_ALGO_VERSION,
                    "region": region_norm,
                    "country_filters": country_codes,
                    "error": "No cities found in the specified countries or region.",
                },
                "top_cities": [],
            }

        # 5. Генерируем (или переиспользуем) сырые линии ACG, LS и широтные параны
        acg_data = precomputed_acg if precomputed_acg is not None else geo_engine.get_astrocartography_lines(natal_inp)
        ls_data = precomputed_ls if precomputed_ls is not None else geo_engine.get_local_space_lines(natal_inp)
        parans = precomputed_parans if precomputed_parans is not None else geo_engine.calculate_parans(jd_ut)

        # 6. Вызываем первичный скоринг из geo_engine (с учетом паранов и пораженных планет)
        raw_cities = geo_engine.calculate_city_scores_combined(
            acg_data=acg_data,
            ls_data=ls_data,
            cities=cities,
            birth_lat=float(natal_inp.lat),
            birth_lon=float(natal_inp.lon),
            goal_key=goal_key,
            parans=parans,
            afflicted_planets=afflicted_planets,
        )

        # 7. Применяем Safety Check: фильтруем аспекты пораженных планет и астероидов (если не karma)
        safe_cities = []
        for city in raw_cities:
            safe_aspects = [
                asp
                for asp in city.get("aspects", [])
                if asp["planet"] not in afflicted_planets
                and (goal_norm == "karma" or asp["planet"] not in _KARMIC_EXTRA_PLANETS)
            ]

            if not safe_aspects:
                continue

            new_total_score = float(sum(asp["score"] for asp in safe_aspects))

            has_acg = any(a["type"] != "ls" for a in safe_aspects)
            has_ls = any(a["type"] == "ls" for a in safe_aspects)
            acg_ls_crossing = has_acg and has_ls

            if acg_ls_crossing:
                new_total_score *= 1.2

            city_parans = city.get("parans") or []
            best_harmonious_strength = max(
                (p.get("strength", 0.0) for p in city_parans if p.get("tone") == "harmonious"),
                default=0.0,
            )
            if best_harmonious_strength > 0:
                new_total_score *= (1.0 + 0.15 * best_harmonious_strength)

            city["aspects"] = safe_aspects
            city["total_score"] = int(round(new_total_score))
            city["is_crossing"] = acg_ls_crossing
            city["acg_ls_crossing"] = acg_ls_crossing

            if city["total_score"] > 0:
                safe_cities.append(city)

        # 8. Сортируем города по убыванию нового чистого балла и применяем диверсификацию Топ-N
        safe_cities.sort(key=lambda x: x.get("total_score", 0), reverse=True)
        if not country_codes:
            from app.engine.geo_engine import select_diversified_top_cities
            top_cities = select_diversified_top_cities(
                safe_cities,
                limit=top_n,
                max_per_country=1,
                min_distance_km=800.0 if region_norm == "world" else 400.0,
                max_per_aspect_pair=2,
                primary_pop_threshold=500_000,
                secondary_pop_threshold=200_000,
                allow_small_fallback=True,
            )
        else:
            top_cities = safe_cities[:top_n]

        # Предупреждения по напряженным паранам в Топ-N
        for city in top_cities:
            for p in city.get("parans") or []:
                if (p.get("nature") or p.get("tone")) in ("challenging", "tense"):
                    warn_msg = (
                        f"Paran {p.get('planet_a') or p.get('p1')} {p.get('angle_a') or p.get('angle1')} x "
                        f"{p.get('planet_b') or p.get('p2')} {p.get('angle_b') or p.get('angle2')} "
                        f"near {city['name']} ({p['delta_km']} km) involves a challenging planet for {goal_key}."
                    )
                    if warn_msg not in safety_warnings:
                        safety_warnings.append(warn_msg)

        return {
            "meta": {
                "type": "best_cities_search",
                "algo_version": RELOCATION_ALGO_VERSION,
                "goal_key": goal_key,
                "goal_name": profile.get("name", ""),
                "target_person": natal_inp.name,
                "safety_warnings": safety_warnings,
                "safety_filtered": len(afflicted_planets) > 0,
                "total_matching_cities": len(safe_cities),
                "country_filters": country_codes,
            },
            "top_cities": top_cities,
        }

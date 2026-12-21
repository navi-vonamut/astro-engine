import swisseph as swe
import datetime
from app.engine.core.models import BirthInput
from app.engine.core.utils import parse_ymd, parse_hm, get_utc_jd_from_input, resolve_tz_offset_hours
from app.engine.analyzers.house_system_router import determine_house_system

def get_utc_jd(inp: BirthInput) -> float:
    """Превращает вводные данные в Julian Day (UTC) (поддерживает и IANA, и фиксированный UTC-оффсет)."""
    return get_utc_jd_from_input(inp)

def find_exact_solar_return_jd(natal_jd_utc: float, year: int, precession_corrected: bool = False) -> float:
    """Ищет точный момент возвращения Солнца (классический или прецессионный)"""
    flags = swe.FLG_SWIEPH | swe.FLG_SPEED
    
    res_natal = swe.calc_ut(natal_jd_utc, swe.SUN, flags)
    sun_natal_lon = res_natal[0][0] 

    # Если включен прецессионный соляр, фиксируем смещение на момент рождения
    ayan_birth = 0.0
    if precession_corrected:
        swe.set_sid_mode(swe.SIDM_FAGAN_BRADLEY) # Стандарт для западной сидерической астрологии
        ayan_birth = swe.get_ayanamsa_ut(natal_jd_utc)

    y_n, m_n, d_n, _ = swe.revjul(natal_jd_utc)
    jd_iter = swe.julday(year, m_n, d_n, 12.0)

    for _ in range(15):
        res = swe.calc_ut(jd_iter, swe.SUN, flags)
        vals = res[0]
        sun_curr_lon = vals[0]
        sun_speed = vals[3]

        # Целевой градус Солнца с поправкой на прецессию
        target_lon = sun_natal_lon
        if precession_corrected:
            ayan_curr = swe.get_ayanamsa_ut(jd_iter)
            target_lon = (sun_natal_lon + (ayan_curr - ayan_birth)) % 360.0

        delta = target_lon - sun_curr_lon
        if delta < -180: delta += 360
        elif delta > 180: delta -= 360

        if abs(delta) < 0.00001:
            break
        
        jd_iter += delta / sun_speed
        
    return jd_iter

def calculate_solar_return_input(natal_inp: BirthInput, year: int, loc_lat: float, loc_lon: float, loc_tz: str, precession_corrected: bool = False) -> BirthInput:
    """Рассчитывает время Соляра и возвращает готовый объект BirthInput"""
    natal_jd_utc = get_utc_jd(natal_inp) 
    
    # Передаем флаг в поисковик
    solar_jd_utc = find_exact_solar_return_jd(natal_jd_utc, year, precession_corrected)
    
    y, m, d, h_decimal_utc = swe.revjul(solar_jd_utc)
    
    # 3. Считаем локальное время для НОВОГО места (поддерживаем IANA и фиксированные оффсеты)
    offset = resolve_tz_offset_hours(str(loc_tz or ""), y, m, d, int(h_decimal_utc % 24), 0)
        
    h_decimal_local = h_decimal_utc + offset
    
    dt_base = datetime.datetime(y, m, d) + datetime.timedelta(hours=h_decimal_local)
    solar_date_str = dt_base.strftime("%Y-%m-%d")
    solar_time_str = dt_base.strftime("%H:%M:%S")
    
    # Возвращаем готовый инпут для движка (с учётом Whole Sign при |lat| >= 60°)
    loc_hs = determine_house_system(latitude=float(loc_lat), preferred_system=natal_inp.house_system or "P")
    return BirthInput(
        name=f"Solar {year}",
        date=solar_date_str,
        time=solar_time_str,
        tz=loc_tz,
        lat=loc_lat,
        lon=loc_lon,
        house_system=loc_hs.house_system_code,
        node_type=natal_inp.node_type or "true",
    )
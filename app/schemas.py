from __future__ import annotations

from typing import List, Optional, Dict, Any, Union, Literal
from pydantic import BaseModel, Field


class NatalChartRequest(BaseModel):
    date: str = Field(..., description="YYYY-MM-DD or YYYY/MM/DD")
    time: Optional[str] = Field("12:00", description="HH:MM:SS (defaults to 12:00 if empty)")
    tz: Optional[str] = Field("+00:00", description="Timezone like +03:00 or Europe/Warsaw")
    tz_offset: Optional[Union[float, str]] = Field(None, description="Optional manual UTC offset hours (e.g. 5.5 or '+05:30')")
    utc_offset_override: Optional[Union[float, str]] = Field(None, description="Alias for manual UTC offset override (-12.0..+14.0)")
    lat: float
    lon: float
    name: Optional[str] = "User"
    house_system: Optional[str] = "P"
    node_type: Optional[str] = "true"
    coord_system: Optional[str] = ""
    custom_orbs: Optional[Dict[str, float]] = None
    lite: Optional[bool] = False


class DailyPredictionRequest(BaseModel):
    date: str
    time: str
    tz: str
    lat: float
    lon: float
    target_date: str = Field(..., description="YYYY-MM-DD or YYYY/MM/DD")
    house_system: Optional[str] = "P"
    node_type: Optional[str] = "true"
    extra_house_grids: Optional[Dict[str, List[Dict[str, Any]]]] = None


class SynastryRequest(BaseModel):
    person1: NatalChartRequest
    person2: NatalChartRequest
    relation_kind: Optional[str] = "love"


class Transit(BaseModel):
    transit_planet: str
    aspect: str
    natal_planet: str
    orb: float
    is_applying: bool = False


class TransitsResponse(BaseModel):
    target_date: str
    transits: List[Transit]

class HoraryRequest(BaseModel):
    lat: float
    lon: float
    question: str
    dt_utc: str
    house_system: Optional[str] = "R"

class SolarReturnRequest(BaseModel):
    user_data: NatalChartRequest = Field(..., description="Данные рождения (Усинск)")
    year: int
    return_lat: float | None = Field(None, description="Широта места пребывания (Н.Новгород)")
    return_lon: float | None = Field(None, description="Долгота места пребывания (Н.Новгород)")
    return_tz: str | None = Field(None, description="Часовой пояс места пребывания")
    lite: Optional[bool] = False

class LunarRequest(BaseModel):
    person: NatalChartRequest = Field(..., description="Данные рождения")
    target_date: str = Field(..., description="Целевая дата в формате YYYY-MM-DD")
    loc_lat: float = Field(..., description="Широта места пребывания")
    loc_lon: float = Field(..., description="Долгота места пребывания")
    loc_tz: str = Field(..., description="Часовой пояс места пребывания")
    lite: Optional[bool] = False

class ProgressionRequest(BaseModel):
    person: NatalChartRequest = Field(..., description="Данные рождения")
    target_date: str = Field(..., description="Целевая дата прогноза (на какой момент смотрим) в формате YYYY-MM-DD")

class ElectionalRequest(BaseModel):
    start_date: str = Field(..., description="Начало периода (YYYY-MM-DD)")
    end_date: str = Field(..., description="Конец периода (YYYY-MM-DD)")
    lat: float
    lon: float
    tz: str
    category: Optional[str] = Field("business", description="Категория подбора даты")
    house_system: Optional[str] = Field("P", description="Предпочтительная система домов (P, W, E, R)")
    natal_data: Optional[Dict[str, Any]] = Field(None, description="Опциональные натальные данные пользователя")

class RelocationRequest(NatalChartRequest):
    target_lat: float
    target_lon: float
    city_name: str
    goal_key: Optional[str] = None

class BulkRelocationRequest(NatalChartRequest):
    coordinates: List[dict] # Ожидаем [{"lat": x, "lon": y, "name": ...}, ...]
    goal_key: Optional[str] = None

class CheckPointRequest(NatalChartRequest):
    target_lat: float
    target_lon: float
    target_name: str

class ContentHoroscopeRequest(BaseModel):
    sign: str = Field(..., description="Короткое имя знака (Ari, Tau, Gem, Can, Leo, Vir, Lib, Sco, Sag, Cap, Aqu, Pis)")
    start_date: str = Field(..., description="Начало периода прогноза (YYYY-MM-DD)")
    end_date: str = Field(..., description="Конец периода прогноза (YYYY-MM-DD)")

class SkyWeatherRequest(BaseModel):
    date: str = Field(..., description="Целевая дата астропогоды дня в формате YYYY-MM-DD")

class DirectionsRequest(BaseModel):
    person: NatalChartRequest = Field(..., description="Данные рождения")
    target_date: str = Field(..., description="Целевая дата прогноза в формате YYYY-MM-DD")
    mode: Optional[str] = Field("symbolic", description="Режим: 'symbolic' (1° = 1 год) или 'solar_arc'")
    orb: Optional[float] = Field(1.0, description="Максимальный орбис в градусах (стандарт 1.0°)")

class LifeEvent(BaseModel):
    target_date: str = Field(..., description="Target date of the event in YYYY-MM-DD format (fallback to English)")
    event_type: str = Field(..., description="Type of the event, e.g., 'marriage', 'childbirth' (fallback to English)")
    weight: float = Field(1.0, description="Weight or importance multiplier of the event, default is 1.0 (fallback to English)")

class RectificationRequest(BaseModel):
    person: NatalChartRequest = Field(..., description="Base natal data. Time is ignored as it will be calculated (fallback to English)")
    events: List[LifeEvent] = Field(..., description="List of significant life events for matching (fallback to English)")
    mode: Optional[str] = Field("symbolic", description="Direction mode, 'symbolic' by default (fallback to English)")
    max_orb: Optional[float] = Field(1.0, description="Maximum allowed orb for aspect matching")
    start_time: Optional[str] = Field("00:00", description="Start of search window HH:MM")
    end_time: Optional[str] = Field("23:59", description="End of search window HH:MM")
    ai_signatures: Optional[dict] = Field(None, description="AI-generated event signatures (optional)")


class RectificationVerifyRequest(BaseModel):
    person: NatalChartRequest = Field(..., description="Base natal data")
    candidate_times: List[str] = Field(..., description="Candidate times in HH:MM format (1..10)")
    events: List[LifeEvent] = Field(..., description="Events to evaluate at candidate minutes")
    mode: Optional[str] = Field("symbolic", description="Direction mode: 'symbolic' or 'solar_arc'")
    max_orb: Optional[float] = Field(1.0, description="Maximum allowed orb for aspect matching")
    include_natal_chart: Optional[bool] = Field(False, description="Include full natal wheel data for the first candidate")


class SearchBestCitiesRequest(BaseModel):
    person: NatalChartRequest = Field(..., description="Базовые данные натальной карты")
    goal_key: Optional[str] = Field("career_and_business", description="Ключ цели (love_and_marriage, career_and_business, relocation_and_home, education_and_spirituality, health_and_vitality, wealth_and_money, travel_and_adventure)")
    top_n: Optional[int] = Field(5, description="Количество лучших городов")
    country_codes: Optional[List[str]] = Field(None, description="Список ISO кодов стран для фильтрации (например ['RU', 'US'])")
    region: Optional[str] = Field(None, description="Макрорегион (world, europe, cis, asia, middle_east, north_america, latin_america, oceania, africa)")
    mode: Optional[str] = Field("best", description="Режим поиска: best, caution или country_check")


class CountryRankingsRequest(BaseModel):
    person: NatalChartRequest = Field(..., description="Базовые данные натальной карты")
    goal_key: Optional[str] = Field("all", description="Сфера или фильтр (all, money, love, home, health, travel, intellect, spirit, karma)")
    region: Optional[str] = Field("world", description="Макрорегион (world, europe, cis, asia, middle_east, north_america, latin_america, oceania, africa)")
    country_code: Optional[str] = Field(None, description="ISO-2 код выбранной страны (например RU, AE, ES)")


class VacationResortsRequest(BaseModel):
    person: NatalChartRequest = Field(..., description="Базовые данные натальной карты")
    vacation_type: Optional[str] = Field("beach", description="Тип отдыха: beach, romantic, spa_retreat, city_break, mountains_active")
    month: Optional[int] = Field(None, description="Месяц поездки 1..12 (опционально)")
    region: Optional[str] = Field("world", description="Регион: world, cis_russia, europe, middle_east, asia, islands, americas, africa")


class SolarVacationResortsRequest(BaseModel):
    person: NatalChartRequest = Field(..., description="Базовые данные натальной карты")
    solar_year: int = Field(..., description="Целевой год Соляра")
    base_lat: Optional[float] = Field(None, description="Широта текущего города")
    base_lon: Optional[float] = Field(None, description="Долгота текущего города")
    base_city: Optional[str] = Field("Home", description="Название текущего города")
    goal: Optional[str] = Field("all", description="Цель года: all, career_money, love, health_energy, joy_travel")
    region: Optional[str] = Field("world", description="Регион: world, cis_russia, europe, middle_east, asia, islands, americas, africa")
    month: Optional[int] = Field(None, description="Месяц поездки 1..12 (по умолчанию месяц дня рождения)")
    precession_corrected: Optional[bool] = Field(False, description="Учет прецессии")


class MatchScoreRequest(BaseModel):
    topic: Literal["career", "education", "sport", "pets", "partner"] = Field(..., description="Модуль подбора: career, education, sport, pets, partner")
    subtype: Optional[str] = Field(None, description="Опциональный подфильтр, например 'dog' или 'all' для pets")
    lang: Optional[str] = Field("ru", description="Локаль вывода (ru, en, es, pt, fr, it, de, ar, tr)")
    birth_date: str = Field(..., description="Дата рождения YYYY-MM-DD")
    birth_time: Optional[str] = Field(None, description="Время рождения HH:MM или None для космограммы")
    has_birth_time: Optional[bool] = Field(None, description="Явный флаг наличия времени рождения; при False строится космограмма 12:00")
    lat: float = Field(55.7558, description="Широта рождения")
    lon: float = Field(37.6173, description="Долгота рождения")
    tz: Optional[str] = Field("UTC", description="IANA-таймзона или строка смещения")
    tz_offset: Optional[float] = Field(None, description="Ручное смещение UTC в часах")
    utc_offset_override: Optional[float] = Field(None, description="Алиас ручного смещения UTC в часах (-12.0..+14.0)")
    house_system: Optional[str] = Field("P", description="Предпочитаемая система домов")
    node_type: Optional[str] = Field("true", description="Тип лунных узлов: true или mean")
    exclude_slug: Optional[str] = Field(None, description="Slug знаменитости, которую исключить из star_matches")
    use_lift: bool = Field(True, description="Использовать ли эмпирический Log-Lift слой")
    lift_override: Optional[Dict[str, Any]] = Field(None, description="Внешняя OOF таблица Log-Lift для честной кросс-валидации")
    include_lift_features: bool = Field(False, description="Служебный флаг для OOF бэктеста")



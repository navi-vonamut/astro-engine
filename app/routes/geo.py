from fastapi import APIRouter, HTTPException, Depends
from typing import List

from app.deps import verify_internal_api_key
from app.engine.core.models import BirthInput
from app.engine.core.utils import get_utc_jd_from_input
from app.engine.geo_engine import GeoAstroEngine, RELOCATION_ALGO_VERSION, LS_ALGO_VERSION
from app.engine.kerykeion_engine import KerykeionEngine
from app.geo.cities import get_major_cities  # Нужен для Astrocartography-Full

from app.schemas import (
    NatalChartRequest, RelocationRequest, 
    BulkRelocationRequest, CheckPointRequest,
    SearchBestCitiesRequest, CountryRankingsRequest,
    VacationResortsRequest, SolarVacationResortsRequest
)


router = APIRouter(
    prefix="/geo",
    tags=["AstroCartography & Relocation"]
)

# Инициализируем наш очищенный движок один раз для этого роутера
geo_engine = GeoAstroEngine()

# Хелпер для конвертации схемы API во внутреннюю модель движка
def to_birth_input(req: NatalChartRequest) -> BirthInput:
    raw_off = getattr(req, "tz_offset", None)
    tz_val = getattr(req, "tz", None) or "UTC"
    if raw_off is not None and str(raw_off).strip() != "":
        try:
            f_off = float(raw_off)
            sign = "+" if f_off >= 0 else "-"
            abs_off = abs(f_off)
            hh = int(abs_off)
            mm = int(round((abs_off - hh) * 60))
            tz_val = f"{sign}{hh:02d}:{mm:02d}"
        except (TypeError, ValueError):
            pass
    return BirthInput(
        name=req.name or "User",
        date=req.date,
        time=req.time,
        tz=tz_val, # Безопасное получение таймзоны (включая ручной tz_offset)
        lat=req.lat,
        lon=req.lon,
        house_system=req.house_system or "P",
        node_type=req.node_type or "true"
    )

# =================================================================
# 1. ПОЛНАЯ КАРТА МИРА (ACG + LS + Города) -> Перенесено из internal
# =================================================================
@router.post("/astrocartography-full")
async def calculate_full_map(req: NatalChartRequest, api_key: str = Depends(verify_internal_api_key)):
    try:
        inp = to_birth_input(req)
        map_data = geo_engine.get_astrocartography_lines(inp)
        ls_data = geo_engine.get_local_space_lines(inp)
        parans = geo_engine.calculate_parans(get_utc_jd_from_input(inp))

        cities = get_major_cities()
        scored_cities = geo_engine.calculate_city_scores_combined(
            map_data, ls_data, cities, float(inp.lat), float(inp.lon), parans=parans
        )

        return {
            "status": "success",
            "algo_version": RELOCATION_ALGO_VERSION,
            "lines": map_data,
            "ls_data": ls_data,
            "cities": scored_cities,
            "parans": parans,
        }
    except Exception as e:
        print(f"❌ CRITICAL ENGINE ERROR: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# =================================================================
# 2. ТОЛЬКО ЛИНИИ ACG
# =================================================================
@router.post("/astrocartography")
async def calculate_astrocartography(req: NatalChartRequest, api_key: str = Depends(verify_internal_api_key)):
    try:
        inp = to_birth_input(req)
        lines = geo_engine.get_astrocartography_lines(inp)
        return {"status": "success", "data": lines}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# =================================================================
# 3. ТОЛЬКО ЛИНИИ LOCAL SPACE -> Перенесено из internal
# =================================================================
@router.post("/local-space")
async def calculate_local_space(req: NatalChartRequest, api_key: str = Depends(verify_internal_api_key)):
    try:
        inp = to_birth_input(req)
        ls_data = geo_engine.get_local_space_lines(inp)
        compass_sectors = geo_engine.build_compass_sectors(ls_data)
        return {
            "status": "success",
            "algo_version": LS_ALGO_VERSION,
            "ls_data": ls_data,
            "compass_sectors": compass_sectors,
        }
    except Exception as e:
        print(f"❌ CRITICAL ENGINE ERROR (Local Space): {e}")
        raise HTTPException(status_code=500, detail=str(e))

# =================================================================
# 4. СЫРЫЕ ДАННЫЕ РЕЛОКАЦИИ ПО ГОРОДАМ
# =================================================================
@router.post("/evaluate_city")
async def evaluate_city(req: RelocationRequest, api_key: str = Depends(verify_internal_api_key)):
    try:
        inp = to_birth_input(req) # Используем ту же схему (работает благодаря наследованию)
        raw_data = geo_engine.get_relocation_raw_data(
            inp,
            req.target_lat,
            req.target_lon,
            req.city_name,
            goal_key=getattr(req, "goal_key", None),
        )
        return {"status": "success", "data": raw_data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
@router.post("/evaluate_cities_bulk")
async def evaluate_cities_bulk(req: BulkRelocationRequest, api_key: str = Depends(verify_internal_api_key)):
    try:
        inp = to_birth_input(req)
        raw_data_list = geo_engine.get_bulk_relocation_raw(
            inp,
            req.coordinates,
            goal_key=getattr(req, "goal_key", None),
        )
        return {"status": "success", "data": raw_data_list}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# =================================================================
# 5. ТОЧЕЧНАЯ ПРОВЕРКА (Клик по карте)
# =================================================================
@router.post("/check_point")
async def check_point(req: CheckPointRequest, api_key: str = Depends(verify_internal_api_key)):
    try:
        inp = to_birth_input(req)
        result = geo_engine.check_single_point(inp, req.target_lat, req.target_lon, req.target_name)
        return {"status": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
@router.post("/check-local-point") # 🔥 Сменил URL с '_' на '-', чтобы совпадало с page.tsx
async def check_local_space_point_route(req: CheckPointRequest, api_key: str = Depends(verify_internal_api_key)):
    try:
        inp = to_birth_input(req)
        result = geo_engine.check_local_space_point(inp, req.target_lat, req.target_lon, req.target_name)
        return {"status": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    

# =================================================================
# 6. LOCAL SPACE CHART (АЗИМУТЫ, ВЫСОТА И ЛОКАЛЬНЫЕ АСПЕКТЫ)
# =================================================================
@router.post("/local-space-chart")
async def local_space_chart_route(req: NatalChartRequest, api_key: str = Depends(verify_internal_api_key)):
    """Возвращает круговую карту Local Space: азимуты, высоту и локальные аспекты"""
    try:
        inp = to_birth_input(req)
        # Вызываем наш новый метод
        data = geo_engine.get_local_space_chart(inp)
        return {"status": "success", "data": data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =================================================================
# 7. ПОИСК ЛУЧШИХ ГОРОДОВ ДЛЯ РЕЛОКАЦИИ ПО ЦЕЛЯМ
# =================================================================
@router.post("/search-best-cities")
async def search_best_cities_route(req: SearchBestCitiesRequest, api_key: str = Depends(verify_internal_api_key)):
    """Ищет лучшие города для релокации с учетом целей пользователя, страны, региона и Safety Check"""
    try:
        inp = to_birth_input(req.person)
        engine = KerykeionEngine()
        result = engine.search_best_cities(
            natal_inp=inp,
            goal_key=req.goal_key or "career_and_business",
            top_n=req.top_n or 5,
            country_codes=req.country_codes,
            region=req.region,
            mode=req.mode or "best",
        )
        return {"status": "success", "data": result}
    except Exception as e:
        print(f"❌ ERROR in /geo/search-best-cities: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/country-rankings")
async def country_rankings_route(req: CountryRankingsRequest, api_key: str = Depends(verify_internal_api_key)):
    """Атлас стран: агрегация 5000+ городов по странам, макрорегионам, зонам осторожности и нейтральному фону"""
    try:
        inp = to_birth_input(req.person)
        data = geo_engine.build_country_rankings(
            inp=inp,
            goal_key=req.goal_key or "all",
            region=req.region or "world",
            country_code=req.country_code,
        )
        return {"status": "success", "data": data}
    except Exception as e:
        print(f"❌ ERROR in /geo/country-rankings: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/vacation-resorts")
async def vacation_resorts_route(req: VacationResortsRequest, api_key: str = Depends(verify_internal_api_key)):
    """Отпуск и курорты: отпускные веса планет, сезонность по месяцам и зоны осторожности по ~200+ курортам"""
    try:
        inp = to_birth_input(req.person)
        data = geo_engine.build_vacation_resorts(
            inp=inp,
            vacation_type=req.vacation_type or "beach",
            month=req.month,
            region=req.region or "world",
        )
        return {"status": "success", "data": data}
    except Exception as e:
        print(f"❌ ERROR in /geo/vacation-resorts: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/solar-vacation-resorts")
async def solar_vacation_resorts_route(req: SolarVacationResortsRequest, api_key: str = Depends(verify_internal_api_key)):
    """Где встретить Соляр: пересчёт сетки домов Соляра и натальных ACG-линий для ~200+ курортов"""
    try:
        inp = to_birth_input(req.person)
        b_lat = req.base_lat if req.base_lat is not None else float(inp.lat)
        b_lon = req.base_lon if req.base_lon is not None else float(inp.lon)
        data = geo_engine.build_solar_vacation_resorts(
            inp=inp,
            solar_year=int(req.solar_year),
            base_lat=float(b_lat),
            base_lon=float(b_lon),
            base_city=req.base_city or "Home",
            goal=req.goal or "all",
            region=req.region or "world",
            month=req.month,
            precession_corrected=bool(req.precession_corrected),
        )
        return {"status": "success", "data": data}
    except Exception as e:
        print(f"❌ ERROR in /geo/solar-vacation-resorts: {e}")
        raise HTTPException(status_code=500, detail=str(e))

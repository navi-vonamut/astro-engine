from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from app.deps import verify_internal_api_key
from app.schemas import NatalChartRequest
from app.engine.kerykeion_engine import KerykeionEngine
from app.engine.core.models import BirthInput
from app.engine.core.utils import parse_utc_override_value, format_fixed_offset_str
from app.engine.analyzers.house_system_router import determine_house_system

router = APIRouter(tags=["natal"])

_engine = KerykeionEngine()

def _build_natal_input(request: NatalChartRequest, h_sys: str) -> BirthInput:
    raw_override = getattr(request, "utc_offset_override", None)
    if raw_override is None:
        raw_override = getattr(request, "tz_offset", None)
    parsed_override = parse_utc_override_value(raw_override)
    eff_tz = format_fixed_offset_str(parsed_override) if parsed_override is not None else (request.tz or "+00:00")
    return BirthInput(
        name=getattr(request, "name", "Person") or "Person",
        date=request.date,
        time=request.time or "12:00",
        tz=eff_tz,
        lat=request.lat,
        lon=request.lon,
        house_system=h_sys,
        node_type=getattr(request, "node_type", "true") or "true",
        coord_system=getattr(request, "coord_system", "") or "",
        custom_orbs=getattr(request, "custom_orbs", None),
        utc_offset_override=parsed_override,
        iana_tz=request.tz,
    )


@router.post("/natal")
async def natal(request: NatalChartRequest, api_key: str = Depends(verify_internal_api_key)):
    """Обычный расчет для Телеграм-бота (только JSON)"""
    hs_config = determine_house_system(latitude=request.lat, preferred_system=request.house_system or "P")
    inp = _build_natal_input(request, hs_config.house_system_code)
    return _engine.natal(inp, lite=bool(getattr(request, "lite", False)))


@router.post("/natal_web")
async def natal_web(request: NatalChartRequest, api_key: str = Depends(verify_internal_api_key)):
    """Основной расчет для Сайта (Только JSON данные)"""
    raw_h_sys = getattr(request, "house_system", "P")
    hs_config = determine_house_system(latitude=request.lat, preferred_system=raw_h_sys)
    inp = _build_natal_input(request, hs_config.house_system_code)
    return _engine.natal(inp)


@router.post("/natal_svg")
async def natal_svg(request: NatalChartRequest, api_key: str = Depends(verify_internal_api_key)):
    """Отдельная ручка для генерации SVG картинки (Вызывается по кнопке)"""
    
    client_name = getattr(request, "name", "User") 
    raw_h_sys = getattr(request, "house_system", "P")
    hs_config = determine_house_system(latitude=request.lat, preferred_system=raw_h_sys)
    h_sys = hs_config.house_system_code

    inp = BirthInput(
        name=client_name,
        date=request.date,
        time=request.time,
        tz=request.tz,
        lat=request.lat,
        lon=request.lon,
        house_system=h_sys
    )
    
    svg_string = _engine.get_natal_svg(inp)
    
    # Возвращаем SVG текстом (фронтенд сможет вставить его через dangerouslySetInnerHTML)
    return {"status": "success", "svg": svg_string}
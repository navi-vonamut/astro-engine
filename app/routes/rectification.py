from fastapi import APIRouter, Depends
from app.deps import verify_internal_api_key
from app.engine.kerykeion_engine import KerykeionEngine
from app.engine.core.models import BirthInput
from app.schemas import RectificationRequest, RectificationVerifyRequest

router = APIRouter(tags=["rectification"])
_engine = KerykeionEngine()


def _build_birth_input(p) -> BirthInput:
    return BirthInput(
        name=p.name or "User",
        date=p.date,
        time=p.time,
        tz=p.tz,
        lat=p.lat,
        lon=p.lon,
        house_system=p.house_system,
        node_type=p.node_type,
    )


@router.post("/rectify")
async def rectify_birth_time(request: RectificationRequest, api_key: str = Depends(verify_internal_api_key)):
    natal_input = _build_birth_input(request.person)
    events_data = [ev.model_dump() for ev in request.events]

    return _engine.rectify(
        natal_inp=natal_input,
        events=events_data,
        mode=request.mode or "symbolic",
        max_orb=request.max_orb or 1.0,
        start_time=request.start_time or "00:00",
        end_time=request.end_time or "23:59",
    )


@router.post("/rectify/verify")
async def verify_rectification_times(
    request: RectificationVerifyRequest,
    api_key: str = Depends(verify_internal_api_key),
):
    natal_input = _build_birth_input(request.person)
    events_data = [ev.model_dump() for ev in request.events]

    return _engine.verify_rectification(
        natal_inp=natal_input,
        candidate_times=request.candidate_times,
        events=events_data,
        mode=request.mode or "symbolic",
        max_orb=request.max_orb or 1.0,
        include_natal_chart=bool(request.include_natal_chart),
    )

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.deps import verify_internal_api_key
from app.schemas import SynastryRequest
from app.engine.kerykeion_engine import KerykeionEngine
from app.engine.core.models import BirthInput

router = APIRouter(tags=["synastry"])

_engine = KerykeionEngine()

@router.post("/synastry")
async def synastry(request: SynastryRequest, api_key: str = Depends(verify_internal_api_key)):
    p1 = request.person1
    p2 = request.person2

    p1_time = (p1.time or "").strip() or "12:00"
    p2_time = (p2.time or "").strip() or "12:00"

    # Используем метод .synastry(), который возвращает и аспекты, и наложения (overlays)
    result = _engine.synastry(
        BirthInput(p1.name or "Owner", p1.date, p1_time, p1.tz or "+00:00", p1.lat, p1.lon),
        BirthInput(p2.name or "Partner", p2.date, p2_time, p2.tz or "+00:00", p2.lat, p2.lon),
        relation_kind=(request.relation_kind or "love").strip().lower(),
    )
    return result
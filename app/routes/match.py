from fastapi import APIRouter, Depends, HTTPException

from ..engine.match_engine import calculate_match_score
from ..schemas import MatchScoreRequest
from app.deps import verify_internal_api_key

router = APIRouter(
    prefix="/match",
    tags=["Astro Match"],
    dependencies=[Depends(verify_internal_api_key)],
)


@router.post("/score")
def score_match(request: MatchScoreRequest):
    try:
        return calculate_match_score(
            topic=request.topic,
            subtype=request.subtype,
            lang=request.lang or "ru",
            birth_date=request.birth_date,
            birth_time=request.birth_time,
            has_birth_time=request.has_birth_time,
            lat=request.lat,
            lon=request.lon,
            tz=request.tz,
            tz_offset=request.utc_offset_override if request.utc_offset_override is not None else request.tz_offset,
            house_system=request.house_system,
            node_type=request.node_type,
            exclude_slug=request.exclude_slug,
            use_lift=request.use_lift,
            lift_override=request.lift_override,
            include_lift_features=request.include_lift_features,
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Match scoring error: {exc}")

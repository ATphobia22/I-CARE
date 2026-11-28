"""Live-data endpoints. Link-out only for help; no open proxy.
Allowlist: api.weather.gov, waterservices.usgs.gov, forecast.weather.gov.
Upstream failures return 200 with a degraded payload, never a 500."""

from __future__ import annotations

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from ..services import live as live_service

router = APIRouter(prefix="/api/live", tags=["live"])

HELP_LINKS = [
    {
        "name": "Indiana 211",
        "url": "https://www.in211.org",
        "phone": "211",
        "note": "Dial 211 in Indiana.",
    },
    {
        "name": "Green River 211 (Kentucky)",
        "url": "https://greenriver211.org/",
        "phone": "211",
        "note": "Kentucky Green River region 211 search.",
    },
    {
        "name": "Illinois 211",
        "url": "https://211illinois.org/",
        "phone": "211",
        "note": "Illinois 211 search.",
    },
    {
        "name": "Posey County EMA — Emergency Management Agency",
        "url": "https://www.poseycountyin.gov/county-offices/emergency-management-agency/",
        "phone": "(812) 838-1333",
        "note": "Posey County EMA office page; Rave Alert and Smart911 signup.",
    },
]


@router.get("/river")
async def river(town: str | None = Query(default=None)):
    """Optional ?town= filter (Mount Vernon, Evansville, Henderson,
    Mt Carmel, Shawneetown, Newburgh). Unknown town -> 400 error envelope."""
    try:
        return await live_service.get_river_data(town=town)
    except ValueError as exc:
        return JSONResponse(
            status_code=400, content={"error": {"code": "invalid_town", "message": str(exc)}}
        )


@router.get("/weather")
async def weather(
    lat: float = Query(default=37.936, ge=-90.0, le=90.0),
    lon: float = Query(default=-87.898, ge=-180.0, le=180.0),
):
    # Documented policy: 200 with {"status": "degraded", ...} on upstream failure.
    return await live_service.get_weather_data(lat, lon)


@router.get("/help")
def help_links():
    return {"items": HELP_LINKS, "total": len(HELP_LINKS)}

"""Admin endpoints. ADMIN_TOKEN optional; if unset, 503 'admin disabled'.
Never a default secret."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import Beacon, Business, Case, County, Directory, Grant, Proposal, Town
from ..services.live import clear_caches

router = APIRouter(prefix="/api/admin", tags=["admin"])

_TABLES = {
    "beacons": Beacon,
    "directories": Directory,
    "towns": Town,
    "counties": County,
    "grants": Grant,
    "businesses": Business,
    "cases": Case,
    "proposals": Proposal,
}


def _require_admin(x_admin_token: str | None = Header(default=None)):
    if not settings.admin_token:
        return ("disabled", None)
    if x_admin_token != settings.admin_token:
        return ("unauthorized", None)
    return ("ok", None)


@router.post("/refresh")
def refresh(x_admin_token: str | None = Header(default=None), db: Session = Depends(get_db)):
    state, _ = _require_admin(x_admin_token)
    if state == "disabled":
        return _error(503, "admin_disabled", "admin disabled: ADMIN_TOKEN is not set")
    if state == "unauthorized":
        return _error(401, "unauthorized", "X-Admin-Token does not match ADMIN_TOKEN")
    clear_caches()
    counts = {name: db.query(model).count() for name, model in _TABLES.items()}
    return {"status": "refreshed", "caches_cleared": True, "counts": counts}


def _error(status: int, code: str, message: str):
    from fastapi.responses import JSONResponse

    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})

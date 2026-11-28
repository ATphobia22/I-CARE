"""Health / readiness endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Beacon, Business, Case, County, Directory, Grant, Proposal, Town

router = APIRouter()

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


@router.get("/health")
def health():
    return {"status": "ok", "service": "icare-api", "version": "0.1.0"}


@router.get("/ready")
def ready(db: Session = Depends(get_db)):
    counts: dict[str, int] = {}
    try:
        db.execute(text("SELECT 1"))
        for name, model in _TABLES.items():
            counts[name] = db.query(model).count()
        database = "ok"
    except Exception:
        database = "error"
        counts = {name: 0 for name in _TABLES}
    status = "ready" if database == "ok" and all(v > 0 for v in counts.values()) else "degraded"
    return {"status": status, "database": database, "counts": counts}

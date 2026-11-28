"""Beacons endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Beacon
from ..schemas import BeaconOut

router = APIRouter(prefix="/api/beacons", tags=["beacons"])

MAX_LIMIT = 100


def _page(query, limit: int, offset: int):
    total = query.count()
    rows = query.limit(limit).offset(offset).all()
    return {"items": rows, "total": total, "limit": limit, "offset": offset}


@router.get("")
def list_beacons(
    q: str | None = Query(default=None),
    county: str | None = Query(default=None),
    category: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(Beacon)
    if q:
        like = f"%{q}%"
        query = query.filter(
            Beacon.name.ilike(like) | Beacon.town.ilike(like) | Beacon.category.ilike(like)
        )
    if county:
        query = query.filter(Beacon.county == county)
    if category:
        query = query.filter(Beacon.category == category)
    query = query.order_by(Beacon.name)
    page = _page(query, limit, offset)
    page["items"] = [BeaconOut.model_validate(r) for r in page["items"]]
    return page


@router.get("/{beacon_id}", response_model=BeaconOut)
def get_beacon(beacon_id: int, db: Session = Depends(get_db)):
    row = db.get(Beacon, beacon_id)
    if row is None:
        raise HTTPException(status_code=404, detail="beacon not found")
    return row

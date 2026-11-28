"""Directories endpoints. verified=false returns only unverified rows."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Directory
from ..schemas import DirectoryOut

router = APIRouter(prefix="/api/directories", tags=["directories"])

MAX_LIMIT = 100


def _is_verified(row: Directory) -> bool:
    return (row.status or "").lower() == "verified" and bool(row.verified_on)


@router.get("")
def list_directories(
    q: str | None = Query(default=None),
    county: str | None = Query(default=None),
    town: str | None = Query(default=None),
    category: str | None = Query(default=None),
    verified: bool | None = Query(default=None),
    verified_only: str | None = Query(default=None),
    in_icare: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    # Frontend alignment: verified_only=1 is an alias for verified=true.
    if verified_only is not None and verified is None:
        verified = verified_only.strip() in ("1", "true", "True", "yes")
    query = db.query(Directory)
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                Directory.name.ilike(like),
                Directory.town.ilike(like),
                Directory.category.ilike(like),
            )
        )
    if county:
        query = query.filter(Directory.county == county)
    if town:
        query = query.filter(Directory.town == town)
    if category:
        query = query.filter(Directory.category == category)
    if in_icare is not None:
        query = query.filter(Directory.in_icare_already == in_icare)
    if verified is True:
        query = query.filter(Directory.status == "verified").filter(
            Directory.verified_on.isnot(None)
        )
    elif verified is False:
        # Only unverified rows: status not "verified" OR no verified_on date.
        query = query.filter(or_(Directory.status != "verified", Directory.verified_on.is_(None)))
    query = query.order_by(Directory.name)
    total = query.count()
    rows = query.limit(limit).offset(offset).all()
    items = []
    for r in rows:
        out = DirectoryOut.model_validate(r)
        out.verified = _is_verified(r)
        items.append(out)
    # Facets: distinct values across the whole table (for populating the
    # frontend's town/category/county selects); county filters accept any
    # county present, including Edwards (10 counties in the research data).
    facets = {
        "counties": sorted({r[0] for r in db.query(Directory.county).distinct() if r[0]}),
        "towns": sorted({r[0] for r in db.query(Directory.town).distinct() if r[0]}),
        "categories": sorted({r[0] for r in db.query(Directory.category).distinct() if r[0]}),
    }
    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
        "verified_filter": verified,
        "facets": facets,
    }

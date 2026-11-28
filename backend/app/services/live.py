"""Live upstream clients (USGS + NWS) with cache, per-source failure isolation,
and metrics counters. Allowlist: ONLY api.weather.gov, waterservices.usgs.gov,
forecast.weather.gov. Nothing else is ever fetched.

Weather degraded policy (documented): an upstream failure NEVER raises a 500.
GET /api/live/weather returns HTTP 200 with {"status": "degraded", ...}.
The river endpoint likewise returns 200 with per-gauge degraded entries.
"""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from typing import cast

import httpx

from ..config import settings


def _make_client(**kwargs) -> httpx.AsyncClient:
    """httpx client that does NOT trust the process env for proxies: this VM's
    NO_PROXY contains bracketed IPv6 entries (``[::1]``) that httpx 0.29
    cannot parse at client construction, which would 500 every live call.
    Instead we pass the egress proxy explicitly (when set) and ignore
    NO_PROXY. The proxy URL may contain credentials; never log it.
    TLS: verify against the system CA bundle (SSL_CERT_FILE when set),
    because the egress proxy intercepts TLS with a locally-trusted CA that
    certifi does not include."""
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
    ca_bundle = os.environ.get("SSL_CERT_FILE") or "/etc/ssl/certs/ca-certificates.crt"
    verify = ca_bundle if os.path.exists(ca_bundle) else True
    return httpx.AsyncClient(trust_env=False, proxy=proxy or None, verify=verify, **kwargs)

# --- metrics counters (in-memory, process lifetime) ---
upstream_stats: dict[str, dict[str, object]] = {
    "usgs": {"ok": 0, "fail": 0, "last_status": None},
    "nws": {"ok": 0, "fail": 0, "last_status": None},
}


def _record(upstream: str, ok: bool, status: int | str | None) -> None:
    stats = upstream_stats[upstream]
    key = "ok" if ok else "fail"
    stats[key] = cast(int, stats[key]) + 1
    stats["last_status"] = status


def _exc_status(exc: BaseException) -> int | str | None:
    """HTTP status carried by an httpx error, else "error".

    httpx.HTTPError subclasses may carry `.response`; plain ValueError
    never does — getattr keeps this safe for both without a cast.
    """
    resp = getattr(exc, "response", None)
    if resp is None:
        return "error"
    return getattr(resp, "status_code", "error")


# --- tiny TTL cache ---
_cache: dict[str, tuple[float, object]] = {}


def _cache_get(key: str) -> object | None:
    entry = _cache.get(key)
    if entry is None:
        return None
    expires, value = entry
    if time.monotonic() > expires:
        del _cache[key]
        return None
    return value


def _cache_set(key: str, value: object) -> None:
    _cache[key] = (time.monotonic() + settings.live_cache_ttl_seconds, value)


def clear_caches() -> None:
    _cache.clear()


# --- river gauges ---
# site -> (label, flood_stage_ft, lat, lon, towns served by this gauge)
# LABEL RULE (verified 2026-11-28): a gauge's label is the USGS station's
# own name and river, NEVER the town it serves. Two towns have no USGS
# gauge of their own and are served by their NEAREST gauge:
#   Henderson (flood stage 36 ft) -> New Harmony gauge, USGS 03378500
#   Mount Vernon (flood stage 35 ft) -> Mt Carmel gauge, USGS 03377500
# J.T. Meyers (flood stage 37 ft, Uniontown/Mount Vernon reach) has no
# USGS IV site at all and is NOT a gauge here; it is named only in
# GAUGE_NOTE below. The API response carries this note plus a per-gauge
# "nearest_gauge_for" list so no client can mistake a nearest gauge for
# the town's own gauge.
GAUGES: dict[str, tuple[str, float, float, float, list[str]]] = {
    "03322000": ("Evansville, IN (Ohio River)", 42.0, 37.971, -87.575, ["Evansville"]),
    "03378500": (
        "New Harmony, IN (Wabash River)",
        36.0,
        38.129,
        -87.935,
        ["Henderson", "New Harmony"],
    ),
    "03377500": (
        "Mt Carmel, IL (Wabash River)",
        35.0,
        38.411,
        -87.761,
        ["Mt Carmel", "Mount Vernon"],
    ),
    "03381700": ("Shawneetown, IL (Ohio River)", 33.0, 37.714, -88.183, ["Shawneetown"]),
    "03304300": ("Newburgh, IN (Ohio River at Newburgh Dam)", 38.0, 37.937, -87.378, ["Newburgh"]),
}
GAUGE_NOTE = (
    "Gauges are USGS stations, labelled by their own station name and river. "
    "Towns without a gauge of their own are served by their nearest gauge: "
    "Henderson (flood stage 36 ft) by the New Harmony gauge (USGS 03378500); "
    "Mount Vernon (flood stage 35 ft) by the Mt Carmel gauge (USGS 03377500). "
    "J.T. Meyers (flood stage 37 ft) has no USGS IV site and is not a gauge here."
)
VALID_TOWNS = ["Mount Vernon", "Evansville", "Henderson", "Mt Carmel", "Shawneetown", "Newburgh"]
# Flood-stage labels per task spec (J.T. Meyers 37 ft is the Uniontown/Mount
# Vernon reach; the USGS site list above is the authoritative gauge set, so
# Mount Vernon is covered by the New Harmony / Mt Carmel Wabash gauges and
# Evansville/Shawneetown Ohio gauges; J.T. Meyers has no USGS IV site in this
# list and is reported via the Evansville gauge note.)
FLOOD_STAGE_NOTE = {
    "Evansville": 42.0,
    "Henderson": 36.0,
    "Mount Vernon": 35.0,
    "Shawneetown": 33.0,
    "Newburgh Dam": 38.0,
    "J.T. Meyers": 37.0,
}

USGS_IV_URL = "https://waterservices.usgs.gov/nwis/iv/"
USGS_DV_URL = "https://waterservices.usgs.gov/nwis/dv/"


def _parse_usgs_iv(payload: dict) -> dict[str, dict[str, object]]:
    """Return {site_no: {"stage_ft": float, "observed_at": str, "station": str}}."""
    out: dict[str, dict[str, object]] = {}
    for series in payload.get("value", {}).get("timeSeries", []) or []:
        source_info = series.get("sourceInfo", {}) or {}
        site_code = ((source_info.get("siteCode") or [{}])[0] or {}).get("value")
        if not site_code:
            continue
        values = series.get("values") or []
        if not values:
            continue
        points = values[0].get("value") or []
        if not points:
            continue
        latest = points[-1]
        try:
            stage = float(latest["value"])
        except (KeyError, TypeError, ValueError):
            continue
        out[site_code] = {
            "stage_ft": stage,
            "observed_at": latest.get("dateTime"),
            "station": source_info.get("siteName"),
        }
    return out


async def _fetch_usgs_stage(client: httpx.AsyncClient) -> dict[str, dict[str, object]]:
    """Primary: USGS IV latest stage. Fallback: USGS DV (daily values).
    Raises httpx.HTTPError if both fail. NWS api.weather.gov publishes no
    river-stage values, so there is no NWS stage fallback; a gauge whose
    USGS fetches both fail is reported degraded, never faked."""
    sites = ",".join(GAUGES)
    params = {"format": "json", "sites": sites, "parameterCd": "00065", "siteStatus": "all"}
    try:
        resp = await client.get(USGS_IV_URL, params=params, timeout=15.0)
        resp.raise_for_status()
        _record("usgs", True, resp.status_code)
        return _parse_usgs_iv(resp.json())
    except (httpx.HTTPError, ValueError) as exc:
        _record("usgs", False, _exc_status(exc))
    # Fallback: daily values endpoint (same host, same parameter).
    try:
        resp = await client.get(USGS_DV_URL, params=params, timeout=15.0)
        resp.raise_for_status()
        _record("usgs", True, resp.status_code)
        return _parse_usgs_iv(resp.json())
    except (httpx.HTTPError, ValueError) as exc:
        _record("usgs", False, _exc_status(exc))
        raise httpx.HTTPError("USGS Water Services unavailable (IV and DV endpoints)") from exc


async def get_river_data(town: str | None = None) -> dict:
    """town: optional filter (case-insensitive) against VALID_TOWNS.
    Raises ValueError for an unknown town; the router turns it into a 400."""
    if town is not None:
        wanted = [t for t in VALID_TOWNS if t.lower() == town.strip().lower()]
        if not wanted:
            raise ValueError(f"unknown town {town!r}; valid towns: {', '.join(VALID_TOWNS)}")
        town = wanted[0]
    cache_key = f"river:{town or 'all'}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached  # type: ignore[return-value]
    gauges: list[dict] = []
    degraded: list[str] = []
    try:
        async with _make_client() as client:
            stages = await _fetch_usgs_stage(client)
    except Exception:
        # Any upstream/client failure -> per-gauge degraded, never a 500.
        stages = {}
    now = datetime.now(timezone.utc).isoformat()
    for site, (label, flood_ft, lat, lon, towns) in GAUGES.items():
        if town is not None and town not in towns:
            continue
        row = stages.get(site)
        # Nearest-gauge note: only towns other than the station's own town
        # are "served by nearest gauge"; the station town is the gauge town.
        station_town = label.split(",")[0]
        nearest_for = [t for t in towns if t != station_town]
        if nearest_for:
            note = (
                f"Nearest USGS gauge for {', '.join(nearest_for)}; "
                f"this is the {station_town} gauge, not a {nearest_for[0]} gauge."
            )
        else:
            note = f"USGS gauge at {station_town}."
        base: dict[str, object] = {
            "site": site,
            "site_id": site,
            "label": label,
            "name": label,
            # "town" is the gauge station's own town, NOT a served town:
            # the New Harmony gauge's town is New Harmony even though
            # Henderson is served by it (see nearest_gauge_for).
            "town": station_town,
            "towns": towns,
            "nearest_gauge_for": nearest_for,
            "note": note,
            "flood_stage_ft": flood_ft,
            "lat": lat,
            "lon": lon,
            "source_url": f"{USGS_IV_URL}?format=json&sites={site}&parameterCd=00065",
        }
        if row is None:
            degraded.append(site)
            gauges.append(
                {
                    **base,
                    "stage_ft": None,
                    "status": "degraded",
                    "error": "upstream unavailable",
                    "observed_at": None,
                    "as_of": None,
                    "station": None,
                }
            )
        else:
            gauges.append(
                {
                    **base,
                    "stage_ft": row["stage_ft"],
                    "status": "ok",
                    "observed_at": row.get("observed_at"),
                    "as_of": row.get("observed_at"),
                    "station": row.get("station"),
                }
            )
    result = {"as_of": now, "gauges": gauges, "degraded": degraded, "gauge_note": GAUGE_NOTE}
    if town is not None:
        result["town"] = town
    _cache_set(cache_key, result)
    return result


# --- weather (NWS) ---
async def get_weather_data(lat: float, lon: float) -> dict:
    key = f"weather:{lat:.4f}:{lon:.4f}"
    cached = _cache_get(key)
    if cached is not None:
        return cached  # type: ignore[return-value]
    headers = {"User-Agent": settings.nws_user_agent, "Accept": "application/geo+json"}
    try:
        async with _make_client(headers=headers) as client:
            resp = await client.get(
                f"https://api.weather.gov/points/{lat:.4f},{lon:.4f}", timeout=15.0
            )
            resp.raise_for_status()
            point = resp.json()
            forecast_url = (point.get("properties") or {}).get("forecast")
            if not forecast_url:
                raise httpx.HTTPError("NWS points response has no forecast URL")
            # Safety: only allow the NWS forecast host.
            if not forecast_url.startswith("https://api.weather.gov/"):
                raise httpx.HTTPError("NWS returned an off-allowlist forecast URL")
            fresp = await client.get(forecast_url, timeout=15.0)
            fresp.raise_for_status()
            _record("nws", True, fresp.status_code)
            forecast = fresp.json()
            periods = ((forecast.get("properties") or {}).get("periods") or [])[:7]
            result: dict = {
                "status": "ok",
                "lat": lat,
                "lon": lon,
                "as_of": datetime.now(timezone.utc).isoformat(),
                "forecast_url": forecast_url,
                "periods": [
                    {
                        "name": p.get("name"),
                        "start_time": p.get("startTime"),
                        "temperature": p.get("temperature"),
                        "temperature_unit": p.get("temperatureUnit"),
                        "short_forecast": p.get("shortForecast"),
                        "detailed_forecast": p.get("detailedForecast"),
                        "wind_speed": p.get("windSpeed"),
                        "wind_direction": p.get("windDirection"),
                    }
                    for p in periods
                ],
                "source_url": f"https://api.weather.gov/points/{lat:.4f},{lon:.4f}",
            }
    except Exception as exc:
        # Any upstream/client failure -> 200 degraded payload, never a 500.
        status = _exc_status(exc)
        _record("nws", False, status)
        result = {
            "status": "degraded",
            "lat": lat,
            "lon": lon,
            "as_of": datetime.now(timezone.utc).isoformat(),
            "error": "NWS upstream unavailable",
            "detail": str(exc)[:200],
            "periods": [],
            "source_url": f"https://api.weather.gov/points/{lat:.4f},{lon:.4f}",
        }
    _cache_set(key, result)
    return result

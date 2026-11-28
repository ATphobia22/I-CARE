"""River-gauge label tests (issue 5): the API must label gauges by their
own USGS station name and river, and must say plainly when a town is
served by its NEAREST gauge rather than its own.

  Henderson (flood stage 36 ft) -> New Harmony gauge, USGS 03378500
  Mount Vernon (flood stage 35 ft) -> Mt Carmel gauge, USGS 03377500
  J.T. Meyers (flood stage 37 ft) has no USGS IV site at all.

Upstream USGS is stubbed: no test depends on live NWS/USGS.
"""

import asyncio

import pytest

from backend.app.services import live as live_service

STAGES = {
    "03322000": {
        "stage_ft": 30.1,
        "observed_at": "2026-11-28T12:00:00+00:00",
        "station": "Ohio River at Evansville, IN",
    },
    "03378500": {
        "stage_ft": 20.5,
        "observed_at": "2026-11-28T12:00:00+00:00",
        "station": "Wabash River at New Harmony, IN",
    },
    "03377500": {
        "stage_ft": 18.2,
        "observed_at": "2026-11-28T12:00:00+00:00",
        "station": "Wabash River at Mount Carmel, IL",
    },
    "03381700": {
        "stage_ft": 22.0,
        "observed_at": "2026-11-28T12:00:00+00:00",
        "station": "Ohio River at Shawneetown, IL",
    },
    "03304300": {
        "stage_ft": 25.4,
        "observed_at": "2026-11-28T12:00:00+00:00",
        "station": "Ohio River at Newburgh Dam, IN",
    },
}


@pytest.fixture(autouse=True)
def stub_usgs(monkeypatch):
    async def fake_fetch(client):
        return dict(STAGES)

    monkeypatch.setattr(live_service, "_fetch_usgs_stage", fake_fetch)
    live_service.clear_caches()
    yield
    live_service.clear_caches()


def _river(town=None):
    return asyncio.run(live_service.get_river_data(town=town))


def _by_site(result):
    return {g["site"]: g for g in result["gauges"]}


def test_gauge_note_names_nearest_gauge_mapping_and_no_jt_meyers_site():
    result = _river()
    note = result["gauge_note"]
    assert "Henderson" in note and "New Harmony" in note and "03378500" in note
    assert "Mount Vernon" in note and "Mt Carmel" in note and "03377500" in note
    assert "J.T. Meyers" in note and "no USGS IV site" in note


def test_henderson_served_by_new_harmony_gauge_not_its_own():
    gauge = _by_site(_river())["03378500"]
    assert gauge["label"] == "New Harmony, IN (Wabash River)"
    assert gauge["town"] == "New Harmony"  # station's own town, not Henderson
    assert gauge["nearest_gauge_for"] == ["Henderson"]
    assert "Henderson" in gauge["note"] and "not a Henderson gauge" in gauge["note"]
    assert gauge["flood_stage_ft"] == 36.0


def test_mount_vernon_served_by_mt_carmel_gauge_not_its_own():
    gauge = _by_site(_river())["03377500"]
    assert gauge["label"] == "Mt Carmel, IL (Wabash River)"
    assert gauge["town"] == "Mt Carmel"
    assert gauge["nearest_gauge_for"] == ["Mount Vernon"]
    assert "Mount Vernon" in gauge["note"] and "not a Mount Vernon gauge" in gauge["note"]
    assert gauge["flood_stage_ft"] == 35.0


def test_no_gauge_label_claims_jt_meyers_or_a_town_gauge():
    result = _river()
    labels = " | ".join(g["label"] for g in result["gauges"])
    assert "J.T. Meyers" not in labels
    assert "Henderson, KY" not in labels
    assert "Mount Vernon" not in labels  # no gauge is labelled Mount Vernon


def test_frontend_contract_fields_present():
    """live.js renders g.name / g.site_id / g.as_of — the backend must emit
    those aliases, not only label / site / observed_at."""
    for gauge in _river()["gauges"]:
        assert gauge["name"] == gauge["label"]
        assert gauge["site_id"] == gauge["site"]
        assert gauge["as_of"] == gauge["observed_at"] == "2026-11-28T12:00:00+00:00"
        assert gauge["status"] == "ok"
        assert gauge["stage_ft"] is not None


def test_town_filter_returns_nearest_gauge():
    result = _river("Mount Vernon")
    assert [g["site"] for g in result["gauges"]] == ["03377500"]
    result = _river("Henderson")
    assert [g["site"] for g in result["gauges"]] == ["03378500"]
    with pytest.raises(ValueError):
        _river("Nowhere")

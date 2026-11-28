"""Frontend smoke tests: serve frontend/ through the FastAPI static mount
and assert the page and its JS load, the Directories + Live sections are
present, and the thinnest-coverage endpoint answers.

No DB access here: / and the JS files are static, and
/api/coverage/thinnest reads the seed JSON file at runtime.
"""

import os
import tempfile

os.environ.setdefault(
    "DATABASE_URL", "sqlite:///" + os.path.join(tempfile.mkdtemp(), "smoke.db")
)
os.environ.setdefault("ADMIN_TOKEN", "test-token")
os.environ.setdefault("CORS_ORIGINS", "http://localhost:8000,http://127.0.0.1:8000")

from fastapi.testclient import TestClient  # noqa: E402

from backend.app.main import app  # noqa: E402

client = TestClient(app)


def test_root_serves_frontend_with_directories_and_live_sections():
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert 'id="directories"' in r.text
    assert 'id="live"' in r.text


def test_frontend_js_files_serve():
    for path in ("/js/config.js", "/js/directories.js", "/js/live.js"):
        r = client.get(path)
        assert r.status_code == 200, path
        assert len(r.text) > 100, path


def test_live_js_mentions_nearest_gauge_rule():
    """The live JS documents the nearest-gauge rule it renders."""
    r = client.get("/js/live.js")
    assert "nearest_gauge_for" in r.text
    assert "gauge_note" in r.text


def test_coverage_thinnest_endpoint():
    r = client.get("/api/coverage/thinnest")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 4
    assert [row["name"] for row in body["items"]] == [
        "Enfield, IL",
        "Crossville, IL",
        "Equality, IL",
        "Uniontown, KY",
    ]
    assert body["items"][0]["nearest_beacon_miles"] == 9.3
    assert body["provenance"]["as_of"] == "2026-11"
    r = client.get("/api/coverage/thinnest?limit=2&offset=2")
    assert len(r.json()["items"]) == 2
    assert r.json()["items"][0]["name"] == "Equality, IL"

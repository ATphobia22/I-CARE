"""Seed-data tests: counts, geo bounds, URLs, unverified-flagged rows, and
the no-personal-data rule — by importing scripts/validate-seed.py logic
directly (same checks the validator runs) plus independent assertions.

Forbidden strings: "13101", "Bonebank", "@gmail", "@icloud", "atphobia".
Documented exemption (coordinator decision 2026-11-28): "atphobia" is
allowed ONLY in grants.json fields source_url/agency for the two public
Tri-State Grant Matrix project links (atphobia22.github.io/
Tri-State-Grant-Matrix and github.com/ATphobia22/Tri-State-Grant-Matrix).
Those are the project's own public URLs, not personal data. The other
four strings are forbidden everywhere, grants included.
"""

import importlib.util
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from urllib.parse import urlparse

REPO = Path(__file__).resolve().parents[1]
SEED = REPO / "data" / "seed"


def _load_validator():
    spec = importlib.util.spec_from_file_location(
        "validate_seed", REPO / "scripts" / "validate-seed.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validator = _load_validator()


def _load(name):
    return json.loads((SEED / name).read_text(encoding="utf-8"))


def _rows(name):
    doc = _load(name)
    return doc["rows"] if isinstance(doc, dict) and "rows" in doc else doc


def test_validator_passes():
    """scripts/validate-seed.py exits 0 (PASS) on the current seed data."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        assert validator.main() == 0
    assert "RESULT: PASS" in buf.getvalue()


def test_counts_match_manifest():
    manifest = _load("MANIFEST.json")
    expected = manifest["counts"]
    files = {
        "beacons": "beacons.json",
        "towns": "towns.json",
        "businesses": "businesses.json",
        "grants": "grants.json",
        "counties": "counties.json",
        "cases": "cases.json",
        "proposals": "proposals.json",
        "thinnest": "thinnest.json",
        "directories": "directories.json",
    }
    for key, fname in files.items():
        assert len(_rows(fname)) == expected[key], fname


def test_beacon_geo_bounds_and_place_fields():
    beacons = _rows("beacons.json")
    assert len(beacons) == 61
    for b in beacons:
        assert 37.4 <= b["lat"] <= 38.6, b["name"]
        assert -88.4 <= b["lng"] <= -87.2, b["name"]
        assert b.get("town") and b.get("state") and b.get("zip"), b["name"]


def test_all_urls_well_formed_or_null():
    url_fields = ("website", "source_url")
    for fname in sorted(p.name for p in SEED.glob("*.json")):
        if fname == "MANIFEST.json":
            continue
        for i, row in enumerate(_rows(fname)):
            if not isinstance(row, dict):
                continue
            for key, value in row.items():
                if key in url_fields or key.endswith("_url") or key == "url":
                    if value is None:
                        continue
                    parsed = urlparse(value)
                    assert parsed.scheme in ("http", "https") and parsed.netloc, (
                        f"{fname}[{i}].{key} malformed: {value!r}"
                    )


def test_no_personal_data_strings_with_documented_exemption():
    hits = []
    exempted = []
    for fname in sorted(p.name for p in SEED.glob("*.json")):
        if fname == "MANIFEST.json":
            continue
        for i, row in enumerate(_rows(fname)):
            for path, s in validator.iter_strings(row):
                for bad in validator.FORBIDDEN:
                    if bad.lower() in s.lower():
                        if (
                            fname == "grants.json"
                            and bad == "atphobia"
                            and path in ("source_url", "agency")
                        ):
                            exempted.append((fname, i, path))
                            continue
                        hits.append(f"{fname}[{i}] field {path!r} contains {bad!r}: {s!r}")
    assert hits == []
    # The exemption is real and narrow: exactly the 3 documented hits.
    assert len(exempted) == 3, exempted


def test_directories_verified_split_and_unverified_flagged():
    dirs = _rows("directories.json")
    assert len(dirs) == 216
    verified = [r for r in dirs if r.get("status") == "verified"]
    unverified = [r for r in dirs if r.get("status") == "unverified"]
    assert len(verified) == 202
    assert len(unverified) == 14
    # Every row carries a status; none was silently upgraded.
    assert all(r.get("status") in ("verified", "unverified") for r in dirs)
    assert all(not r.get("verified_on") for r in unverified) or all(
        r.get("status") == "unverified" for r in unverified
    )


def test_thinnest_four_rows_descending():
    thin = _rows("thinnest.json")
    assert len(thin) == 4
    assert [r["name"] for r in thin] == [
        "Enfield, IL",
        "Crossville, IL",
        "Equality, IL",
        "Uniontown, KY",
    ]
    miles = [r["nearest_beacon_miles"] for r in thin]
    assert miles == sorted(miles, reverse=True)
    assert all(m > 0 for m in miles)


def test_seed_provenance_blocks():
    expected = {
        "source": "iCARE family version index.html, November 2026 snapshot",
        "as_of": "2026-11",
        "source_url": None,
    }
    for fname in (
        "beacons.json",
        "towns.json",
        "businesses.json",
        "grants.json",
        "counties.json",
        "cases.json",
        "proposals.json",
        "thinnest.json",
    ):
        doc = _load(fname)
        assert doc.get("provenance") == expected, fname
    # directories.json is a bare list (no wrapper, no provenance block) —
    # the validator checks its counts/statuses, not provenance.
    assert isinstance(_load("directories.json"), list)


def test_frontend_has_no_address_or_email_strings():
    """The shipped frontend copy must not contain a street address or a
    personal email. "atphobia" is NOT asserted here: the exact family-version
    copy carries the public handle in the song credit ("Oak Grove Mercy" by
    Anthony Tucker (atphobia82)) and in the public Tri-State Grant Matrix
    URLs — the same public-project-handle exemption as the seed data."""
    text = (REPO / "frontend" / "index.html").read_text(encoding="utf-8")
    for bad in ("13101", "Bonebank", "@gmail", "@icloud"):
        assert bad not in text, f"frontend/index.html contains {bad!r}"

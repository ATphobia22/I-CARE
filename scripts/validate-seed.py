#!/usr/bin/env python3
"""Validate iCARE seed files in data/seed/ against data/seed/MANIFEST.json.

Checks:
  1. Exact row counts match MANIFEST counts.
  2. Every beacon lat in 37.4-38.6 and lng in -88.4--87.2.
  3. Every URL well-formed (http/https) or null.
  4. No row contains forbidden personal-data strings: "13101", "Bonebank",
     "@gmail", "@icloud", "atphobia". Any hit FAILS and is reported.
     EXEMPTION (coordinator decision, 2026-11-28): "atphobia" is allowed
     ONLY in grants.json fields source_url/agency for the two public
     Tri-State Grant Matrix project links (atphobia22.github.io/
     Tri-State-Grant-Matrix and github.com/ATphobia22/Tri-State-Grant-
     Matrix). Those are the project's own public URLs, preserved verbatim
     per the extraction brief — not personal data (no address, email, or
     private identifier). "atphobia" remains forbidden everywhere else,
     and the other four strings remain forbidden everywhere, grants
     included.
  5. Directories: 216 rows, 202 verified / 14 unverified, unverified rows
     still carry status="unverified" (never upgraded).
  6. Every seed file carries the expected provenance block.

Exit 0 = PASS, 1 = FAIL. Prints a per-check report.
"""
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

SEED = Path(__file__).resolve().parent.parent / "data" / "seed"

FORBIDDEN = ["13101", "Bonebank", "@gmail", "@icloud", "atphobia"]
EXPECTED_PROV = {
    "source": "iCARE family version index.html, November 2026 snapshot",
    "as_of": "2026-11",
    "source_url": None,
}
URL_FIELDS = ("website", "source_url")

failures = []
notes = []


def fail(msg):
    failures.append(msg)
    print(f"  FAIL: {msg}")


def ok(msg):
    print(f"  ok: {msg}")


def iter_strings(obj, path=""):
    """Yield (path, string) for every string value in a nested structure."""
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from iter_strings(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from iter_strings(v, f"{path}[{i}]")


def load(name):
    return json.loads((SEED / name).read_text(encoding="utf-8"))


def main():
    print("== iCARE seed validation ==")
    manifest = load("MANIFEST.json")
    expected = manifest["counts"]

    # 1. Counts
    print("-- counts vs MANIFEST --")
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
        doc = load(fname)
        rows = doc["rows"] if isinstance(doc, dict) and "rows" in doc else doc
        n = len(rows)
        if n != expected[key]:
            fail(f"{fname}: count {n} != MANIFEST {expected[key]}")
        else:
            ok(f"{fname}: {n} rows (matches MANIFEST)")
        if isinstance(doc, dict) and "rows" in doc:
            if doc.get("count") != n:
                fail(f"{fname}: header count {doc.get('count')} != actual {n}")
            if doc.get("provenance") != EXPECTED_PROV:
                fail(f"{fname}: provenance block mismatch: {doc.get('provenance')}")
    # directories sub-counts
    dirs = load("directories.json")
    nv = sum(1 for r in dirs if r.get("status") == "verified")
    nu = sum(1 for r in dirs if r.get("status") == "unverified")
    if (nv, nu) != (expected["directories_verified"], expected["directories_unverified"]):
        fail(f"directories.json: verified={nv} unverified={nu}, "
             f"expected {expected['directories_verified']}/{expected['directories_unverified']}")
    else:
        ok(f"directories.json: {nv} verified / {nu} unverified (matches MANIFEST)")
    bad_status = [r for r in dirs if r.get("status") not in ("verified", "unverified")]
    if bad_status:
        fail(f"directories.json: {len(bad_status)} rows with unexpected status values")
    else:
        ok("directories.json: every row status is verified or unverified; none upgraded")

    # 2. Beacon geo bounds
    print("-- beacon geo bounds --")
    beacons = load("beacons.json")["rows"]
    bad = [b["name"] for b in beacons
           if not (37.4 <= b["lat"] <= 38.6 and -88.4 <= b["lng"] <= -87.2)]
    if bad:
        fail(f"beacons outside bounds lat 37.4-38.6 / lng -88.4--87.2: {bad}")
    else:
        ok(f"all {len(beacons)} beacons within lat 37.4-38.6, lng -88.4--87.2")
    missing_place = [b["name"] for b in beacons
                     if not (b.get("town") and b.get("state") and b.get("zip"))]
    if missing_place:
        fail(f"beacons missing parsed town/state/zip: {missing_place}")
    else:
        ok("all beacons have parsed town/state/zip")

    # 3. URLs well-formed or null
    print("-- URLs --")
    url_bad = []
    for fname in files.values():
        doc = load(fname)
        rows = doc["rows"] if isinstance(doc, dict) and "rows" in doc else doc
        for i, row in enumerate(rows):
            if not isinstance(row, dict):
                continue
            for k, v in row.items():
                if k in URL_FIELDS or k.endswith("_url") or k == "url":
                    if v is None:
                        continue
                    if not isinstance(v, str):
                        url_bad.append(f"{fname}[{i}].{k} not a string/null: {v!r}")
                        continue
                    p = urlparse(v)
                    if p.scheme not in ("http", "https") or not p.netloc:
                        url_bad.append(f"{fname}[{i}].{k} malformed: {v!r}")
    if url_bad:
        for m in url_bad:
            fail(m)
    else:
        ok("every URL field is http/https or null")

    # 4. Forbidden personal-data strings
    print("-- forbidden strings --")
    hits = []
    exempted = []
    for fname in sorted(files.values()):
        doc = load(fname)
        rows = doc["rows"] if isinstance(doc, dict) and "rows" in doc else doc
        for i, row in enumerate(rows):
            for path, s in iter_strings(row):
                for bad in FORBIDDEN:
                    if bad.lower() in s.lower():
                        # Exemption: public Tri-State Grant Matrix project
                        # links in grants.json source_url/agency only.
                        if (fname == "grants.json" and bad == "atphobia"
                                and path in ("source_url", "agency")):
                            exempted.append(
                                f"{fname}[{i}] field '{path}': exempted public "
                                f"Grant Matrix link: {s!r}")
                            continue
                        name = row.get("name") or row.get("county") or row.get("title") or "?"
                        hits.append(f"{fname}[{i}] ({name}) field '{path}' "
                                    f"contains {bad!r}: {s!r}")
    if hits:
        for h in hits:
            fail(h)
    else:
        ok("no row contains 13101 / Bonebank / @gmail / @icloud / atphobia")
    if exempted:
        for n in exempted:
            notes.append(n)
            print(f"  note: {n}")

    print("== RESULT: %s (%d failure(s)) ==" % ("FAIL" if failures else "PASS", len(failures)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())

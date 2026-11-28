# iCARE Full App — Build Report

**Date:** 2026-11-28 (all times CST unless noted)
**Scope of this report:** DevOps + QA layer only. Data, backend, and
frontend workers were already done; this pass verified their work,
fixed small defects, and added Docker / CI / tests / docs. Nothing was
pushed to GitHub. `~/workspace/i-care-github-pages/` and the ts-spaces
artifact were not touched.

## Verdict

- **Uvicorn run path: VERIFIED** — fresh DB (Alembic + seed), all
  endpoints curled live, USGS + NWS both answered HTTP 200.
- **Full gate: PASS** — ruff, mypy, validate-seed, pytest 30/30.
- **Docker run path: NOT VERIFIED on this VM** — containers cannot
  start here at all (runc `setns: operation not permitted`, even
  `--privileged`; see § Docker verification). The Dockerfile parses
  and builds through step 4/19; the failure is the VM's container
  runtime, not the Dockerfile. `docker compose config` validates.
  CI's `docker build` step will exercise the full build on GitHub
  runners, where Docker works. Do not claim Docker verified until a
  host that can run containers has done `docker compose up` + the curl
  checklist.

## Exact counts (seed data, verified)

| Dataset | Rows |
| --- | --- |
| beacons | 61 |
| towns | 22 |
| businesses | 12 |
| grants | 17 |
| counties | 9 |
| cases | 6 |
| proposals | 7 |
| thinnest | 4 |
| directories | 216 (202 verified / 14 unverified) |

`scripts/validate-seed.py` exit 0 (PASS). All 61 beacons within lat
37.4–38.6 / lng −88.4–−87.2 with town/state/zip; every URL http/https
or null; no forbidden personal-data strings except the 3 documented
exempted Grant Matrix public links in `grants.json` (`source_url` /
`agency` only). Provenance on all 8 wrapped files:
`iCARE family version index.html, November 2026 snapshot`, `2026-11`.
`directories.json` is a bare list (no provenance wrapper) — its
provenance is recorded in `MANIFEST.json`.

## Known issues from the brief — all resolved

1. **Stray `./icare.db` in repo root — DELETED.** Verified absent at
   end of this pass. Added `*.db` (plus `.env`, venvs, caches) to the
   new `.gitignore`.
2. **Ruff: 1 unused `re` import in `scripts/validate-seed.py` —
   FIXED** (import removed). `ruff check .` now passes.
3. **mypy module-resolution failure — FIXED.** Root cause: the repo
   root is a package base, so mypy saw every file twice (`app.models`
   vs `backend.app.models`) and errored before checking anything
   (exit 2). Fix: `explicit_package_bases = true` in
   `[tool.mypy]` in `pyproject.toml`. That unmasked **6 real
   pre-existing type errors in `backend/app/services/live.py`**,
   all fixed in this pass: `int(object)` counter increment (now
   `typing.cast`), and three `exc.response` accesses on
   `HTTPError | ValueError` / `Exception` unions (now a `_exc_status()`
   helper using `getattr`). `mypy backend` now passes:
   `Success: no issues found in 17 source files`.
4. **`data/seed/thinnest.json` had no endpoint — ENDPOINT ADDED.**
   `GET /api/coverage/thinnest` (in `backend/app/routers/reference.py`,
   schema `ThinnestOut` in `schemas.py`) reads the seed JSON at
   runtime — **no new table, no migration**. Returns the 4 towns
   (Enfield 9.3, Crossville 7.1, Equality 6.5, Uniontown 6.4 mi) with
   provenance and `limit`/`offset` pagination. It also appears in
   `GET /api/sources` (count 4). `/api/proposals` still covers the
   franchise proposals for these towns; this endpoint covers the
   ranking itself.
5. **River-gauge labels — VERIFIED and FIXED.** The labels themselves
   were already the USGS stations' own names, but two things were
   misleading and are now fixed in `backend/app/services/live.py`:
   - The per-gauge `town` field was the *first served town*, so the
     New Harmony gauge reported `"town": "Henderson"`. It is now the
     station's own town (`"town": "New Harmony"`).
   - **Bigger defect found while verifying:** the frontend
     (`frontend/js/live.js`) renders `g.name` / `g.site_id` /
     `g.as_of`, but the backend returned only `label` / `site` /
     `observed_at` — every gauge card would have rendered as
     "River gauge" with no timestamp. The backend now also emits
     `name` (= label), `site_id` (= site), and `as_of` (=
     `observed_at`) per gauge, and the frontend renders the new
     per-gauge `note` and top-level `gauge_note`.
   - Every response now carries `gauge_note` plus per-gauge
     `nearest_gauge_for` and `note` (see § Flood-gauge mapping).
   - Covered by 6 new tests in `tests/test_live_labels.py`.

## Files added / changed in this pass

**Added (DevOps/QA/docs):**

- `Dockerfile` — multi-stage `python:3.12-slim`, non-root `icare`
  user, no build secrets, `HEALTHCHECK` on `/health`, entrypoint
  `alembic upgrade head && seed && uvicorn`.
- `.dockerignore`
- `docker-compose.yml` — `api` service, port 8000, named volume
  `icare-data` for `/data/icare.db`, healthcheck, env from `.env`
  (optional), `restart: unless-stopped`. No AWS anywhere.
- `.github/workflows/ci.yml` — push/PR: Python 3.12, pip install,
  ruff, mypy, validate-seed, pytest, secret scan (fails on private
  keys / `sk-` / `ghp_` / `github_pat_` / `AKIA` / Slack tokens),
  `docker build` (no push). Header comment: Pages deploy is
  separate/static-only; no backend Pages deploy here.
- `.gitignore` — venv, `__pycache__`, `*.db`, `.env`, `.pytest_cache`,
  `.mypy_cache`, `.ruff_cache`.
- `tests/test_seed_data.py` — 9 tests (validator exit 0, counts vs
  MANIFEST, geo bounds, URLs, forbidden strings with the documented
  grants exemption, 202/14 split + unverified-flagged, thinnest
  4 rows descending, provenance blocks, frontend has no address/email
  strings).
- `tests/test_frontend_smoke.py` — 4 tests (root 200 + `id="directories"`
  + `id="live"`, JS files 200, live.js mentions nearest-gauge rule,
  `/api/coverage/thinnest`).
- `tests/test_live_labels.py` — 6 tests (gauge note, Henderson→New
  Harmony, Mount Vernon→Mt Carmel, no J.T. Meyers / town-gauge label,
  frontend-contract fields, town filter returns nearest gauge).
- `README.md` — local setup, migrations, seed, tests, Docker, verify-live
  curl checklist, deploy notes, rollback.
- `docs/ARCHITECTURE.md`, `docs/SECURITY.md`, `docs/BACKUP.md`,
  `docs/MERGE-INTO-I-CARE.md` (exact merge plan — see § Merge/push),
  `CONTRIBUTING.md`.
- `BUILD_REPORT.md` (this file).

**Changed (small fixes only):**

- `scripts/validate-seed.py` — removed unused `import re`.
- `pyproject.toml` — `[tool.mypy] explicit_package_bases = true`.
- `backend/app/services/live.py` — nearest-gauge labelling
  (`GAUGE_NOTE`, per-gauge `name`/`site_id`/`as_of`/
  `nearest_gauge_for`/`note`, `town` = station town); mypy fixes
  (`_exc_status()`, `cast(int, …)`).
- `backend/app/routers/reference.py` — `GET /api/coverage/thinnest`;
  `thinnest` entry in `GET /api/sources`.
- `backend/app/schemas.py` — added `ThinnestOut`.
- `frontend/js/live.js` — renders per-gauge `note` and top-level
  `gauge_note`; header contract comment corrected to the real backend
  fields. `frontend/index.html` untouched (still the exact copy).
- Deleted: `./icare.db` (stray runtime artifact).

**Verified, not changed:** `.env.example` holds placeholders only
(`sqlite:///./icare.db`, `ADMIN_TOKEN=<redacted>`,
`admin@example.invalid` contact) — no real values.

## Full test output (2026-11-28, `/tmp/icare-venv/bin/python -m pytest tests/ -v`)

```
platform linux -- Python 3.12.3, pytest-9.2.0, pluggy-1.7.0
rootdir: /home/hatch/workspace/i-care-full-app, configfile: pyproject.toml
collected 30 items

tests/test_api.py::test_health PASSED
tests/test_api.py::test_ready PASSED
tests/test_api.py::test_beacons_list_and_filters PASSED
tests/test_api.py::test_directories_filters_and_facets PASSED
tests/test_api.py::test_reference_endpoints PASSED
tests/test_api.py::test_live_river_mocked PASSED
tests/test_api.py::test_live_river_unknown_town PASSED
tests/test_api.py::test_live_weather_mocked_degraded PASSED
tests/test_api.py::test_live_help_urls_match_frontend PASSED
tests/test_api.py::test_admin_auth PASSED
tests/test_api.py::test_metrics_and_error_envelope PASSED
tests/test_frontend_smoke.py::test_root_serves_frontend_with_directories_and_live_sections PASSED
tests/test_frontend_smoke.py::test_frontend_js_files_serve PASSED
tests/test_frontend_smoke.py::test_live_js_mentions_nearest_gauge_rule PASSED
tests/test_frontend_smoke.py::test_coverage_thinnest_endpoint PASSED
tests/test_live_labels.py::test_gauge_note_names_nearest_gauge_mapping_and_no_jt_meyers_site PASSED
tests/test_live_labels.py::test_henderson_served_by_new_harmony_gauge_not_its_own PASSED
tests/test_live_labels.py::test_mount_vernon_served_by_mt_carmel_gauge_not_its_own PASSED
tests/test_live_labels.py::test_no_gauge_label_claims_jt_meyers_or_a_town_gauge PASSED
tests/test_live_labels.py::test_frontend_contract_fields_present PASSED
tests/test_live_labels.py::test_town_filter_returns_nearest_gauge PASSED
tests/test_seed_data.py::test_validator_passes PASSED
tests/test_seed_data.py::test_counts_match_manifest PASSED
tests/test_seed_data.py::test_beacon_geo_bounds_and_place_fields PASSED
tests/test_seed_data.py::test_all_urls_well_formed_or_null PASSED
tests/test_seed_data.py::test_no_personal_data_strings_with_documented_exemption PASSED
tests/test_seed_data.py::test_directories_verified_split_and_unverified_flagged PASSED
tests/test_seed_data.py::test_thinnest_four_rows_descending PASSED
tests/test_seed_data.py::test_seed_provenance_blocks PASSED
tests/test_seed_data.py::test_frontend_has_no_address_or_email_strings PASSED

30 passed, 15 warnings in 1.73s
```

Warnings (non-failing, pre-existing): 1 Starlette deprecation warning
(`httpx` with `starlette.testclient` — install `httpx2` instead) and
14 httpx `verify=<str>` deprecation warnings from the live client's TLS
setup. Neither affects results.

Full gate, same run:

```
ruff check .            -> All checks passed! (exit 0)
mypy backend            -> Success: no issues found in 17 source files (exit 0)
python scripts/validate-seed.py -> == RESULT: PASS (0 failure(s)) == (exit 0)
python -m pytest tests/ -> 30 passed (exit 0)
```

## Uvicorn verification (run path a) — VERIFIED 2026-11-28 ~13:15 CST

Fresh DB at `/tmp/icare-verify/icare.db` (kept out of the repo):

```
DATABASE_URL=sqlite:////tmp/icare-verify/icare.db alembic upgrade head
# Running upgrade  -> 0001, initial schema: beacons, directories, towns,
# counties, grants, businesses, cases, proposals
python scripts/seed.py --db "$DATABASE_URL"
# Seed complete: beacons=61, directories=216, towns=22, counties=9,
# grants=17, businesses=12, cases=6, proposals=7
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
# Uvicorn running on http://127.0.0.1:8000
```

Curl results (all HTTP 200):

| Check | Result |
| --- | --- |
| `GET /health` | `{"status":"ok","service":"icare-api","version":"0.1.0"}` |
| `GET /ready` | `{"status":"ready","database":"ok","counts":{"beacons":61,"directories":216,"towns":22,"counties":9,"grants":17,"businesses":12,"cases":6,"proposals":7}}` |
| `GET /api/beacons?limit=2` | 200, 2 items (first: Agape Family Ministries, Mt Vernon IN 47620) |
| `GET /api/directories?county=Posey&limit=2` | 200, first: Alexandrian Public Library, verified |
| `GET /api/coverage/thinnest` | 200, total 4 — Enfield 9.3, Crossville 7.1, Equality 6.5, Uniontown 6.4 mi |
| `GET /api/sources` | beacons 61, directories 216, towns 22, counties 9, grants 17, businesses 12, cases 6, proposals 7, thinnest 4 |
| `GET /` | 200, 118,644 bytes, contains `id="directories"` and `id="live"` |
| `GET /js/live.js` | 200 |
| `GET /metrics` | `requests_total: 12, errors_total: 0`, `live_upstream: usgs {ok: 2, fail: 0, last_status: 200}, nws {ok: 1, fail: 0, last_status: 200}` |

### Live-feed verification (real USGS + NWS, observed 2026-11-28 13:15–13:16 CST)

`GET /api/live/river` — HTTP 200, `degraded: []`, all 5 gauges `ok`:

| Site | Station (label) | Stage | Flood stage | Observed (USGS) |
| --- | --- | --- | --- | --- |
| 03322000 | Evansville, IN (Ohio River) | 16.14 ft | 42.0 | 2026-11-28 07:00 −06:00 |
| 03378500 | New Harmony, IN (Wabash River) | 2.36 ft | 36.0 | 2026-11-28 06:30 −06:00 |
| 03377500 | Mt Carmel, IL (Wabash River) | 3.90 ft | 35.0 | 2026-11-28 07:45 −05:00 |
| 03381700 | Shawneetown, IL (Ohio River) | 16.60 ft | 33.0 | 2026-11-28 06:30 −06:00 |
| 03304300 | Newburgh, IN (Ohio River at Newburgh Dam) | 16.62 ft | 38.0 | 2026-11-28 06:00 −06:00 |

`GET /api/live/river?town=Mount Vernon` returned exactly one gauge —
03377500 Mt Carmel, labelled as the Mt Carmel gauge with
`nearest_gauge_for: ["Mount Vernon"]` — the intended behaviour.

`GET /api/live/weather?lat=37.936&lon=-87.898` — HTTP 200,
`"status": "ok"`, 7 periods from NWS gridpoint PAH 155,95. First
period: Today, 54°F, "Partly Sunny"; Tonight 42°F, "Mostly Cloudy then
Chance Rain Showers"; Sunday 57°F, "Showers And Thunderstorms".
Upstream statuses observed: USGS IV 200, NWS points + forecast 200.

## Docker verification (run path b) — NOT VERIFIED ON THIS VM

What was done, in order:

1. `dockerd` was not running. Started per `~/TOOLS.md`:
   `dockerd --iptables=false --ip6tables=false --bridge=none` —
   daemon came up (`docker info` OK, Compose v2.39.2).
2. `docker build -t icare-app:local .` **failed at the image-pull
   layer extract** (default overlayfs driver):
   `failed to extract layer ... to overlayfs ... failed to mount
   /var/lib/docker/containerd/daemon/tmpmounts/...: mount source:
   "overlay", ... err: invalid argument`
   (this VM's kernel has no overlayfs support, like its missing
   netfilter/bridge support).
3. Restarted dockerd with `--storage-driver=vfs` (same iptables/bridge
   flags). Daemon up, `Storage Driver: vfs`.
4. `docker build` retried: first attempt hit a transient registry
   error (`Head "https://registry-1.docker.io/v2/library/python/manifests/3.12-slim":
   unable to decode token response: unexpected EOF`); second attempt
   pulled `python:3.12-slim` (119 MB) and ran steps 1–4/19, then
   **failed at step 5/19 (the first RUN step)**:
   `failed to create task for container: failed to create shim task:
   OCI runtime create failed: runc create failed: unable to start
   container process: error spawning mount remapping thread: mount
   source thread: join container mntns: setns: operation not permitted`
5. `docker run --rm python:3.12-slim echo hello-container` fails with
   the **identical** runc `setns: operation not permitted` error, and
   so does `docker run --rm --privileged ...`. No container can start
   on this VM, privileged or not — this is a sandbox-level restriction
   on joining mount namespaces, not a Dockerfile or compose problem.

Consequences, stated plainly:

- **`docker build` did NOT complete here** (stopped at step 5/19).
  The Dockerfile is syntactically valid through step 5 (steps 1–4
  executed: base pull, ENV/WORKDIR, `COPY requirements.txt`),
  but the `pip install` layer and everything after it never ran here.
- **`docker compose up` was NOT run here** — no container can start.
- **What did validate:** `docker compose config` → `VALID` (full
  rendered config: api service, `DATABASE_URL: sqlite:////data/icare.db`,
  port 8000, volume `icare-data`, healthcheck, `restart:
  unless-stopped`).
- The host-network override for this VM was **not** needed and not
  used, because no container runs at all; the README/ARCHITECTURE
  still document it as the local-VM note for a host where containers
  do start but bridge networking is absent. No host-network workaround
  is baked into the shipped `docker-compose.yml`.
- The failed build container was removed (`docker rm`); the pulled
  `python:3.12-slim` image (119 MB) was left in place for a retry.
  `dockerd` (vfs driver) was left running.

**Next step for Docker:** run `docker compose up -d --build` + the
README curl checklist on any host where Docker containers start
(CI's `docker build` on GitHub runners is the first such check), and
record the result before calling the Docker path verified.

## Flood-gauge mapping note

Gauges are USGS stations labelled by their own station name and river.
Towns without a gauge of their own are served by their nearest gauge —
the API states this in every river response (`gauge_note` +
per-gauge `nearest_gauge_for` / `note`):

- **Henderson (flood stage 36 ft) → New Harmony gauge, USGS 03378500**
  ("Nearest USGS gauge for Henderson; this is the New Harmony gauge,
  not a Henderson gauge.")
- **Mount Vernon (flood stage 35 ft) → Mt Carmel gauge, USGS 03377500**
  ("Nearest USGS gauge for Mount Vernon; this is the Mt Carmel gauge,
  not a Mount Vernon gauge.")
- **J.T. Meyers (flood stage 37 ft) has no USGS IV site** and is not a
  gauge in this API; it is named only in `gauge_note`.
- The other three gauges serve their own towns: Evansville 03322000
  (42 ft), Shawneetown 03381700 (33 ft), Newburgh 03304300 (38 ft).

## Known limits

- **Static Pages cannot run this backend.** GitHub Pages is
  static-only; the backend must run on a host (local / Docker).
  The Pages site keeps serving the root `index.html` untouched.
- **"Live" = NWS weather + USGS river stages + 211 link-outs.** There
  is no news scan in this app; the daily news scan lives in the
  personal iCARE only.
- **14 of 216 directory rows are unverified** and stay flagged as
  such in the API and UI — call 211 or the organization to confirm.
- Live data is cached 10 minutes; gauges report `degraded`, never
  invented, when USGS/NWS is unreachable.
- **Docker not verified on this VM** (see § Docker verification).
- Test warnings: Starlette `httpx` TestClient deprecation + httpx
  `verify=<str>` deprecation (cosmetic, pre-existing).
- `directories.json` is a bare list with no provenance wrapper
  (provenance recorded in `MANIFEST.json`); all other seed files carry
  the standard provenance block.
- The frontend copy contains the public handle `atphobia82` in the
  "Oak Grove Mercy" song credit and the public Tri-State Grant Matrix
  URLs — the same public-project-handle exemption as the seed data,
  not personal data. `frontend/index.html` itself was not modified.

## Exact merge / push steps (for the parent to run next)

Do NOT push from a subagent turn. Full plan with checks is in
`docs/MERGE-INTO-I-CARE.md`; the commands, condensed:

```bash
# 1. Sanity in this workspace (all must pass; no stray db)
cd ~/workspace/i-care-full-app
/tmp/icare-venv/bin/ruff check .
/tmp/icare-venv/bin/mypy backend
/tmp/icare-venv/bin/python scripts/validate-seed.py
/tmp/icare-venv/bin/python -m pytest tests/ -q   # 30 passed
ls icare.db 2>/dev/null || echo "no stray db — good"

# 2. Merge into a clean clone (root index.html must stay untouched)
git clone https://github.com/ATphobia22/I-CARE.git icare-merge
cd icare-merge
git checkout -b full-app-merge
SRC=~/workspace/i-care-full-app
cp -r "$SRC/backend" "$SRC/frontend" "$SRC/data" "$SRC/scripts" "$SRC/tests" .
cp "$SRC/Dockerfile" "$SRC/docker-compose.yml" "$SRC/.dockerignore" \
   "$SRC/.env.example" "$SRC/alembic.ini" "$SRC/pyproject.toml" \
   "$SRC/requirements.txt" "$SRC/CONTRIBUTING.md" "$SRC/BUILD_REPORT.md" .
# .gitignore, docs/, .github/: merge by hand — I-CARE may already have
# its own; never overwrite its README/.gitignore/Pages workflows.
git diff --stat -- index.html   # MUST be empty
test -f index.html && echo "root index.html still present"

# 3. Verify from the new home, then commit + push the branch
python3.12 -m venv /tmp/icare-merge-venv
/tmp/icare-merge-venv/bin/pip install -r requirements.txt
cp .env.example .env
/tmp/icare-merge-venv/bin/alembic upgrade head
/tmp/icare-merge-venv/bin/python scripts/seed.py
/tmp/icare-merge-venv/bin/python -m pytest tests/ -q
git add backend frontend data scripts tests docs .github \
        Dockerfile docker-compose.yml .dockerignore .env.example \
        alembic.ini pyproject.toml requirements.txt CONTRIBUTING.md BUILD_REPORT.md
git commit -m "Add iCARE full app: FastAPI backend + frontend + seed data"
git push -u origin full-app-merge
# Then open a PR; merge only after CI (ruff, mypy, validate-seed,
# pytest, secret scan, docker build) is green.
```

After the merge: confirm https://atphobia22.github.io/I-CARE/ still
serves the root `index.html`, and run the Docker verification on a
host where containers start (see § Docker verification).

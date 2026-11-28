# Security

## No secrets in the repo

- No credential, token, password, or private key is committed — ever.
  `.env.example` contains placeholders only (`sqlite:///./icare.db`,
  `ADMIN_TOKEN=<redacted>`, `admin@example.invalid` contact).
- CI enforces this with a secret scan on every push/PR
  (`.github/workflows/ci.yml`, "Secret scan" step): it fails the build
  on private-key blocks, `sk-…`, `ghp_…` / `github_pat_…`, `AKIA…`,
  and Slack tokens anywhere in the tree. Run the same check locally
  before committing:

```bash
! grep -RInE \
  -e '-----BEGIN (RSA |OPENSSH |EC |DSA |PGP )?PRIVATE KEY-----' \
  -e 'sk-[A-Za-z0-9]{20,}' \
  -e 'ghp_[A-Za-z0-9]{36}' \
  -e 'github_pat_[A-Za-z0-9_]{22,}' \
  -e 'AKIA[0-9A-Z]{16}' \
  --exclude-dir=.git --exclude-dir=__pycache__ --exclude='*.py' \
  .
```

- `*.db`, `.env`, and caches are gitignored (see `.gitignore`).
  A stray `./icare.db` left in the repo root was deleted 2026-11-28;
  it is a runtime artifact, never committed.
- If a real secret is ever committed by accident: rotate/revoke it
  first, then purge it from history — deleting the file from a later
  commit is not enough.

## ADMIN_TOKEN

- Admin endpoints (`POST /api/admin/refresh`) are gated by the
  `X-Admin-Token` header compared against `ADMIN_TOKEN` from the
  environment (`.env` file or container env). There is no default
  token: if `ADMIN_TOKEN` is unset, admin endpoints return
  `503 admin_disabled`. Never put a real token in `.env.example`,
  in code, in CI logs, or in a Docker image layer.
- The token only clears the live-data caches and reports counts. It
  does not write data, run migrations, or expose the database.

## Live-proxy allowlist

The backend fetches live data from exactly three hosts:

- `api.weather.gov`
- `waterservices.usgs.gov`
- `forecast.weather.gov`

Nothing else is ever fetched. The NWS forecast URL is validated to
start with `https://api.weather.gov/` before being followed. There is
no open proxy, no user-supplied URL fetching, and no server-side
request to arbitrary hosts. Upstream failures degrade to HTTP 200
`degraded` payloads — the API never leaks upstream error bodies
verbatim beyond a 200-character detail string on weather.

## Input validation

- All query parameters are validated by FastAPI/Pydantic:
  `limit` 1–100, `offset >= 0`, `lat` −90…90, `lon` −180…180.
  Unknown `?town=` on `/api/live/river` returns a 400 error envelope.
- All database access goes through SQLAlchemy ORM with bound
  parameters. No raw SQL is built from user input anywhere (the only
  `text()` call is the constant `SELECT 1` in `/ready`).
- The frontend escapes all API-supplied strings before inserting them
  into the page (`esc()` in `frontend/js/live.js` and
  `frontend/js/directories.js`).

## No tracking / analytics

- No analytics, no tracking pixels, no third-party scripts, no
  cookies set by the app. The only outbound requests the server makes
  are the allowlisted USGS/NWS fetches above. Logs are one JSON line
  per request (method, path, status, duration, request id) with no
  personal data.
- CORS allows only the configured origins, credentials are off, and
  only GET/POST are permitted.

## Container / host hardening

- The Docker image runs as non-root user `icare`; the SQLite file
  lives on a named volume, not in the image.
- Put a TLS-terminating reverse proxy in front of port 8000 in any
  real deployment; do not expose uvicorn directly to the internet.
  Set `CORS_ORIGINS` to the public origin only.
- Keep the host OS, Docker, and Python dependencies patched;
  `requirements.txt` is pinned — bump deliberately and re-run the
  full test suite.

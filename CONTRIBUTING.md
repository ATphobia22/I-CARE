# Contributing

## Ground rules

- **Evidence over theater.** Real data, real provenance, or an honest
  "unavailable". Never fabricate, never dress a guess as a measurement.
  A visualization is never evidence.
- **No personal data in the repo.** No street addresses, no personal
  emails, no private identifiers — in code, seed data, or the frontend
  copy. The documented exemption is narrow: the public Tri-State Grant
  Matrix project links (`atphobia22.github.io/Tri-State-Grant-Matrix`,
  `github.com/ATphobia22/Tri-State-Grant-Matrix`) in `grants.json`
  `source_url`/`agency` only. Everything else with those strings fails
  `scripts/validate-seed.py` and `tests/test_seed_data.py`.
- **Unverified stays unverified.** A directory row is verified only
  when `status == "verified"` AND `verified_on` is set. Never upgrade
  a row, never invent a verification date.
- **No silent governance.** Technology informs people; it does not
  silently govern them. Human authority stays final.
- **No AWS, no paid services, no lock-in.** Standard open code the
  owner can keep, move, and rebuild without this project.

## Workflow

1. Work on a branch; keep changes small and scoped.
2. Before opening a PR, run the full gate locally:

```bash
ruff check .
mypy backend
python scripts/validate-seed.py
python -m pytest tests/ -q
```

All four must pass. CI runs the same gate plus a secret scan and a
`docker build`.

3. If you change seed data, update `data/seed/MANIFEST.json` counts
   and re-run the validator — counts must match exactly.
4. If you change a live endpoint, update the matching tests
   (`tests/test_api.py` mocks upstreams — no test may depend on live
   NWS/USGS) and the README curl checklist if the contract changed.
5. If you change the river gauges, update the nearest-gauge note in
   `backend/app/services/live.py` (`GAUGE_NOTE`), the README gauge
   section, and `tests/test_live_labels.py`. Gauge labels are the
   USGS station's own name/river — never the town served.

## What not to do

- Do not commit `*.db`, `.env`, `__pycache__`, or venvs (gitignored).
- Do not add a GitHub Pages deploy for the backend — Pages is
  static-only and serves the I-CARE root `index.html` separately
  (see `docs/MERGE-INTO-I-CARE.md`).
- Do not add tracking, analytics, or third-party scripts.
- Do not add a new upstream host to the live fetches without updating
  the allowlist in `backend/app/services/live.py`, `docs/SECURITY.md`,
  and the README.

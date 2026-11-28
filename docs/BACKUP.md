# Backup & restore

The entire application state is **one SQLite file**. There is no other
database, no uploads directory, and no user accounts to back up.

## What to back up

| Item | Location | How |
| --- | --- | --- |
| Database | `./icare.db` (local) or `/data/icare.db` (Docker volume `icare-data`) | File copy (see below) |
| Seed data | `data/seed/*.json` (+ `MANIFEST.json`) | In the repo — back up with the code |
| Config | `.env` (real values) | Copy to the same safe place as the DB backup; never commit it |
| Code | the repo | Git |

## Backup (SQLite file copy)

SQLite is a single file, but copying it while the app is writing can
produce a corrupt copy. Do one of these, in order of preference:

```bash
# 1. Safest: SQLite online backup (works while the app runs)
sqlite3 /data/icare.db ".backup /backups/icare-$(date +%F).db"

# 2. Or stop the app, copy, restart:
docker compose stop api
cp /var/lib/docker/volumes/icare-data/_data/icare.db /backups/icare-$(date +%F).db
docker compose start api

# 3. Local (non-Docker) equivalent:
#    stop uvicorn, then: cp ./icare.db /backups/icare-$(date +%F).db
```

Keep several dated copies (e.g. daily, 7 days) plus one copy off the
host. Verify a backup by opening it read-only and checking `/ready`
counts against it:

```bash
sqlite3 "file:/backups/icare-2026-11-28.db?mode=ro" "SELECT COUNT(*) FROM beacons;"
# expect 61
```

## Restore

```bash
# Docker:
docker compose stop api
cp /backups/icare-2026-11-28.db /var/lib/docker/volumes/icare-data/_data/icare.db
docker compose start api

# Local:
# stop uvicorn, cp /backups/icare-2026-11-28.db ./icare.db, restart uvicorn
```

Then run the verify checklist in README (`/health`, `/ready` — expect
`beacons: 61, directories: 216, towns: 22, counties: 9, grants: 17,
businesses: 12, cases: 6, proposals: 7`). The container entrypoint
re-runs migrations + idempotent seed on start, so a restored DB is
brought up to date automatically — but it will not remove rows; if the
backup predates a bad seed, re-seed from the matching `data/seed/`
snapshot after restore.

## What backup does NOT cover

- **Live data is not backed up and cannot be restored.** River stages
  and weather are fetched fresh from USGS/NWS on demand and cached in
  memory only (10-minute TTL). A restore never needs old live values.
- **The frontend is static code**, not data — it comes back with the repo.
- **Logs and `/metrics` counters** are process-lifetime only and are not
  preserved across restarts.
- **A backup is a point in time.** Anything seeded or changed after the
  backup timestamp is lost on restore. Seed is idempotent, so re-running
  `scripts/seed.py` from the current `data/seed/` after a restore
  re-applies later seed changes — but only for rows the seed files
  describe.

# Merge plan: i-care-full-app → ATphobia22/I-CARE

Goal: land `backend/`, `frontend/`, `data/`, and the DevOps/docs layer
into the `ATphobia22/I-CARE` repo **without touching the Pages site** —
the Pages site keeps serving the root `index.html` exactly as it does
today. The backend cannot run on GitHub Pages (static-only); it lives
in the same repo so code, data, and docs travel together, and runs
elsewhere (local / Docker host).

## The rule

- **Pages serves `index.html` at the repo root. Never overwrite it,
  never move it, never add a Pages workflow that deploys anything
  else.** The full-app frontend lives in `frontend/index.html` — a
  separate copy. The root `index.html` and `frontend/index.html` are
  related but independent files; merging must not conflate them.
- Do not add a backend deploy to the Pages workflow, and do not add a
  Pages deploy for the backend in this app's CI (there is a comment to
  that effect at the top of `.github/workflows/ci.yml`).

## Pre-merge checklist (in this workspace)

```bash
cd ~/workspace/i-care-full-app
/tmp/icare-venv/bin/ruff check .          # must pass
/tmp/icare-venv/bin/mypy backend          # must pass
/tmp/icare-venv/bin/python scripts/validate-seed.py   # exit 0
/tmp/icare-venv/bin/python -m pytest tests/ -q        # 30 passed
ls icare.db 2>/dev/null || echo "no stray db — good"  # must be absent
git status --short                        # only intended files
```

Also confirm `frontend/index.html` is still the exact family-version
copy (md5 against the source of truth) and that no file in the merge
contains a real secret (CI's secret scan re-checks on push).

## Merge commands

From a clean clone of the target repo. These commands copy the app in
as new top-level directories; nothing at the root is overwritten.

```bash
git clone https://github.com/ATphobia22/I-CARE.git icare-merge
cd icare-merge
git checkout -b full-app-merge
git status --short   # must be clean before you start

SRC=~/workspace/i-care-full-app

# 1. App code + data + frontend (new directories — no root files touched)
cp -r "$SRC/backend" "$SRC/frontend" "$SRC/data" "$SRC/scripts" "$SRC/tests" .

# 2. DevOps / docs / config (new files at root — verify none exist first!)
ls Dockerfile docker-compose.yml .dockerignore .gitignore \
   .env.example alembic.ini pyproject.toml requirements.txt \
   README.md CONTRIBUTING.md BUILD_REPORT.md 2>/dev/null
# If any of the above ALREADY exists in I-CARE, stop: diff it by hand
# and merge the contents instead of overwriting. In particular, if
# I-CARE has its own README.md or .gitignore, keep its content and
# append the full-app sections rather than replacing the file.
cp "$SRC/Dockerfile" "$SRC/docker-compose.yml" "$SRC/.dockerignore" \
   "$SRC/.env.example" "$SRC/alembic.ini" "$SRC/pyproject.toml" \
   "$SRC/requirements.txt" "$SRC/CONTRIBUTING.md" "$SRC/BUILD_REPORT.md" .
cp "$SRC/.gitignore" .gitignore.full-app   # review, then merge into I-CARE's .gitignore by hand
cp -r "$SRC/docs" docs-full-app           # review, then move into docs/ by hand
cp -r "$SRC/.github" .github-merge        # review: I-CARE may already have workflows;
                                          # add ci.yml alongside, never replace Pages workflows

# 3. Verify the Pages root is untouched
git status --short
git diff --stat -- index.html              # must be EMPTY — no change
test -f index.html && echo "root index.html still present"

# 4. Verify the app still works from its new home
python3.12 -m venv /tmp/icare-merge-venv
/tmp/icare-merge-venv/bin/pip install -r requirements.txt
cp .env.example .env
/tmp/icare-merge-venv/bin/alembic upgrade head
/tmp/icare-merge-venv/bin/python scripts/seed.py
/tmp/icare-merge-venv/bin/python -m pytest tests/ -q   # 30 passed
/tmp/icare-merge-venv/bin/ruff check . && /tmp/icare-merge-venv/bin/mypy backend

# 5. Commit + push (parent runs this; do NOT push from a subagent turn)
git add backend frontend data scripts tests docs .github \
        Dockerfile docker-compose.yml .dockerignore .env.example \
        alembic.ini pyproject.toml requirements.txt CONTRIBUTING.md BUILD_REPORT.md
git status --short   # review the list: no *.db, no .env, no __pycache__
git commit -m "Add iCARE full app: FastAPI backend + frontend + seed data

Backend (SQLite/Alembic), live USGS/NWS river+weather, directories,
thinnest-coverage endpoint, Docker + CI. Pages root index.html untouched."
git push -u origin full-app-merge
```

Then open a PR in ATphobia22/I-CARE and let CI run (ruff, mypy,
validate-seed, pytest, secret scan, docker build). Merge only after CI
is green.

## After the merge

- Pages is unaffected: https://atphobia22.github.io/I-CARE/ still serves
  the root `index.html`. Confirm with a text fetch after the merge.
- The backend runs where it is deployed (local / Docker host), not on
  Pages. The `frontend/` copy is served by that backend at `/`.
- The `icare.db` runtime file is created on first run and is gitignored;
  it must never be committed to I-CARE either.
- Future seed updates: edit `data/seed/*.json`, re-run
  `scripts/validate-seed.py`, update `MANIFEST.json` counts, and run
  `scripts/seed.py` on the deployed host (idempotent upsert).

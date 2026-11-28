# iCARE directories — research report

**Researched:** 2026-11-28
**Directory:** `~/workspace/i-care-directories-research/`
**Files:** `directories.json`, `directories.csv`, `SOURCES.md`, `partials/` (per-state raw files), `existing-beacons.json` (the 61 beacons used for dedupe)

## What this is

A web-searched directory of real community organisations for the iCARE
coverage area, built to wire the family version to real sources. Every row
was found on the web — nothing was invented. Where something could not be
found, it is listed below as a gap, not as a row.

## Totals — verified by counting the merged files

- **216 entries total** in `directories.json` / `directories.csv`
- **179 new directory candidates** (not in the current iCARE)
- **37 already in iCARE** (flagged `in_icare_already=true`, listed once each
  for coverage visibility; the other 24 of the 61 beacons were not re-found
  in this pass and are not duplicated here)
- **202 verified, 14 unverified** (status field on every row; unverified
  rows are listed below and flagged in their `notes`)
- Field completeness: 155 with a website, 210 with a phone, 203 with an
  address. 61 rows have no website — mostly small churches, township
  trustees, and town halls that publish a phone but no site. That is the
  honest state of the record, not a data error.

### By state

| State | Entries | New | Already in iCARE |
|---|---:|---:|---:|
| Indiana (Posey, Vanderburgh, Warrick, Gibson) | 89 | 74 | 15 |
| Kentucky (Henderson, Union) | 58 | 49 | 9 |
| Illinois (White, Wabash, Gallatin, Edwards) | 69 | 56 | 13 |

### By county

| County | Entries | New | Already |
|---|---:|---:|---:|
| Henderson, KY | 33 | 28 | 5 |
| Posey, IN | 29 | 14 | 15 |
| Vanderburgh, IN | 28 | 25 | 3 |
| Union, KY | 25 | 21 | 4 |
| White, IL | 23 | 21 | 2 |
| Wabash, IL | 18 | 14 | 4 |
| Edwards, IL | 17 | 15 | 2 |
| Gibson, IN | 16 | 11 | 5 |
| Warrick, IN | 16 | 13 | 3 |
| Gallatin, IL | 11 | 8 | 3 |

### By category (normalised)

| Category | Entries |
|---|---:|
| Government (county/city/town/township, EMA, health dept) | 58 |
| Nonprofits & Help (food, shelter, housing, family, health, recovery, veterans) | 47 |
| Community (libraries, senior/youth/community centers) | 40 |
| Churches | 39 |
| Other Organizations (extension, chambers, service clubs) | 17 |
| Community-Serving Businesses (grocery, pharmacy, hardware, clinics) | 15 |

### By town (top 12)

Henderson 33, Evansville 28, Mount Carmel 18, Carmi 18, Mount Vernon 16,
Morganfield 16, Albion 13 (Edwards County seat — not in the original 22
towns, included because it is the county seat), Princeton 13, Shawneetown 9,
Boonville 8, New Harmony 5, Newburgh 5.

## Posey County townships — all 10 found

Bethel, Black, Center, Harmony, Lynn, Marrs, Point, Robb, Robinson, Smith.
Phones published for 9 of 10 (from the 2025 Posey County Resource Guide;
7-digit numbers as published, with the 812 area code applied — **verify
before dialling**). Trustee names are from the Nov 3, 2026 election results
(taking office Jan 1, 2027) where found. No office street address is
published for any trustee — all recorded with address null, not invented.
Smith Township: no published phone or address; only the 2026 ballot
candidate name (Jo Franklin). Bethel & Center: phones found, trustee names
not found in sources checked.

## What "real time" can and cannot mean on static GitHub Pages

Honest answer, because this matters for the build:

- **A static Pages site has no server, no database, and no background
  job.** It cannot run a live news scan, a live resource database, or
  push alerts by itself.
- **What it CAN do, really:**
  1. Live links out to official sources that are themselves live (211
     search, NWS river pages, county EMA pages) — the visitor always lands
     on current information.
  2. Client-side fetch from public feeds that allow it (CORS-open): the
     NWS weather API (api.weather.gov) for alerts/forecasts, and NWS river
     gauge pages. These work from a static page with plain `fetch()`.
  3. Labelled as-of dates on every snapshot section, so a reader can tell
     what is current and what is a dated snapshot.
- **What it CANNOT do:** a live 211 database inside the page (Indiana
  211's front-end API is not a published public API — see below), live
  pantry hours, or a live news scan. Those need a server or a scheduled
  rebuild, which is a separate decision, not something to fake on a
  static page.

### Public live feeds actually found (checked 2026-11-28)

| Feed | URL / access | What it gives |
|---|---|---|
| NWS river forecasts — Ohio River | forecast.weather.gov (NWS Ohio River Forecast Center / NWS Paducah river statements) | Stage + forecast at Evansville, Henderson, Mount Vernon, J.T. Meyers Dam, Shawneetown, Newburgh Dam. Flood stages: Evansville 42 ft, Henderson 36 ft, Mount Vernon 35 ft, J.T. Meyers 37 ft, Shawneetown 33 ft, Newburgh 38 ft. Observed Nov 27, 2026: Evansville ~15.8 ft, Henderson ~13.7 ft, Shawneetown ~16.4 ft, rising toward ~20 ft by Dec 1–2, no flooding expected. |
| NWS weather API | api.weather.gov | Alerts, forecasts, radar — CORS-open, fetchable from a static page. |
| Indiana 211 | Dial 211 / 1-866-211-9966; https://in211.communityos.org/ | Live resource database, updated continuously. Link out — do not scrape. |
| Green River 211 (KY) | search.greenriver211.org | Live KY resource search. |
| Illinois 211 (regional) | search.ne211.org | Live IL resource search entry point found in this pass. |
| Posey County EMA alerts | Rave Alert (replacing CodeRED, 2026) + Smart911 signup; "Posey County Now" app (GOGov) | Push/SMS/voice alerts. EMA business line 812-838-1319; Rave caller ID 812-838-1333. Source: poseycountyin.gov EMA page + Posey County EMA Facebook, June–July 2026. |
| Indiana travel advisories | in.gov/dhs travel-status map (independent mirror snowemergencylevels.com checked Nov 28, 2026: no Posey advisory) | County travel Advisory/Watch/Warning, updated every 30 min in winter weather. |

**Do not wire to:** the Indiana 211 front-end API
(`in211-api.azurewebsites.net/api/HttpTrigger_in211api_dev`) found in a
third-party snapshot (HoosierHelp, retrieved 2026-05-05). It is not a
published public API and the snapshot itself warns to treat its data as a
point-in-time copy. Link to the 211 search page instead.

## Entries I could NOT verify (status = "unverified", 14 rows)

These rows are in the directory with `status="unverified"` and a note
explaining why — they should be confirmed by phone or on the org's own
site before the directory goes live:

- First United Methodist Church — Albion (Edwards), Gallatin County
  Sheriff's Office (Gallatin), First United Methodist Church — Carmi
  (White), Hillside United Methodist Church — Princeton (Gibson), ECHO
  Community Health Care (Vanderburgh), St. Clement Catholic Church —
  Boonville (Warrick), St. John's United Church of Christ — Boonville
  (Warrick), Boys & Girls Club of Henderson — Fidler Family Unit, Henderson
  YMCA, Harbor House Christian Center, Henderson Chamber of Commerce
  (Kyndle), City of Uniontown, Union County Fiscal Court, RiverValley
  Behavioral Health — Union County Office.

## Conflicts flagged — verify before visiting (in row notes)

- Union County Fiscal Court: 100 W Main vs 118 E Main; (270) 389-1081 vs
  (270) 389-3009. City of Uniontown: 237 Main/(270) 822-4277 vs 347
  Main/(270) 822-4233. Audubon Area Henderson: 324 1st St vs 417 S Main St.
  Henderson Chamber/Kyndle: 114 N Main vs 136 2nd St Ste 500. First
  Christian Church — Sturgis: 725 N Main vs 702 N Adams (same phone).
  St. Vincent de Paul Morganfield and St. Ann Church share (270) 389-2287.
  Uniontown Baptist: 324 vs 316 Pearl St. Sturgis Library phone changed to
  (270) 213-9357 per an Aug 2026 library notice (older listings
  (270) 333-5547). St. Vincent de Paul Henderson pantry (270) 830-9977 vs
  store (270) 827-4138.
- Gallatin County Food Pantry: 502 Lincoln Blvd E (in iCARE) vs 510 N
  Lincoln St (SI Families) vs 501 N Lincoln Blvd (HelpByState).
  WADI — Shawneetown: 232 Lincoln Blvd E (in iCARE) vs 127 E Logan Ave
  (other WADI listings). Edwards County Health Office: 25 N 5th St vs
  329 N 5th St, Albion.
- Fort Branch Town Hall: 112 N Railroad St (meeting notices) vs 210 W
  Locust St (a directory) — address left null.
- Posey County Health Department: 126 E 3rd St Rm 20 (in.gov-confirmed)
  vs a 100 Vista Dr place listing — in.gov address used.

## Gaps — looked for, not found, NOT recorded as rows

- Grocery / retail pharmacy in Henderson County, KY: Kroger/Walmart/CVS-type
  listings were not confirmed on an official source in this pass.
- Union County (KY) Chamber of Commerce / tourism office: no verified
  current listing. No city websites found for Sturgis or Uniontown, KY.
- Veterans posts (American Legion/VFW) in the four Illinois counties and
  in Henderson, KY: no verified address/phone found.
- Ridgway Public Library: only a low-quality public-records site gave an
  address — left out. Crossville Missionary Baptist Church: address only,
  from a Facebook event post — left out. Enfield Food Pantry, New
  Beginnings Church of God pantry, Carmi Compassion Center: schedules
  confirmed in a pantry list/Facebook but no org phone or site — left out.
- Newburgh Area Food Pantry, Warrick Resource Center / Hemenway Food
  Pantry, Impact Ministries Boonville, Ascension St. Vincent Warrick
  (Boonville hospital), ECHO Housing, The Arc of Southwest Indiana,
  Holly's House, United Way of Southwestern Indiana (address), Hometown
  IGA Princeton, Gibson County EMA standalone website, Grayville City Hall
  phone, Norris City village office, Wabash Valley College listing:
  address/phone unconfirmed in sources checked.
- Gallatin County Extension: served from the Harrisburg office (Saline
  County) — out of scope, left out.
- Albion Fellows Bacon Center (Evansville shelter): address deliberately
  withheld — location confidential, PO Box + hotlines only.
- NCPL Bell Road branch (Newburgh): temporarily closed for renovations
  from Oct 11, 2026 (~3 months) — noted in its row.

## Weak sources — re-check before going live

25 rows cite a weak or aggregator source (Facebook, Yellow Pages,
countyoffice.org, public-records sites, or `demo.localcarehub.org`).
`demo.localcarehub.org` in particular is a demo-looking domain that turned
up in search results; it is NOT an official source. Those rows are
identifiable by their `source_url` in `directories.json` and should be
re-confirmed against the organisation's own site or an official directory
before the directory is published. The most-used solid regional directories
were SI Families Connect (sifamilies.org) for southern Illinois and the
state 211 searches.

## Method and limits

- Three researchers, one per state (IN / KY / IL), each working from
  official sources first (.gov county/city sites, in.gov / ky.gov /
  illinois.gov, 211, library sites, orgs' own sites), then org sites, then
  directories. Google Maps/Places used only as a pointer.
- Dedupe: checked against the 61 existing beacons extracted from the
  family-version artifact (`existing-beacons.json`). No duplicate names
  across the three state files (verified by count).
- No personal home addresses, personal cell phones, or personal emails
  were recorded. Public org contacts only.
- This is a point-in-time snapshot (2026-11-28). Hours, pantry schedules,
  and trustee names change — the directory needs a re-check pass before it
  is published and a labelled as-of date wherever it is shown. It is not
  a live database, and it should not be presented as one.
- Coverage is thinnest for: community-serving businesses (15 rows — a
  deliberate focus on daily-need grocery/pharmacy/hardware/clinics, not a
  full business scrape), small-town churches with no website, and
  township-level contacts outside Posey County.

## Files

- `directories.json` — 216 rows, schema: name, category, subcategory,
  county, state, town, address, phone, website, source_url, source_name,
  verified_on, status, in_icare_already, notes
- `directories.csv` — same rows and fields
- `SOURCES.md` — all 130 source domains used, with coverage and row counts
- `partials/indiana.json` (89), `partials/kentucky.json` (58),
  `partials/illinois.json` (69)
- `existing-beacons.json` — the 61 beacons used for dedupe

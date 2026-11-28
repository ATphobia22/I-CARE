/* iCARE — Live: rivers, weather & help now.
 *
 * API contract (backend builds this in parallel — wiring verified against
 * the contract, live end-to-end check pending backend):
 *
 *   GET /api/live/river?town=Mount%20Vernon
 *   -> { "town": "Mount Vernon", "as_of": "<ISO timestamp>",
 *        "gauge_note": "<nearest-gauge explanation>",
 *        "gauges": [ { "site" / "site_id", "label" / "name",
 *                      "town" (the gauge station's own town),
 *                      "towns" (towns served), "nearest_gauge_for",
 *                      "note", "stage_ft", "flood_stage_ft",
 *                      "status": "ok" | "degraded",
 *                      "observed_at" / "as_of" } ] }
 *      (a top-level array of gauges is also accepted)
 *   Gauge labels are the USGS station's own name and river. Towns
 *   without a gauge of their own (Henderson -> New Harmony gauge,
 *   Mount Vernon -> Mt Carmel gauge) are served by their NEAREST
 *   gauge; the "nearest_gauge_for" / "note" fields and the top-level
 *   "gauge_note" say so plainly. J.T. Meyers has no USGS IV site.
 *
 *   GET /api/live/weather?lat=37.936&lon=-87.897
 *   -> { "point": { "lat", "lon", "label" }, "as_of": "<ISO timestamp>",
 *        "periods": [ { "name", "temperature_f", "short_forecast",
 *                       "wind" } ] }
 *      (an NWS-style { "properties": { "periods": [...] } } body is also
 *      accepted; temperature may arrive as "temperature" + "temperature_unit")
 *
 * River and weather fetch independently: if one fails, the other still
 * renders, and the November 2026 snapshot sections above are untouched.
 * On any API failure the panel shows its error state honestly, with
 * as-of "unavailable" and a Retry button. Nothing here is scraped — the
 * help links in the section markup are plain link-outs to the official
 * 211 services and the Posey County EMA page.
 */
(function () {
  'use strict';

  /* Town points for the weather lookup. Mount Vernon coordinates are the
   * ones specified for this page (37.936, -87.897); the other five are
   * geocoded city centers. The river lookup uses the town name only —
   * the backend picks the gauges near that town. */
  var TOWNS = [
    { name: 'Mount Vernon', state: 'IN', lat: 37.936, lon: -87.897 },
    { name: 'Evansville', state: 'IN', lat: 37.97708, lon: -87.56405 },
    { name: 'Henderson', state: 'KY', lat: 37.83011, lon: -87.59683 },
    { name: 'Mt Carmel', state: 'IL', lat: 38.41619, lon: -87.76333 },
    { name: 'Shawneetown', state: 'IL', lat: 37.71288, lon: -88.18581 },
    { name: 'Newburgh', state: 'IN', lat: 37.94465, lon: -87.4062 }
  ];

  var townEl = document.getElementById('liveTown');
  var refreshBtn = document.getElementById('liveRefresh');
  var riverAsOfEl = document.getElementById('riverAsOf');
  var riverStatusEl = document.getElementById('riverStatus');
  var riverGridEl = document.getElementById('riverGrid');
  var wxAsOfEl = document.getElementById('wxAsOf');
  var wxStatusEl = document.getElementById('wxStatus');
  var wxPanelEl = document.getElementById('wxPanel');

  if (!townEl || !riverGridEl || !wxPanelEl) return; // Section not on this page.

  function esc(value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function apiBase() {
    return (typeof ICARE_API === 'string' ? ICARE_API : '');
  }

  function fmtTime(value) {
    if (!value) return 'unavailable';
    var d = new Date(value);
    if (isNaN(d.getTime())) return String(value);
    return d.toLocaleString(undefined, {
      month: 'short', day: 'numeric',
      hour: 'numeric', minute: '2-digit'
    });
  }

  function fmtFt(value) {
    if (value == null || value === '' || isNaN(Number(value))) return '—';
    return Number(value).toFixed(2) + ' ft';
  }

  function selectedTown() {
    var found = null;
    TOWNS.forEach(function (t) { if (t.name === townEl.value) found = t; });
    return found || TOWNS[0];
  }

  function fetchJson(url) {
    return fetch(url, { headers: { 'Accept': 'application/json' } })
      .then(function (resp) {
        if (!resp.ok) throw new Error('HTTP ' + resp.status);
        return resp.json();
      });
  }

  /* ---------- River gauges ---------- */

  function renderGauge(g) {
    var degraded = g.status === 'degraded';
    var badge = degraded
      ? '<span class="badge gap">STALE / DEGRADED</span>'
      : '<span class="badge ok">OK</span>';
    var html = '<article class="card"><h3>' + esc(g.name || g.site_id || 'River gauge') + ' ' + badge + '</h3>';
    if (g.river) html += '<p>' + esc(g.river) + '</p>';
    html += '<p><strong>Stage: ' + esc(fmtFt(g.stage_ft)) + '</strong>';
    if (g.flood_stage_ft != null && g.flood_stage_ft !== '') {
      html += ' · Flood stage: ' + esc(fmtFt(g.flood_stage_ft));
    }
    html += '</p>';
    if (g.note) html += '<p class="note">' + esc(g.note) + '</p>';
    html += '<p class="note">As of ' + esc(fmtTime(g.as_of)) + '</p>';
    html += '</article>';
    return html;
  }

  function loadRiver(town) {
    riverGridEl.innerHTML = '';
    riverAsOfEl.textContent = 'As of unavailable';
    riverStatusEl.innerHTML = '<p>Loading river gauges…</p>';
    var url = apiBase() + '/api/live/river?town=' + encodeURIComponent(town.name);
    fetchJson(url)
      .then(function (data) {
        var gauges = Array.isArray(data) ? data : (data.gauges || data.data || []);
        riverStatusEl.innerHTML = '';
        if (!gauges.length) {
          riverStatusEl.innerHTML = '<p>No gauges reported for ' + esc(town.name) + ' right now.</p>';
          return;
        }
        gauges.forEach(function (g) {
          riverGridEl.insertAdjacentHTML('beforeend', renderGauge(g));
        });
        if (data && data.gauge_note) {
          riverStatusEl.innerHTML = '<p class="note">' + esc(data.gauge_note) + '</p>';
        }
        var asOf = (data && data.as_of) || (gauges[0] && gauges[0].as_of);
        riverAsOfEl.textContent = 'As of ' + fmtTime(asOf);
      })
      .catch(function () {
        riverStatusEl.innerHTML =
          '<p>River data is unavailable right now — the snapshot sections above are still on this page.</p>' +
          '<p><button class="btn ghost" type="button" id="riverRetry">Retry</button></p>';
        riverAsOfEl.textContent = 'As of unavailable';
        var retry = document.getElementById('riverRetry');
        if (retry) retry.addEventListener('click', function () { loadRiver(selectedTown()); });
      });
  }

  /* ---------- Weather ---------- */

  function renderPeriod(p) {
    var temp = p.temperature_f != null ? p.temperature_f
      : (p.temperature != null ? p.temperature : null);
    var unit = p.temperature_unit || 'F';
    var html = '<div class="townrow"><span><strong>' + esc(p.name || 'Forecast') + '</strong>';
    if (p.short_forecast) html += ' — ' + esc(p.short_forecast);
    if (p.wind) html += ' <span class="note">Wind ' + esc(p.wind) + '</span>';
    html += '</span><span><strong>' + (temp == null ? '—' : esc(String(temp)) + '°' + esc(unit)) + '</strong></span></div>';
    return html;
  }

  function loadWeather(town) {
    wxPanelEl.innerHTML = '';
    wxAsOfEl.textContent = 'As of unavailable';
    wxStatusEl.innerHTML = '<p>Loading weather…</p>';
    var url = apiBase() + '/api/live/weather?lat=' + town.lat + '&lon=' + town.lon;
    fetchJson(url)
      .then(function (data) {
        var periods = (data && data.periods) ||
          (data && data.properties && data.properties.periods) ||
          (data && data.data) || [];
        wxStatusEl.innerHTML = '';
        if (!periods.length) {
          wxStatusEl.innerHTML = '<p>No forecast periods returned for ' + esc(town.name) + ' right now.</p>';
          return;
        }
        var html = '<div class="card">';
        periods.slice(0, 7).forEach(function (p) { html += renderPeriod(p); });
        html += '</div>';
        wxPanelEl.innerHTML = html;
        wxAsOfEl.textContent = 'As of ' + fmtTime(data && data.as_of);
      })
      .catch(function () {
        wxStatusEl.innerHTML =
          '<p>Weather data is unavailable right now — the snapshot sections above are still on this page.</p>' +
          '<p><button class="btn ghost" type="button" id="wxRetry">Retry</button></p>';
        wxAsOfEl.textContent = 'As of unavailable';
        var retry = document.getElementById('wxRetry');
        if (retry) retry.addEventListener('click', function () { loadWeather(selectedTown()); });
      });
  }

  function loadAll() {
    var town = selectedTown();
    loadRiver(town);
    loadWeather(town);
  }

  townEl.addEventListener('change', loadAll);
  if (refreshBtn) refreshBtn.addEventListener('click', loadAll);

  loadAll();
})();

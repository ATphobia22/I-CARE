/* iCARE — Community Directory (live from the iCARE database).
 *
 * API contract (backend builds this in parallel — wiring verified against
 * the contract, live end-to-end check pending backend):
 *
 *   GET /api/directories?q=&county=&town=&category=&verified_only=1&limit=24&offset=0
 *   -> { "items": [ { "id", "name", "category", "subcategory", "town",
 *                     "county", "address", "phone", "website",
 *                     "source_url", "verified": true|false } ],
 *        "total": <number>, "limit": 24, "offset": 0,
 *        "facets": { "towns": [...], "categories": [...] } }   (facets optional)
 *
 * The client never invents a row: every card rendered here came from the
 * API response. Filters only narrow what the API returns. On any API
 * failure the November 2026 snapshot sections above keep working — this
 * section shows its own error state and a Retry button.
 */
(function () {
  'use strict';

  var LIMIT = 24;

  var searchEl = document.getElementById('dirSearch');
  var countyEl = document.getElementById('dirCounty');
  var townEl = document.getElementById('dirTown');
  var categoryEl = document.getElementById('dirCategory');
  var verifiedEl = document.getElementById('dirVerified');
  var countEl = document.getElementById('dirCount');
  var statusEl = document.getElementById('dirStatus');
  var gridEl = document.getElementById('dirGrid');
  var moreBtn = document.getElementById('dirMore');

  if (!gridEl || !countEl || !statusEl) return; // Section not on this page.

  var state = { q: '', county: '', town: '', category: '', verifiedOnly: false };
  var offset = 0;
  var total = 0;
  var loading = false;
  var searchTimer = null;
  var seenTowns = {};
  var seenCategories = {};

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

  function buildUrl() {
    var params = new URLSearchParams();
    if (state.q) params.set('q', state.q);
    if (state.county) params.set('county', state.county);
    if (state.town) params.set('town', state.town);
    if (state.category) params.set('category', state.category);
    if (state.verifiedOnly) params.set('verified_only', '1');
    params.set('limit', String(LIMIT));
    params.set('offset', String(offset));
    return apiBase() + '/api/directories?' + params.toString();
  }

  function telHref(phone) {
    // Keep a leading + and digits only, so the link dials what was printed.
    var cleaned = String(phone).replace(/[^+0-9]/g, '');
    return 'tel:' + cleaned;
  }

  function webHref(url) {
    var u = String(url).trim();
    if (!/^https?:\/\//i.test(u)) u = 'https://' + u;
    return u;
  }

  function renderCard(item) {
    var verified = item.verified === true;
    var badge = verified
      ? '<span class="badge ok">VERIFIED</span>'
      : '<span class="badge gap">UNVERIFIED — confirm before acting</span>';
    var cat = [item.category, item.subcategory].filter(Boolean).join(' · ');
    var place = [item.town, item.county ? item.county + ' County' : ''].filter(Boolean).join(', ');
    var html = '<article class="card dir-card"><h3>' + esc(item.name) + ' ' + badge + '</h3>';
    if (cat) html += '<p>' + esc(cat) + '</p>';
    if (place) html += '<p><strong>' + esc(place) + '</strong></p>';
    if (item.address) html += '<p>' + esc(item.address) + '</p>';
    var links = [];
    if (item.phone) links.push('<a href="' + esc(telHref(item.phone)) + '">' + esc(item.phone) + '</a>');
    if (item.website) links.push('<a href="' + esc(webHref(item.website)) + '" target="_blank" rel="noopener">Website</a>');
    if (item.source_url) links.push('<a href="' + esc(item.source_url) + '" target="_blank" rel="noopener">Source</a>');
    if (links.length) html += '<p>' + links.join(' · ') + '</p>';
    html += '</article>';
    return html;
  }

  function setCount() {
    var shown = gridEl.children.length;
    if (total > 0) {
      countEl.textContent = 'Showing ' + shown + ' of ' + total + ' organizations.';
    } else if (shown > 0) {
      countEl.textContent = 'Showing ' + shown + ' organizations.';
    } else {
      countEl.textContent = '';
    }
  }

  function showError() {
    gridEl.innerHTML = '';
    countEl.textContent = '';
    moreBtn.classList.add('hidden');
    statusEl.innerHTML =
      '<p>The directory service is unavailable right now — the 61 beacons above are still on this page.</p>' +
      '<p><button class="btn ghost" type="button" id="dirRetry">Retry</button></p>';
    var retry = document.getElementById('dirRetry');
    if (retry) retry.addEventListener('click', function () { load(true); });
  }

  function rememberFacets(items) {
    items.forEach(function (item) {
      if (item.town) seenTowns[item.town] = true;
      if (item.category) seenCategories[item.category] = true;
    });
  }

  function fillSelect(selectEl, values, keepValue) {
    var current = keepValue || '';
    var html = '<option value="">' + (selectEl === townEl ? 'All towns' : 'All categories') + '</option>';
    values.forEach(function (v) {
      html += '<option value="' + esc(v) + '"' + (v === current ? ' selected' : '') + '>' + esc(v) + '</option>';
    });
    selectEl.innerHTML = html;
  }

  function applyFacets(facets) {
    var towns = (facets && facets.towns && facets.towns.length)
      ? facets.towns
      : Object.keys(seenTowns).sort();
    var cats = (facets && facets.categories && facets.categories.length)
      ? facets.categories
      : Object.keys(seenCategories).sort();
    if (towns.length) fillSelect(townEl, towns, state.town);
    if (cats.length) fillSelect(categoryEl, cats, state.category);
  }

  function load(reset) {
    if (loading) return;
    loading = true;
    if (reset) {
      offset = 0;
      total = 0;
      gridEl.innerHTML = '';
      countEl.textContent = '';
      moreBtn.classList.add('hidden');
    }
    statusEl.innerHTML = '<p>Loading organizations…</p>';
    fetch(buildUrl(), { headers: { 'Accept': 'application/json' } })
      .then(function (resp) {
        if (!resp.ok) throw new Error('HTTP ' + resp.status);
        return resp.json();
      })
      .then(function (data) {
        loading = false;
        statusEl.innerHTML = '';
        var items = (data && (data.items || data.data || data.results)) || [];
        total = (data && typeof data.total === 'number') ? data.total : items.length;
        rememberFacets(items);
        applyFacets(data && data.facets);
        if (reset && items.length === 0) {
          statusEl.innerHTML = '<p>No organizations match — try a shorter word or clear the filters.</p>';
        }
        items.forEach(function (item) {
          gridEl.insertAdjacentHTML('beforeend', renderCard(item));
        });
        offset += items.length;
        setCount();
        if (offset < total) {
          moreBtn.classList.remove('hidden');
        } else {
          moreBtn.classList.add('hidden');
        }
      })
      .catch(function () {
        loading = false;
        showError();
      });
  }

  function readFilters() {
    state.q = searchEl.value.trim();
    state.county = countyEl.value;
    state.town = townEl.value;
    state.category = categoryEl.value;
    state.verifiedOnly = verifiedEl.checked;
  }

  searchEl.addEventListener('input', function () {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(function () { readFilters(); load(true); }, 300);
  });
  [countyEl, townEl, categoryEl].forEach(function (el) {
    el.addEventListener('change', function () { readFilters(); load(true); });
  });
  verifiedEl.addEventListener('change', function () { readFilters(); load(true); });
  moreBtn.addEventListener('click', function () { load(false); });

  load(true);
})();

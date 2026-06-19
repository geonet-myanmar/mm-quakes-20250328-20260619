"""
Build a self-contained interactive dashboard (single HTML file) that overlays
USGS earthquake events on the Myanmar tectonic lineaments.

The two GeoJSON files are embedded into the HTML so the dashboard works offline
by simply double-clicking it in a browser.
"""

import json

TECTONIC_FILE = "Myanmar_Tectonic_Map_2011.geojson"
EARTHQUAKE_FILE = "myanmar_earthquakes_usgs.geojson"
OUTPUT_HTML = "myanmar_earthquake_dashboard.html"


def load(name):
    with open(name, encoding="utf-8") as fh:
        return json.load(fh)


def main():
    tectonic = load(TECTONIC_FILE)
    quakes = load(EARTHQUAKE_FILE)

    # Pre-compute summary stats for the header panel.
    feats = quakes.get("features", [])
    mags = [f["properties"]["mag"] for f in feats
            if f.get("properties", {}).get("mag") is not None]
    summary = {
        "count": len(feats),
        "maxMag": max(mags) if mags else None,
        "minMag": min(mags) if mags else None,
    }

    tectonic_json = json.dumps(tectonic)
    quakes_json = json.dumps(quakes)
    summary_json = json.dumps(summary)

    html = HTML_TEMPLATE
    html = html.replace("__TECTONIC_JSON__", tectonic_json)
    html = html.replace("__EARTHQUAKES_JSON__", quakes_json)
    html = html.replace("__SUMMARY_JSON__", summary_json)

    with open(OUTPUT_HTML, "w", encoding="utf-8") as fh:
        fh.write(html)

    print(f"Wrote {OUTPUT_HTML}")
    print(f"  earthquakes embedded: {summary['count']}")
    print(f"  tectonic features   : {len(tectonic['features'])}")


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Myanmar Earthquake Dashboard (USGS, 28 Mar 2025 - present)</title>

<!-- Leaflet CSS -->
<link rel="stylesheet"
      href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"
      integrity="sha256-p4NxAoJBhIIN+hmNHrzRCf9tD/miZyoHS5obTRR9BMY="
      crossorigin="">

<style>
  html, body { height: 100%; margin: 0; }
  body {
    font-family: "Segoe UI", Roboto, system-ui, Arial, sans-serif;
    background: #0f1720;
    color: #e8edf2;
  }
  #app { display: flex; flex-direction: column; height: 100vh; }

  header {
    background: linear-gradient(90deg, #0b1f33 0%, #16314f 100%);
    padding: 12px 18px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.5);
    z-index: 1000;
  }
  header h1 {
    margin: 0; font-size: 19px; font-weight: 600;
    letter-spacing: .3px;
  }
  header .sub {
    font-size: 12px; color: #9fb2c8; margin-top: 3px;
  }
  header .badges { margin-top: 8px; display: flex; gap: 8px; flex-wrap: wrap; }
  .badge {
    background: rgba(255,255,255,0.07);
    border: 1px solid rgba(255,255,255,0.12);
    border-radius: 14px;
    padding: 3px 12px; font-size: 12px;
  }
  .badge b { color: #ffcf6b; }

  .layout { flex: 1; display: flex; min-height: 0; }

  /* ---- Map ---- */
  #map { flex: 1; height: 100%; background: #0b1622; }

  /* ---- Side panel ---- */
  #panel {
    width: 320px; min-width: 320px;
    background: #13212f;
    border-left: 1px solid #233648;
    display: flex; flex-direction: column;
    overflow: hidden;
  }
  .panel-section { padding: 14px 16px; border-bottom: 1px solid #233648; }
  .panel-section h2 {
    margin: 0 0 10px 0; font-size: 13px;
    text-transform: uppercase; letter-spacing: 1px; color: #8aa3bd;
  }

  .stat-grid {
    display: grid; grid-template-columns: 1fr 1fr; gap: 8px;
  }
  .stat {
    background: #1b2c3e; border-radius: 8px; padding: 9px 11px;
  }
  .stat .label { font-size: 11px; color: #8aa3bd; }
  .stat .value { font-size: 19px; font-weight: 600; color: #ffcf6b; margin-top: 2px; }

  .filters label { display:block; font-size: 12px; color: #9fb2c8; margin: 8px 0 3px; }
  .filters input[type=range] { width: 100%; accent-color: #ffcf6b; }
  .filters .row-val { font-size: 12px; color: #e8edf2; }
  .filters select, .filters input[type=text] {
    width: 100%; background:#0f1c2b; color:#e8edf2;
    border:1px solid #2c4257; border-radius:6px; padding:6px 8px; font-size:13px;
  }

  .layer-toggles label {
    display:flex; align-items:center; gap:8px;
    font-size:13px; cursor:pointer; padding:5px 0;
  }
  .layer-toggles input { accent-color: #ffcf6b; }
  .swatch {
    width:18px; height:10px; border-radius:2px; display:inline-block;
    border: 1px solid rgba(255,255,255,0.25);
  }

  .legend-list { display:flex; flex-direction:column; gap:6px; font-size:12px; }
  .legend-list .row { display:flex; align-items:center; gap:8px; }
  .legend-list .dot {
    border-radius:50%; flex:0 0 auto;
    box-shadow: 0 0 6px currentColor;
  }

  #eventList { overflow-y:auto; flex:1; }
  #eventList .item {
    padding: 9px 16px; border-bottom: 1px solid #1d2c3c; cursor: pointer;
    display:flex; justify-content:space-between; gap:8px; align-items:center;
  }
  #eventList .item:hover { background: #1c2f43; }
  #eventList .item .mag {
    font-weight:700; min-width:42px; text-align:center;
    border-radius:4px; padding:2px 6px; font-size:13px;
  }
  #eventList .item .meta { flex:1; min-width:0; }
  #eventList .item .meta .place {
    font-size:12px; white-space:nowrap; overflow:hidden;
    text-overflow:ellipsis; color:#cfdcea;
  }
  #eventList .item .meta .when { font-size:11px; color:#7e94ad; }

  /* ---- Popup ---- */
  .leaflet-popup-content-wrapper {
    background:#13212f; color:#e8edf2;
    border:1px solid #2c4257; border-radius:8px;
  }
  .leaflet-popup-tip { background:#13212f; }
  .pop h3 { margin:0 0 6px; font-size:14px; }
  .pop .k { color:#8aa3bd; display:inline-block; min-width:96px; font-size:12px; }
  .pop .v { font-size:12px; }
  .pop a { color:#6fb3ff; }
  .pop .sev { display:inline-block; padding:2px 8px; border-radius:10px;
              font-size:11px; font-weight:700; }

  .leaflet-container a.leaflet-popup-close-button { color:#9fb2c8; }

  /* Tectonic popup */
  .tpop { font-size:12px; }
  .tpop .k { color:#8aa3bd; }

  .footer-note { font-size:11px; color:#6b819a; padding:0 16px 12px; }
</style>
</head>
<body>
<div id="app">
  <header>
    <h1>Myanmar Earthquake Dashboard</h1>
    <div class="sub">
      USGS Search Earthquake Catalog &middot; 28 Mar 2025 &ndash; 19 Jun 2026
      &middot; overlaid on Myanmar Tectonic Map (2011) lineaments
    </div>
    <div class="badges">
      <span class="badge">Events: <b id="bCount">&hellip;</b></span>
      <span class="badge">Max magnitude: <b id="bMax">&hellip;</b></span>
      <span class="badge">Source: <b>USGS FDSNws</b></span>
    </div>
  </header>

  <div class="layout">
    <div id="map"></div>

    <div id="panel">
      <div class="panel-section">
        <h2>Summary</h2>
        <div class="stat-grid">
          <div class="stat"><div class="label">Earthquakes</div>
            <div class="value" id="sCount">0</div></div>
          <div class="stat"><div class="label">Largest</div>
            <div class="value" id="sMax">M-</div></div>
          <div class="stat"><div class="label">Min mag shown</div>
            <div class="value" id="sMin">-</div></div>
          <div class="stat"><div class="label">Tectonic lines</div>
            <div class="value" id="sLines">0</div></div>
        </div>
      </div>

      <div class="panel-section filters">
        <h2>Filters</h2>
        <label>Minimum magnitude: <span class="row-val" id="magVal">3.0</span></label>
        <input type="range" id="magFilter" min="2.5" max="7.7" step="0.1" value="3.0">

        <label>Search location / place</label>
        <input type="text" id="placeFilter" placeholder="e.g. Mandalay, Sagaing...">

        <label>Date from</label>
        <input type="date" id="dateFrom">
        <label>Date to</label>
        <input type="date" id="dateTo">
      </div>

      <div class="panel-section layer-toggles">
        <h2>Layers</h2>
        <label><input type="checkbox" id="tglTectonic" checked>
          <span class="swatch" style="background:#e08a3c"></span>
          Tectonic lineaments (single style)</label>
        <label><input type="checkbox" id="tglQuakes" checked>
          <span class="swatch" style="background:#ff5a3c"></span>
          Earthquake events</label>
        <label><input type="checkbox" id="tglLabels" checked>
          Magnitude labels</label>
      </div>

      <div class="panel-section">
        <h2>Magnitude legend</h2>
        <div class="legend-list" id="legendList"></div>
      </div>

      <div class="panel-section" style="padding-bottom:6px">
        <h2>Events <span id="shownCount" style="color:#ffcf6b;font-weight:600"></span></h2>
      </div>
      <div id="eventList"></div>

      <div class="footer-note">
        Earthquake data: USGS Earthquake Hazards Program.<br>
        Tectonic basemap: Myanmar Tectonic Map (2011).<br>
        For demonstration / educational purposes.
      </div>
    </div>
  </div>
</div>

<!-- Leaflet JS -->
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"
        integrity="sha256-20nQCchB9co0qIjJZRGuk2/Z9VM+kNiyxNV1lvTlZBo="
        crossorigin=""></script>

<script>
// ---- Embedded data -------------------------------------------------------
const TECTONIC   = __TECTONIC_JSON__;
const EARTHQUAKE = __EARTHQUAKES_JSON__;
const SUMMARY    = __SUMMARY_JSON__;

// ---- Magnitude classification (color + size) -----------------------------
// Only used for earthquake symbolization. Tectonic lines use ONE style.
function magColor(m) {
  if (m == null) return "#9aa7b5";
  if (m >= 7.0) return "#7b2cbf";  // great
  if (m >= 6.0) return "#d00000";  // strong
  if (m >= 5.0) return "#ff5a3c";  // moderate
  if (m >= 4.0) return "#ff9e3c";  // light
  return "#ffd84d";                // minor
}
function magRadius(m) {
  if (m == null) m = 3;
  // non-linear scaling so big events dominate visually
  return Math.max(4, Math.pow(Math.max(m,2.5), 1.55) * 1.3);
}
function magSeverity(m){
  if (m == null) return ["n/a","#9aa7b5"];
  if (m >= 7.0) return ["GREAT","#7b2cbf"];
  if (m >= 6.0) return ["STRONG","#d00000"];
  if (m >= 5.0) return ["MODERATE","#ff5a3c"];
  if (m >= 4.0) return ["LIGHT","#ff9e3c"];
  return ["MINOR","#ffd84d"];
}

// ---- Map setup -----------------------------------------------------------
const map = L.map("map", { zoomControl: true }).setView([20.5, 96.5], 6);

L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
  attribution: '&copy; OpenStreetMap &copy; CARTO',
  subdomains: "abcd", maxZoom: 19
}).addTo(map);

// ---- Tectonic background layer (SINGLE consistent style) -----------------
// Per instructions: not classified/symbolized into categories because the
// dataset is not fully labeled. One style for all lineaments.
const tectonicStyle = {
  color: "#e08a3c",     // single color for every lineament
  weight: 1.6,
  opacity: 0.85,
  lineJoin: "round"
};
const tectonicLayer = L.geoJSON(TECTONIC, {
  style: () => tectonicStyle,
  onEachFeature: (feature, lyr) => {
    const p = feature.properties || {};
    const rows = [
      ["ID", p.ID],
      ["CODE", p.CODE],
      ["NAME", p.NAME],
      ["SEGMENT", p.SEGMENT],
      ["TYPE_DESCR", p.TYPE_DESCR]
    ].map(([k,v]) => `<div><span class="k">${k}:</span> ${
      (v === null || v === undefined) ? '<i style="color:#6b819a">—</i>' : v
    }</div>`).join("");
    lyr.bindPopup(`<div class="tpop"><b>Tectonic lineament</b>${rows}</div>`,
      { maxWidth: 260 });
  }
}).addTo(map);

tectonicLayer.bringToBack();

// ---- Earthquake layer (dynamic, rebuilt on filter change) ----------------
const quakeLayer = L.layerGroup().addTo(map);
const labelLayer = L.layerGroup().addTo(map);

// Index of all earthquake features with parsed time
const ALL_EVENTS = EARTHQUAKE.features.map(f => {
  const p = f.properties || {};
  let dt = null;
  if (p.time) dt = new Date(p.time); // USGS time is epoch ms
  return { feature: f, props: p, dt };
});

// ---- Filters state -------------------------------------------------------
const state = {
  minMag: 3.0,
  place: "",
  from: null,
  to: null
};

function fmtDate(d) {
  if (!d) return "";
  return d.toISOString().slice(0,10); // YYYY-MM-DD
}
function fmtDateTime(d) {
  if (!d) return "—";
  return d.toISOString().replace("T"," ").slice(0,16) + " UTC";
}

// ---- Render earthquakes --------------------------------------------------
function applyFilters() {
  quakeLayer.clearLayers();
  labelLayer.clearLayers();

  const showLabels = document.getElementById("tglLabels").checked;
  const placeQ = state.place.trim().toLowerCase();

  const visible = [];

  ALL_EVENTS.forEach(ev => {
    const p = ev.props;
    const m = p.mag;
    if (m == null) return;
    if (m < state.minMag) return;
    if (placeQ && !(p.place || "").toLowerCase().includes(placeQ)) return;
    if (state.from && ev.dt && ev.dt < state.from) return;
    if (state.to && ev.dt && ev.dt > state.to) return;

    visible.push(ev);

    const coords = ev.feature.geometry.coordinates;
    const latlng = [coords[1], coords[0]];
    const col = magColor(m);
    const rad = magRadius(m);
    const sev = magSeverity(m);

    const marker = L.circleMarker(latlng, {
      radius: rad,
      fillColor: col,
      color: "#ffffff",
      weight: 1,
      opacity: 0.9,
      fillOpacity: 0.8
    });

    const depth = coords[2];
    const popup =
      `<div class="pop">
         <h3>${p.title || p.place || "Earthquake"}</h3>
         <div><span class="sev" style="background:${sev[1]}">${sev[0]}</span>
              <span class="k">&nbsp;Magnitude</span>
              <span class="v"><b>M ${m != null ? m.toFixed(1) : "?"}</b>
              (${p.magType || "?"})</span></div>
         <div style="margin-top:6px"></div>
         <div><span class="k">Date / time</span><span class="v">${fmtDateTime(ev.dt)}</span></div>
         <div><span class="k">Depth</span><span class="v">${depth != null ? depth.toFixed(1)+" km" : "—"}</span></div>
         <div><span class="k">Location</span><span class="v">${p.place || "—"}</span></div>
         <div><span class="k">Coordinates</span><span class="v">${coords[1].toFixed(3)}, ${coords[0].toFixed(3)}</span></div>
         <div><span class="k">Tsunami</span><span class="v">${p.tsunami ? "⚠ Yes" : "No"}</span></div>
         <div><span class="k">Significance</span><span class="v">${p.sig ?? "—"}</span></div>
         ${p.url ? `<div style="margin-top:6px"><a href="${p.url}" target="_blank">USGS event page →</a></div>` : ""}
       </div>`;
    marker.bindPopup(popup, { maxWidth: 300 });
    marker.addTo(quakeLayer);

    if (showLabels && m >= 5.0) {
      const lbl = L.marker(latlng, {
        icon: L.divIcon({
          className: "mag-label",
          html: `<div style="transform:translate(8px,-8px);font-size:10px;
                 font-weight:700;color:#fff;background:rgba(0,0,0,.55);
                 padding:1px 4px;border-radius:3px;white-space:nowrap;
                 border:1px solid ${col}">M${m.toFixed(1)}</div>`,
          iconSize: [0,0]
        }),
        interactive: false
      });
      lbl.addTo(labelLayer);
    }
  });

  // Sort event list newest first
  visible.sort((a,b) => (b.dt||0) - (a.dt||0));
  renderList(visible);
  document.getElementById("shownCount").textContent =
    `(${visible.length} shown)`;
}

// ---- Event list in side panel -------------------------------------------
function renderList(events) {
  const list = document.getElementById("eventList");
  if (!events.length) {
    list.innerHTML =
      `<div style="padding:16px;color:#7e94ad;font-size:13px">
         No events match the current filters.</div>`;
    return;
  }
  list.innerHTML = events.map((ev, i) => {
    const m = ev.props.mag;
    const col = magColor(m);
    const sev = magSeverity(m);
    return `
      <div class="item" data-idx="${i}">
        <span class="mag" style="background:${col};color:#0f1720">M${m.toFixed(1)}</span>
        <div class="meta">
          <div class="place">${ev.props.place || "—"}</div>
          <div class="when">${fmtDateTime(ev.dt)}</div>
        </div>
      </div>`;
  }).join("");

  // wire up click -> fly to event
  list.querySelectorAll(".item").forEach((el, i) => {
    el.addEventListener("click", () => {
      const ev = events[i];
      const c = ev.feature.geometry.coordinates;
      map.flyTo([c[1], c[0]], Math.max(map.getZoom(), 7), { duration: .8 });
      // open the matching circle marker popup after flying
      setTimeout(() => {
        quakeLayer.eachLayer(ml => {
          const ll = ml.getLatLng();
          if (Math.abs(ll.lat - c[1]) < 1e-6 && Math.abs(ll.lng - c[0]) < 1e-6) {
            ml.openPopup();
          }
        });
      }, 850);
    });
  });
}

// ---- Header summary + legend --------------------------------------------
function fillSummary() {
  document.getElementById("bCount").textContent = SUMMARY.count;
  document.getElementById("sCount").textContent = SUMMARY.count;
  document.getElementById("bMax").textContent = SUMMARY.maxMag != null ? "M" + SUMMARY.maxMag.toFixed(1) : "—";
  document.getElementById("sMax").textContent  = SUMMARY.maxMag != null ? "M" + SUMMARY.maxMag.toFixed(1) : "—";
  document.getElementById("sMin").textContent  = SUMMARY.minMag != null ? SUMMARY.minMag.toFixed(1) : "—";
  document.getElementById("sLines").textContent = TECTONIC.features.length;
}
function buildLegend() {
  const items = [
    [7.5, "≥ 7.0  Great"],
    [6.5, "6.0 – 6.9  Strong"],
    [5.5, "5.0 – 5.9  Moderate"],
    [4.5, "4.0 – 4.9  Light"],
    [3.5, "< 4.0  Minor"]
  ];
  document.getElementById("legendList").innerHTML = items.map(([m, label]) => {
    const col = magColor(m);
    const size = Math.max(8, magRadius(m));
    return `<div class="row">
      <span class="dot" style="width:${size}px;height:${size}px;
            background:${col};color:${col}"></span>
      <span>${label}</span>
    </div>`;
  }).join("");
}

// ---- Wire up controls ----------------------------------------------------
document.getElementById("magFilter").addEventListener("input", e => {
  state.minMag = parseFloat(e.target.value);
  document.getElementById("magVal").textContent = state.minMag.toFixed(1);
  applyFilters();
});
document.getElementById("placeFilter").addEventListener("input", e => {
  state.place = e.target.value;
  applyFilters();
});
document.getElementById("dateFrom").addEventListener("change", e => {
  state.from = e.target.value ? new Date(e.target.value + "T00:00:00Z") : null;
  applyFilters();
});
document.getElementById("dateTo").addEventListener("change", e => {
  state.to = e.target.value ? new Date(e.target.value + "T23:59:59Z") : null;
  applyFilters();
});
document.getElementById("tglTectonic").addEventListener("change", e => {
  if (e.target.checked) {
    tectonicLayer.addTo(map);
    tectonicLayer.bringToBack(); // keep earthquakes above the tectonic basemap
  } else {
    map.removeLayer(tectonicLayer);
  }
});
document.getElementById("tglQuakes").addEventListener("change", e => {
  e.target.checked ? quakeLayer.addTo(map) : map.removeLayer(quakeLayer);
});
document.getElementById("tglLabels").addEventListener("change", applyFilters);

// Fit bounds to the tectonic extent + all events
const allBounds = L.latLngBounds([]);
TECTONIC.features.forEach(f => {
  const g = f.geometry;
  if (g.type === "LineString")
    g.coordinates.forEach(c => allBounds.extend([c[1], c[0]]));
  else if (g.type === "MultiLineString")
    g.coordinates.forEach(line => line.forEach(c => allBounds.extend([c[1], c[0]])));
});
ALL_EVENTS.forEach(ev => {
  const c = ev.feature.geometry.coordinates;
  allBounds.extend([c[1], c[0]]);
});
map.fitBounds(allBounds.pad(0.05));

fillSummary();
buildLegend();
applyFilters();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()

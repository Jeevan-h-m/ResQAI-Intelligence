/* ==========================================================================
   ResQAI - Leaflet + OpenStreetMap GIS Operations Workspace
   Earthquake markers, GIS planning (routes / allocations / unmet demand),
   incident panel, and responsive navigation for map.html.
   ========================================================================== */

let mapInstance = null;
let mapMarkerDict = {};
let earthquakeLayer = null;

/* ---------- Shared state ---------- */
const DEFAULT_MAP_VIEW = { center: [20.5937, 78.9629], zoom: 5 };
const STREET_TILE_URL = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png';
const SATELLITE_TILE_URL =
  'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}';
const OSM_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors';
const SAT_ATTRIBUTION = 'Imagery &copy; Esri';

let allEarthquakes = [];       // latest data from the backend
let earthquakeById = new Map(); // O(1) lookup by source_event_id
let baseLayer = null;          // current Leaflet tile layer
let satelliteEnabled = false;  // street <-> satellite toggle state
let mapSelectedEventId = null;    // incident highlighted in the panel
let mapResizeObserver = null;
let mapResizeHandler = null;
let mapInvalidateRafId = null;
let mapInitTimeoutId = null;
let magFilterRafId = null;
let clockFallbackTimerId = null;
let clockFallbackIntervalId = null;
let lastRenderedFeedKey = null;

function setEarthquakesData(earthquakes) {
  allEarthquakes = Array.isArray(earthquakes) ? earthquakes : [];
  earthquakeById = new Map();
  for (const eq of allEarthquakes) {
    if (eq && eq.source_event_id !== undefined && eq.source_event_id !== null) {
      earthquakeById.set(String(eq.source_event_id), eq);
    }
  }
}

function scheduleMapInvalidateSize() {
  if (!mapInstance || document.hidden || mapInvalidateRafId !== null) return;
  mapInvalidateRafId = requestAnimationFrame(() => {
    mapInvalidateRafId = null;
    if (mapInstance && !document.hidden) {
      mapInstance.invalidateSize();
    }
  });
}

function cleanupMapResources() {
  if (mapResizeObserver) {
    mapResizeObserver.disconnect();
    mapResizeObserver = null;
  }
  if (mapResizeHandler) {
    window.removeEventListener('resize', mapResizeHandler);
    mapResizeHandler = null;
  }
  if (mapInvalidateRafId !== null) {
    cancelAnimationFrame(mapInvalidateRafId);
    mapInvalidateRafId = null;
  }
  if (mapInitTimeoutId !== null) {
    clearTimeout(mapInitTimeoutId);
    mapInitTimeoutId = null;
  }
  if (magFilterRafId !== null) {
    cancelAnimationFrame(magFilterRafId);
    magFilterRafId = null;
  }
  if (clockFallbackTimerId !== null) {
    clearTimeout(clockFallbackTimerId);
    clockFallbackTimerId = null;
  }
  if (clockFallbackIntervalId !== null) {
    clearInterval(clockFallbackIntervalId);
    clockFallbackIntervalId = null;
  }
}

/* ---------- Small helpers (safe even if utils.js / app.js are unavailable) ---------- */
function safeText(value) {
  const text = String(value ?? '');
  if (typeof escapeHTML === 'function') return escapeHTML(text);
  return text.replace(/[&<>"']/g, ch => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]
  ));
}

function relativeTime(value) {
  try {
    if (typeof timeAgo === 'function') return timeAgo(value);
  } catch (e) { /* fall through */ }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'time unknown' : date.toUTCString();
}

function absoluteTime(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return 'Unknown';
  return date.toISOString().replace('T', ' ').replace(/\.\d+Z$/, ' UTC');
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function notify(message, type = 'info') {
  try {
    if (typeof Toast !== 'undefined' && Toast && typeof Toast.show === 'function') {
      Toast.show(message, type);
      return;
    }
  } catch (e) { /* use fallback below */ }

  let stack = document.querySelector('.resqai-toast-stack');
  if (!stack) {
    stack = el('div', 'resqai-toast-stack');
    stack.setAttribute('aria-live', 'polite');
    document.body.appendChild(stack);
  }
  const toast = el('div', `resqai-toast ${type}`, message);
  stack.appendChild(toast);
  setTimeout(() => toast.remove(), 4000);
}

function magnitudeInfo(rawMagnitude) {
  const mag = parseFloat(rawMagnitude) || 0;
  // Symbols with clear meanings (unchanged thresholds).
  if (mag < 4.0) return { mag, cls: 'marker-success', sev: 'sev-success', icon: 'fa-shield-halved', color: '#16A34A', label: 'Minor' };
  if (mag < 5.0) return { mag, cls: 'marker-info', sev: 'sev-info', icon: 'fa-water', color: '#2563EB', label: 'Light' };
  if (mag < 6.0) return { mag, cls: 'marker-warning', sev: 'sev-warning', icon: 'fa-triangle-exclamation', color: '#D97706', label: 'Moderate' };
  return { mag, cls: 'marker-critical', sev: 'sev-critical', icon: 'fa-fire-flame-curved', color: '#DC2626', label: 'Major' };
}

function hasValidCoordinates(eq) {
  return (
    eq.latitude !== null && eq.latitude !== '' &&
    eq.longitude !== null && eq.longitude !== '' &&
    Number.isFinite(Number(eq.latitude)) &&
    Number.isFinite(Number(eq.longitude))
  );
}

function isMobileLayout() {
  return window.matchMedia('(max-width: 900px)').matches;
}

/* ==========================================================================
   Map construction
   ========================================================================== */

function makeStreetLayer() {
  return L.tileLayer(STREET_TILE_URL, {
    maxZoom: 19,
    subdomains: ['a', 'b', 'c'],
    className: 'resqai-tiles-street',   // CSS tints these tiles dark
    attribution: OSM_ATTRIBUTION
  });
}

function makeSatelliteLayer() {
  return L.tileLayer(SATELLITE_TILE_URL, { maxZoom: 19, attribution: SAT_ATTRIBUTION });
}

function initMapComponent(containerId, earthquakes = []) {
  const container = document.getElementById(containerId);
  if (!container || typeof L === 'undefined') return null;

  if (mapInstance) {
    try {
      mapInstance.remove();
    } catch (e) { }
    mapInstance = null;
  }

  // Default centered over India (Uttarkashi, Uttarakhand, India: Lat 30.726, Lon 78.443)
  let centerLat = DEFAULT_MAP_VIEW.center[0];
  let centerLng = DEFAULT_MAP_VIEW.center[1];
  let zoom = DEFAULT_MAP_VIEW.zoom;

  if (earthquakes.length > 0 && hasValidCoordinates(earthquakes[0])) {
    centerLat = Number(earthquakes[0].latitude);
    centerLng = Number(earthquakes[0].longitude);
    zoom = 6;
  }

  // Create Leaflet map instance filling its container.
  mapInstance = L.map(containerId, {
    zoomControl: false,
    attributionControl: false
  }).setView([centerLat, centerLng], zoom);

  window.permanentMap = mapInstance;

  // OpenStreetMap standard tiles (free). Attribution is shown, as the OSM licence requires.
  satelliteEnabled = false;
  baseLayer = makeStreetLayer().addTo(mapInstance);

  L.control.attribution({ prefix: false, position: 'bottomright' }).addTo(mapInstance);

  // Zoom control inside map bottom-left
  L.control.zoom({ position: 'bottomleft' }).addTo(mapInstance);

  earthquakeLayer = L.layerGroup().addTo(mapInstance);
  window.earthquakeLayer = earthquakeLayer;

  renderEarthquakeSymbolMarkers(earthquakes);

  // On small maps the legend would cover too much of the canvas, so start it collapsed.
  // Read layout width before scheduling resize invalidation to avoid forced reflow.
  const containerWidth = container.clientWidth;
  const legend = document.querySelector('.map-legend');
  if (legend) legend.open = containerWidth >= 700;

  // Keep the canvas correct when the container changes size
  // (window resize, sidebar drawer, panel reflow, orientation change).
  if (mapResizeObserver) mapResizeObserver.disconnect();
  if (typeof ResizeObserver !== 'undefined') {
    mapResizeObserver = new ResizeObserver(() => {
      scheduleMapInvalidateSize();
    });
    mapResizeObserver.observe(container);
  }

  if (mapInitTimeoutId !== null) clearTimeout(mapInitTimeoutId);
  mapInitTimeoutId = setTimeout(() => {
    mapInitTimeoutId = null;
    scheduleMapInvalidateSize();
  }, 200);

  return mapInstance;
}

function setBasemap(useSatellite) {
  if (!mapInstance) return;
  if (baseLayer) mapInstance.removeLayer(baseLayer);

  satelliteEnabled = Boolean(useSatellite);
  baseLayer = (satelliteEnabled ? makeSatelliteLayer() : makeStreetLayer()).addTo(mapInstance);
  baseLayer.bringToBack();

  const toggle = document.getElementById('map-layer-toggle');
  if (toggle) {
    toggle.innerHTML = satelliteEnabled
      ? '<i class="fa-solid fa-map"></i> Street tiles'
      : '<i class="fa-solid fa-satellite"></i> Satellite tiles';
  }
}

/* ==========================================================================
   GIS routes on the map
   ========================================================================== */

function drawGISRoutes(plan, twinState) {
    const map = mapInstance;

    if (!map) {
        console.error("Leaflet map instance not initialized.");
        return;
    }

    const routes = plan?.routes_checked || {};
    const mappedLocations = plan?.mapped_locations || [];
    const originalLocations = twinState?.locations || [];

    // Remove previous GIS overlays.
    if (window.resqaiGISRouteLayer) {
        window.resqaiGISRouteLayer.remove();
    }

    window.resqaiRouteLines = {};

    const routeLayer = L.layerGroup();

    // OSM location coordinates.
    const locationCoordinates = new Map();

    mappedLocations.forEach(location => {
        locationCoordinates.set(
            location.location_id,
            [
                Number(location.latitude),
                Number(location.longitude)
            ]
        );
    });

    // Fallback for the existing simulated GIS planner.
    const simulatedNodes = twinState?.road_network?.nodes || [];

    const nodeCoordinates = new Map(
        simulatedNodes.map(node => [
            node.node_id,
            [
                Number(node.latitude),
                Number(node.longitude)
            ]
        ])
    );

    // Draw mapped origin and destination markers (deduplicated per locationId).
    const drawnEndpointIds = new Set();

    for (const [routeName, route] of Object.entries(routes)) {

        if (!route.found) continue;

        let coordinates = [];

        // Primary: Use coordinates returned by OSM planner.
        if (Array.isArray(route.coordinates) && route.coordinates.length >= 2) {

            coordinates = route.coordinates.map(point => [
                Number(point.latitude),
                Number(point.longitude)
            ]);

        } else if (Array.isArray(route.path)) {

            // Fallback: Use simulated road-node coordinates.
            coordinates = route.path
                .map(nodeId => nodeCoordinates.get(nodeId))
                .filter(Boolean);
        }

        // Validate geographic coordinates.
        coordinates = coordinates.filter(([lat, lng]) =>
            Number.isFinite(lat) &&
            Number.isFinite(lng) &&
            lat >= -90 && lat <= 90 &&
            lng >= -180 && lng <= 180
        );

        if (coordinates.length < 2) {
            console.warn("Insufficient route coordinates:", routeName);
            continue;
        }

        // Route outline.
        L.polyline(coordinates, {
            color: "#0b1220",
            weight: 9,
            opacity: 0.55,
            interactive: false
        }).addTo(routeLayer);

        // Main route.
        const line = L.polyline(coordinates, {
            color: "#2563eb",
            weight: 5,
            opacity: 0.9
        }).bindPopup(
            `<strong>OSM GIS Route</strong><br>` +
            `${safeText(routeName)}` +
            `<br>Travel time: ${Number(route.total_cost).toFixed(2)} min`
        ).addTo(routeLayer);

        window.resqaiRouteLines[routeName] = line;

        // Draw mapped origin and destination markers once per endpoint.
        const [startId, destinationId] = routeName.split("->");

        for (const locationId of [startId, destinationId]) {
            if (!locationId || drawnEndpointIds.has(locationId)) continue;

            let coord = locationCoordinates.get(locationId);

            // Fallback for simulated planner.
            if (!coord) {
                const location = originalLocations.find(
                    item => item.location_id === locationId
                );

                if (location) {
                    coord = nodeCoordinates.get(location.node_id);
                }
            }

            if (!coord) continue;
            drawnEndpointIds.add(locationId);

            L.circleMarker(coord, {
                radius: 7,
                color: "#ffffff",
                weight: 2,
                fillColor: locationId === startId ? "#16a34a" : "#dc2626",
                fillOpacity: 1
            }).bindPopup(
                `<strong>${safeText(locationId)}</strong>`
            ).addTo(routeLayer);
        }
    }

    routeLayer.addTo(map);

    window.resqaiGISRouteLayer = routeLayer;

    // Automatically zoom to calculated routes.
    const routePoints = [];

    for (const layer of routeLayer.getLayers()) {

        if (typeof layer.getLatLngs === "function") {

            const latLngs = layer.getLatLngs();

            latLngs.forEach(point => {
                if (
                    point &&
                    Number.isFinite(point.lat) &&
                    Number.isFinite(point.lng)
                ) {
                    routePoints.push(point);
                }
            });

        } else if (typeof layer.getLatLng === "function") {
            routePoints.push(layer.getLatLng());
        }
    }

    if (routePoints.length > 0) {
        map.fitBounds(L.latLngBounds(routePoints), {
            padding: [40, 40],
            maxZoom: 12
        });
    }
}

function focusRoute(routeName) {
  const line = window.resqaiRouteLines && window.resqaiRouteLines[routeName];
  if (!mapInstance || !line) {
    notify('No drawn path is available for this route.', 'info');
    return;
  }
  scrollMapIntoViewOnMobile();
  mapInstance.fitBounds(line.getBounds(), { padding: [50, 50], maxZoom: 12 });
  line.openPopup();
}

function scrollMapIntoViewOnMobile() {
  if (!isMobileLayout()) return;
  const stage = document.querySelector('.map-stage');
  if (stage) stage.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

/* ==========================================================================
   GIS planning results panel
   ========================================================================== */

function formatTravelCost(cost, unit = 'seconds') {
  const num = Number(cost);
  if (!Number.isFinite(num)) return '0.00 min';
  const minutes = unit === 'minutes' ? num : num / 60;
  return `${minutes.toFixed(2)} min`;
}

function clearGISPlanningResults(reasonMessage = 'Run GIS Planning to calculate routes for the selected event.') {
    if (window.resqaiGISRouteLayer) {
        window.resqaiGISRouteLayer.remove();
        window.resqaiGISRouteLayer = null;
    }
    window.resqaiRouteLines = {};
    window.resqaiGISPlan = null;

    const routesCount = document.getElementById("gis-routes-count");
    const allocationsCount = document.getElementById("gis-allocations-count");
    const unmetCount = document.getElementById("gis-unmet-count");
    if (routesCount) routesCount.textContent = "0";
    if (allocationsCount) allocationsCount.textContent = "0";
    if (unmetCount) unmetCount.textContent = "0";

    const routesList = document.getElementById("gis-routes-list");
    const allocationsList = document.getElementById("gis-allocations-list");
    const unmetList = document.getElementById("gis-unmet-list");
    const provenanceEl = document.getElementById("gis-provenance-banner");

    if (routesList) routesList.replaceChildren(el('p', '', reasonMessage));
    if (allocationsList) allocationsList.replaceChildren(el('p', '', reasonMessage));
    if (unmetList) unmetList.replaceChildren(el('p', '', reasonMessage));
    if (provenanceEl) {
        provenanceEl.innerHTML = `<strong>Data Provenance:</strong> <span>${safeText(reasonMessage)}</span>`;
    }
    document.querySelector('.gis-card-unmet')?.classList.remove('is-alert');
    document.querySelector('.gis-card-allocs')?.classList.remove('is-ok');
}

function renderGISPlanningResults(plan) {
    const routes = plan?.routes_checked || {};
    const allocation = plan?.allocation || {};
    const assignments = allocation.allocations || [];
    const unmetDemands = allocation.unmet_demands || [];
    const travelCostUnit = plan?.travel_cost_unit || 'seconds';

    const routesCount = document.getElementById("gis-routes-count");
    const allocationsCount = document.getElementById("gis-allocations-count");
    const unmetCount = document.getElementById("gis-unmet-count");

    const routesList = document.getElementById("gis-routes-list");
    const allocationsList = document.getElementById("gis-allocations-list");
    const unmetList = document.getElementById("gis-unmet-list");

    if (!routesList || !allocationsList || !unmetList) {
        console.warn("GIS results panel elements were not found.");
        return;
    }

    const routeEntries = Object.entries(routes);
    const locations = plan?.mapped_locations || window.resqaiDigitalTwinState?.locations || [];
    const locationNameMap = new Map();
    for (const loc of locations) {
        if (loc && loc.location_id) locationNameMap.set(loc.location_id, loc.name);
    }
    const locationName = id => locationNameMap.get(id);

    const provenanceEl = document.getElementById('gis-provenance-banner');
    if (provenanceEl) {
        const isOsm = (plan?.routing_source || '').toLowerCase().includes('openstreetmap');
        const blockedCount = (plan?.blocked_osm_segments || []).length;
        const selectedEv = plan?.selected_event;
        const evLabel = selectedEv
            ? `${safeText(selectedEv.data_source || 'USGS')} ${safeText(selectedEv.event_id)} (${safeText(selectedEv.place || '')})`
            : 'USGS / Drill';
        const prov = plan?.provenance || {};
        const geoLabel = prov.facilities_and_zones || prov.facilities || (isOsm ? 'OpenStreetMap roads & facilities' : 'Simulated road network');
        const resLabel = prov.resource_inventory || 'Assumed / synthetic inventory';
        const outCount = (plan?.out_of_network_locations || []).length;
        provenanceEl.innerHTML =
            `<strong>Data Provenance:</strong> ` +
            `<span>Earthquake: ${evLabel}</span> · ` +
            `<span>Geography: ${safeText(geoLabel)}</span> · ` +
            `<span>Impact: ${safeText(prov.demand_and_priority || prov.demand || 'Rule-based / synthetic estimates')}</span> · ` +
            `<span>Resources: ${safeText(resLabel)}</span> · ` +
            `<span>Closures: Simulated (${blockedCount} blocked${outCount > 0 ? `, ${outCount} out-of-network` : ''})</span>`;
    }

    routesCount.textContent = routeEntries.length;
    allocationsCount.textContent = assignments.length;
    unmetCount.textContent = unmetDemands.length;

    // Visual emphasis on the cards that need attention.
    document.querySelector('.gis-card-unmet')?.classList.toggle('is-alert', unmetDemands.length > 0);
    document.querySelector('.gis-card-allocs')?.classList.toggle('is-ok', assignments.length > 0);

    // Render calculated routes in a single batched fragment.
    const routesFragment = document.createDocumentFragment();
    if (routeEntries.length === 0) {
        routesFragment.appendChild(el('p', '', 'No routes were checked.'));
    } else {
        routeEntries.forEach(([routeName, route]) => {
            const [fromId, toId] = routeName.split('->');
            const pretty = routeName.replace("->", " → ");
            const found = Boolean(route.found);

            const item = el('button', `gis-item${found ? '' : ' is-failed'}`);
            item.type = 'button';
            item.setAttribute('aria-label', found
                ? `${pretty}: ${Number(route.total_cost).toFixed(2)} min. Show on map.`
                : `${pretty}: No valid route`);

            const main = el('div', 'gis-item-main');
            main.appendChild(el('div', 'gis-item-title', pretty));
            const names = [locationName(fromId), locationName(toId)].filter(Boolean);
            if (names.length === 2) main.appendChild(el('div', 'gis-item-sub', `${names[0]} → ${names[1]}`));

            const chip = el('span', `chip ${found ? 'ok' : 'bad'}`,
                found ? `${Number(route.total_cost).toFixed(2)} min` : 'No valid route');

            item.append(main, chip);
            if (found) item.addEventListener('click', () => focusRoute(routeName));
            else item.disabled = true;
            routesFragment.appendChild(item);
        });
    }
    routesList.replaceChildren(routesFragment);

    // Render resource assignments in a single batched fragment.
    const allocFragment = document.createDocumentFragment();
    if (assignments.length === 0) {
        allocFragment.appendChild(el('p', '', 'No resource allocations available.'));
    } else {
        assignments.forEach(assignment => {
            const item = el('div', 'gis-item is-alloc');
            const travelTimeLabel = formatTravelCost(assignment.travel_cost, travelCostUnit);

            item.setAttribute(
                'aria-label',
                `${assignment.quantity} ${assignment.resource_type} from ${assignment.from_location_id} ` +
                `to ${assignment.zone_id} (travel time: ${travelTimeLabel})`
            );

            const main = el('div', 'gis-item-main');
            main.appendChild(el('div', 'gis-item-title', `${assignment.quantity} × ${assignment.resource_type}`));
            main.appendChild(el('div', 'gis-item-sub',
                `${assignment.from_location_id} → ${assignment.zone_id}`));

            item.append(main, el('span', 'chip neutral', travelTimeLabel));
            allocFragment.appendChild(item);
        });
    }
    allocationsList.replaceChildren(allocFragment);

    // Render unmet resource demands in a single batched fragment.
    const unmetFragment = document.createDocumentFragment();
    if (unmetDemands.length === 0) {
        unmetFragment.appendChild(el('p', '', 'No unmet demands reported.'));
    } else {
        unmetDemands.forEach(demand => {
            const quantity = demand.unmet_quantity ?? demand.quantity ?? "quantity unknown";
            const priority = demand.priority ?? "unknown";
            const urgent = /high|critical|urgent|^1$/i.test(String(priority));

            const item = el('div', 'gis-item is-unmet');
            item.setAttribute('aria-label',
                `${demand.zone_id}: ${demand.resource_type}, ${quantity} needed, priority ${priority}`);

            const main = el('div', 'gis-item-main');
            main.appendChild(el('div', 'gis-item-title', `${demand.zone_id}: ${demand.resource_type}`));
            main.appendChild(el('div', 'gis-item-sub', `${quantity} needed`));

            item.append(main, el('span', `chip ${urgent ? 'bad' : 'warn'}`, `Priority ${priority}`));
            if (demand.reason) {
                main.appendChild(el('div', 'gis-item-sub', `Reason: ${demand.reason.replace(/_/g, ' ')}`));
            }
            unmetFragment.appendChild(item);
        });
    }
    unmetList.replaceChildren(unmetFragment);
}

function setPlanningState(state, message) {
  const statusElement = document.getElementById('gis-planning-status');
  const button = document.getElementById('run-gis-planning');
  const panel = document.getElementById('gis-planning-results');

  if (statusElement) {
    statusElement.dataset.state = state;
    if (message !== undefined) {
      statusElement.textContent = message;
      statusElement.title = message;
    }
  }
  if (button) button.classList.toggle('is-loading', state === 'loading');
  if (panel) panel.classList.toggle('is-loading', state === 'loading');
}

/* ==========================================================================
   Earthquake markers + incident panel
   ========================================================================== */

function clearEarthquakeMarkers() {
  Object.values(mapMarkerDict).forEach(item => {
    try { item.marker.remove(); } catch (e) { }
  });
  mapMarkerDict = {};
}

function buildEarthquakeIcon(eq) {
  const { cls: markerStyleClass, icon: iconClass } = magnitudeInfo(eq.magnitude);
  const markerHtml = `
    <div class="symbol-map-marker" id="marker-symbol-${safeText(eq.source_event_id)}">
      <div class="marker-symbol-box ${markerStyleClass}">
        <i class="fa-solid ${iconClass}"></i>
      </div>
    </div>
  `;
  return L.divIcon({
    className: 'gis-map-pin',
    html: markerHtml,
    iconSize: [32, 32],
    iconAnchor: [16, 16]
  });
}

function buildEarthquakePopupHtml(eq) {
  const { mag, color: magColor } = magnitudeInfo(eq.magnitude);
  return `
    <div class="map-popup-callout">
      <div class="popup-head">
        <span class="mono" style="color:var(--text-muted);">#${safeText(eq.source_event_id)}</span>
        <span class="popup-mag" style="color:${magColor}">Mag ${mag.toFixed(1)}</span>
      </div>
      <div class="popup-place">${safeText(eq.place)}</div>
      <div style="font-size:12px; color:var(--text-secondary); line-height:1.45;">
        Depth: ${safeText(eq.depth_km)} km | ${safeText(relativeTime(eq.event_time))}
      </div>
    </div>
  `;
}

function markerSignature(eq) {
  return `${Number(eq.latitude)}|${Number(eq.longitude)}|${Number(eq.magnitude) || 0}|${eq.place ?? ''}|${eq.depth_km ?? ''}|${eq.event_time ?? ''}`;
}

function renderEarthquakeSymbolMarkers(earthquakes) {
  if (!mapInstance) return;

  setEarthquakesData(earthquakes);
  const nextIds = new Set();

  for (const eq of allEarthquakes) {
    if (!hasValidCoordinates(eq) || !eq.source_event_id) continue;
    const id = String(eq.source_event_id);
    nextIds.add(id);

    const lat = Number(eq.latitude);
    const lng = Number(eq.longitude);
    const sig = markerSignature(eq);
    const existing = mapMarkerDict[id];

    if (existing) {
      if (existing.signature !== sig) {
        if (existing.lat !== lat || existing.lng !== lng) {
          existing.marker.setLatLng([lat, lng]);
          existing.lat = lat;
          existing.lng = lng;
        }
        existing.marker.setIcon(buildEarthquakeIcon(eq));
        existing.marker.setPopupContent(buildEarthquakePopupHtml(eq));
        existing.signature = sig;
      }
      continue;
    }

    const { mag } = magnitudeInfo(eq.magnitude);
    const marker = L.marker([lat, lng], {
      icon: buildEarthquakeIcon(eq),
      eventId: id,
      keyboard: true,
      title: `Magnitude ${mag.toFixed(1)} - ${eq.place ?? ''}`
    }).addTo(earthquakeLayer);

    marker.bindPopup(buildEarthquakePopupHtml(eq), {
      closeButton: false,
      className: 'gis-popup-container'
    });

    // Clicking a marker selects the incident and shows its details in the panel.
    marker.on('click', () => {
      selectIncident(eq.source_event_id, { focus: false });

      // Pages that define the incident-brief drawer still get their original behaviour.
      if (typeof selectEarthquakeAndOpenBrief === 'function') {
        try { selectEarthquakeAndOpenBrief(eq.source_event_id); } catch (e) { }
      }
    });

    mapMarkerDict[id] = { marker, lat: eq.latitude, lng: eq.longitude, signature: sig };
  }

  // Remove markers no longer in the dataset.
  for (const existingId of Object.keys(mapMarkerDict)) {
    if (!nextIds.has(existingId)) {
      try { mapMarkerDict[existingId].marker.remove(); } catch (e) { }
      delete mapMarkerDict[existingId];
    }
  }

  // With a single event (the Uttarkashi scenario) open its popup straight away.
  // With many events, auto-opening every popup would just leave the last one open.
  if (allEarthquakes.length === 1 && allEarthquakes[0].source_event_id) {
    const only = mapMarkerDict[String(allEarthquakes[0].source_event_id)];
    if (only) {
      setTimeout(() => only.marker.openPopup(), 500);
      selectIncident(allEarthquakes[0].source_event_id, { focus: false });
    }
  }
}

function focusMapOnPin(eventId) {
  if (!mapInstance || !mapMarkerDict[eventId]) return;

  const item = mapMarkerDict[eventId];
  mapInstance.setView([item.lat, item.lng], 7, { animate: true });
  item.marker.openPopup();

  highlightMarker(eventId);
}

let lastHighlightedMarkerId = null;

function highlightMarker(eventId) {
  const nextId = eventId !== null && eventId !== undefined ? String(eventId) : null;
  if (lastHighlightedMarkerId && lastHighlightedMarkerId !== nextId) {
    const prev = document.getElementById(`marker-symbol-${lastHighlightedMarkerId}`);
    if (prev) prev.classList.remove('is-selected');
  }
  if (nextId) {
    const target = document.getElementById(`marker-symbol-${nextId}`);
    if (target) target.classList.add('is-selected');
  }
  lastHighlightedMarkerId = nextId;
}

function findEarthquake(eventId) {
  const key = String(eventId);
  return earthquakeById.get(key) || allEarthquakes.find(eq => String(eq.source_event_id) === key);
}

function selectIncident(eventId, { focus = true } = {}) {
  const eq = findEarthquake(eventId);
  if (!eq) return;

  if (
    window.resqaiGISPlan?.selected_event?.event_id &&
    String(window.resqaiGISPlan.selected_event.event_id) !== String(eventId)
  ) {
    clearGISPlanningResults(
      `Selected ${eq.place || eventId}. Click "Run GIS planning" to calculate routes for this event.`
    );
    setPlanningState('idle', `Selected ${eq.place || eventId}. Ready to run GIS planning.`);
  }

  const prevSelectedId = mapSelectedEventId;
  mapSelectedEventId = String(eventId);
  highlightMarker(eventId);
  renderIncidentDetail(eq);

  const feedList = document.getElementById('gis-events-list');
  if (feedList) {
    if (prevSelectedId && prevSelectedId !== mapSelectedEventId) {
      const prevRow = feedList.querySelector(`.gis-event[data-event-id="${CSS.escape(prevSelectedId)}"]`);
      if (prevRow) prevRow.classList.remove('is-selected');
    }
    const nextRow = feedList.querySelector(`.gis-event[data-event-id="${CSS.escape(mapSelectedEventId)}"]`);
    if (nextRow) nextRow.classList.add('is-selected');
  }

  if (focus) {
    scrollMapIntoViewOnMobile();
    focusMapOnPin(eventId);
  } else {
    showPanelTab('incidents');
  }
}

function renderIncidentDetail(eq) {
  const card = document.getElementById('gis-incident-detail');
  if (!card) return;

  const info = magnitudeInfo(eq.magnitude);
  card.className = 'incident-card';
  card.replaceChildren();

  const head = el('div', 'incident-head');
  head.appendChild(el('div', `mag-badge ${info.sev}`, info.mag.toFixed(1)));

  const titleBox = el('div');
  titleBox.appendChild(el('h4', '', eq.place || 'Unnamed location'));
  const sev = el('div', `incident-sev ${info.sev}`, `${info.label} · Event #${eq.source_event_id}`);
  titleBox.appendChild(sev);
  head.appendChild(titleBox);
  card.appendChild(head);

  const grid = el('dl', 'incident-grid');
  const rows = [
    ['Depth', eq.depth_km !== undefined && eq.depth_km !== null ? `${eq.depth_km} km` : 'Unknown'],
    ['Occurred', relativeTime(eq.event_time)],
    ['Latitude', hasValidCoordinates(eq) ? Number(eq.latitude).toFixed(4) : 'Unknown'],
    ['Longitude', hasValidCoordinates(eq) ? Number(eq.longitude).toFixed(4) : 'Unknown']
  ];
  rows.forEach(([label, value]) => {
    const cell = el('div');
    cell.append(el('dt', '', label), el('dd', '', value));
    grid.appendChild(cell);
  });
  card.appendChild(grid);

  const actions = el('div', 'incident-actions');
  const focusBtn = el('button', 'btn btn-outline btn-sm');
  focusBtn.type = 'button';
  focusBtn.innerHTML = '<i class="fa-solid fa-crosshairs"></i> Locate on map';
  focusBtn.addEventListener('click', () => selectIncident(eq.source_event_id, { focus: true }));

  const detailBtn = el('button', 'btn btn-outline btn-sm');
  detailBtn.type = 'button';
  detailBtn.innerHTML = '<i class="fa-solid fa-circle-info"></i> Full details';
  detailBtn.addEventListener('click', () => openEventModal(eq));

  actions.append(focusBtn, detailBtn);
  card.appendChild(actions);
}

function renderEventFeed(visibleEvents) {
  const list = document.getElementById('gis-events-list');
  if (!list) return;

  let visible = visibleEvents;
  if (!visible) {
    const slider = document.getElementById('mag-slider');
    const minimum = slider ? Number(slider.value) : 0;
    visible = allEarthquakes.filter(eq => eq.source_event_id && (Number(eq.magnitude) || 0) >= minimum);
  }

  const sorted = [...visible]
    .filter(eq => eq.source_event_id)
    .sort((a, b) => (Number(b.magnitude) || 0) - (Number(a.magnitude) || 0));

  const feedKey = sorted.slice(0, 200).map(eq => `${eq.source_event_id}:${eq.magnitude}`).join('|') + `|sel:${mapSelectedEventId ?? ''}`;
  if (feedKey === lastRenderedFeedKey) return;
  lastRenderedFeedKey = feedKey;

  if (sorted.length === 0) {
    list.replaceChildren(el('p', 'gis-empty',
      allEarthquakes.length === 0
        ? 'No seismic events are available.'
        : 'No events match the current magnitude filter.'));
    return;
  }

  const fragment = document.createDocumentFragment();
  sorted.slice(0, 200).forEach(eq => {
    const info = magnitudeInfo(eq.magnitude);
    const row = el('button', `gis-event${String(eq.source_event_id) === mapSelectedEventId ? ' is-selected' : ''}`);
    row.type = 'button';
    row.dataset.eventId = String(eq.source_event_id);

    row.appendChild(el('div', `mag-badge sm ${info.sev}`, info.mag.toFixed(1)));

    const body = el('div');
    body.appendChild(el('div', 'gis-event-place', eq.place || 'Unnamed location'));
    body.appendChild(el('div', 'gis-event-meta',
      `Depth ${eq.depth_km ?? '—'} km · ${relativeTime(eq.event_time)}`));
    row.appendChild(body);

    row.addEventListener('click', () => selectIncident(eq.source_event_id, { focus: true }));
    fragment.appendChild(row);
  });
  list.replaceChildren(fragment);
}

function updateSeismicStats(visible) {
  const eventsEl = document.getElementById('gis-events-count');
  const peakEl = document.getElementById('gis-peak-mag');

  if (eventsEl) eventsEl.textContent = String(visible.length);
  if (peakEl) {
    if (visible.length === 0) {
      peakEl.textContent = '—';
      peakEl.removeAttribute('title');
    } else {
      let peak = visible[0];
      let peakMag = Number(peak.magnitude) || 0;
      for (let i = 1; i < visible.length; i++) {
        const m = Number(visible[i].magnitude) || 0;
        if (m > peakMag) {
          peak = visible[i];
          peakMag = m;
        }
      }
      peakEl.textContent = peakMag.toFixed(1);
      peakEl.title = peak.place || '';
    }
  }
}

/* Filter markers by minimum magnitude (slider), keep counts / feed / stats in sync. */
function applyMagnitudeFilter() {
  const magnitudeSlider = document.getElementById('mag-slider');
  const magnitudeValue = document.getElementById('mag-slider-val');
  const activeCount = document.getElementById('map-active-count');

  const minimumMagnitude = magnitudeSlider ? Number(magnitudeSlider.value) : 0;

  if (magnitudeSlider) {
    magnitudeSlider.style.setProperty(
      '--fill',
      `${(minimumMagnitude - Number(magnitudeSlider.min || 0)) /
         ((Number(magnitudeSlider.max) || 8) - Number(magnitudeSlider.min || 0)) * 100}%`
    );
  }
  if (magnitudeValue) {
    magnitudeValue.textContent = minimumMagnitude.toFixed(1);
  }

  if (mapInstance) {
    Object.values(mapMarkerDict).forEach(item => {
      const earthquake = findEarthquake(item.marker.options.eventId);

      if (earthquake) {
        const magnitude = Number(earthquake.magnitude) || 0;
        const shouldShow = magnitude >= minimumMagnitude;

        if (shouldShow && !earthquakeLayer.hasLayer(item.marker)) {
          earthquakeLayer.addLayer(item.marker);
        } else if (!shouldShow && earthquakeLayer.hasLayer(item.marker)) {
          earthquakeLayer.removeLayer(item.marker);
        }
      }
    });
  }

  const visibleEvents = allEarthquakes.filter(
    eq => (Number(eq.magnitude) || 0) >= minimumMagnitude
  );

  if (activeCount) {
    activeCount.textContent = String(visibleEvents.length);
  }

  updateSeismicStats(visibleEvents);
  renderEventFeed(visibleEvents);
}

function scheduleMagnitudeFilter() {
  if (magFilterRafId !== null) return;
  magFilterRafId = requestAnimationFrame(() => {
    magFilterRafId = null;
    applyMagnitudeFilter();
  });
}

/* ==========================================================================
   Modal
   ========================================================================== */

const MODAL_OPEN_CLASSES = ['active', 'open', 'show', 'is-open'];

function openEventModal(eq) {
  const modal = document.getElementById('eq-details-modal');
  const title = document.getElementById('modal-eq-title');
  const body = document.getElementById('modal-eq-body');
  if (!modal || !body) return;

  if (title) {
    title.innerHTML = `<i class="fa-solid fa-earth-americas"></i> ${safeText(eq.place || 'Seismic Event Details')}`;
  }

  const table = el('table', 'detail-table');
  const tbody = el('tbody');
  const ordered = ['source_event_id', 'magnitude', 'place', 'depth_km', 'event_time', 'latitude', 'longitude'];
  const keys = [...ordered.filter(k => k in eq),
                ...Object.keys(eq).filter(k => !ordered.includes(k))];

  keys.forEach(key => {
    const value = eq[key];
    if (value !== null && typeof value === 'object') return;   // skip nested structures
    const row = el('tr');
    row.appendChild(el('th', '', key.replace(/_/g, ' ')));
    row.appendChild(el('td', '', key === 'event_time'
      ? `${absoluteTime(value)} (${relativeTime(value)})`
      : String(value ?? '—')));
    tbody.appendChild(row);
  });

  table.appendChild(tbody);
  body.replaceChildren(table);

  if (typeof openModal === 'function') {
    try { openModal('eq-details-modal'); } catch (e) { /* use class fallback below */ }
  }
  modal.classList.add('active');
  modal.setAttribute('aria-hidden', 'false');
  modal.querySelector('.modal-close-btn')?.focus();
}

function closeMapModalFallback(id) {
  const modal = document.getElementById(id);
  if (!modal) return;
  modal.classList.remove(...MODAL_OPEN_CLASSES);
  modal.setAttribute('aria-hidden', 'true');
}

// The page's inline onclick handlers call closeModal(); define it only if app.js did not.
if (typeof closeModal !== 'function') {
  window.closeModal = closeMapModalFallback;
}

/* ==========================================================================
   Panel tabs
   ========================================================================== */

function showPanelTab(name) {
  const tabs = document.querySelectorAll('.gis-tab');
  const panels = {
    incidents: document.getElementById('gis-panel-incidents'),
    routes: document.getElementById('gis-panel-routes'),
    resources: document.getElementById('gis-panel-resources')
  };
  if (!panels[name]) return;

  tabs.forEach(tab => {
    const active = tab.dataset.tab === name;
    tab.classList.toggle('is-active', active);
    tab.setAttribute('aria-selected', String(active));
    tab.tabIndex = active ? 0 : -1;
  });
  Object.entries(panels).forEach(([key, panel]) => {
    if (panel) panel.hidden = key !== name;
  });
}

function initPanelTabs() {
  const tabs = Array.from(document.querySelectorAll('.gis-tab'));
  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => showPanelTab(tab.dataset.tab));
    tab.addEventListener('keydown', event => {
      let next = null;
      if (event.key === 'ArrowRight') next = tabs[(index + 1) % tabs.length];
      if (event.key === 'ArrowLeft') next = tabs[(index - 1 + tabs.length) % tabs.length];
      if (event.key === 'Home') next = tabs[0];
      if (event.key === 'End') next = tabs[tabs.length - 1];
      if (next) {
        event.preventDefault();
        next.focus();
        showPanelTab(next.dataset.tab);
      }
    });
  });
}

/* ==========================================================================
   Navigation drawer (mobile / tablet portrait)
   ========================================================================== */

function initNavDrawer() {
  const sidebar = document.getElementById('app-sidebar') || document.querySelector('.sidebar');
  const backdrop = document.getElementById('nav-backdrop');
  let toggle = document.getElementById('mobile-toggle');
  if (!sidebar || !toggle) return;

  // app.js may have attached its own toggle handler; replace the node so only this one runs.
  const fresh = toggle.cloneNode(true);
  toggle.replaceWith(fresh);
  toggle = fresh;

  const setOpen = open => {
    document.body.classList.toggle('nav-open', open);
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
    if (open) sidebar.querySelector('.nav-item')?.focus();
  };

  toggle.addEventListener('click', () => setOpen(!document.body.classList.contains('nav-open')));
  backdrop?.addEventListener('click', () => { setOpen(false); toggle.focus(); });
  sidebar.querySelectorAll('.nav-item').forEach(link => link.addEventListener('click', () => setOpen(false)));

  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    if (document.body.classList.contains('nav-open')) { setOpen(false); toggle.focus(); }

    const modal = document.getElementById('eq-details-modal');
    if (modal && MODAL_OPEN_CLASSES.some(c => modal.classList.contains(c))) {
      if (typeof closeModal === 'function') { try { closeModal('eq-details-modal'); } catch (e) { } }
      closeMapModalFallback('eq-details-modal');
    }
  });

  window.matchMedia('(min-width: 901px)').addEventListener('change', event => {
    if (event.matches) setOpen(false);
  });
}

function initModalDismiss() {
  const modal = document.getElementById('eq-details-modal');
  if (!modal) return;
  modal.addEventListener('click', event => {
    if (event.target !== modal) return;
    if (typeof closeModal === 'function') { try { closeModal('eq-details-modal'); } catch (e) { } }
    closeMapModalFallback('eq-details-modal');
  });
}

function initClockFallback() {
  const clock = document.getElementById('live-clock');
  if (!clock) return;
  // app.js normally drives the clock; only step in if it has not replaced the placeholder.
  if (clockFallbackTimerId !== null) clearTimeout(clockFallbackTimerId);
  clockFallbackTimerId = setTimeout(() => {
    clockFallbackTimerId = null;
    if (!/loading/i.test(clock.textContent)) return;
    let lastText = '';
    const tick = () => {
      if (document.hidden) return;
      const nextText = new Date().toISOString().slice(11, 19) + ' UTC';
      if (nextText !== lastText) {
        lastText = nextText;
        clock.textContent = nextText;
      }
    };
    tick();
    if (clockFallbackIntervalId !== null) clearInterval(clockFallbackIntervalId);
    clockFallbackIntervalId = setInterval(tick, 1000);
  }, 1500);
}

/* ==========================================================================
   Earthquake data loading
   ========================================================================== */

function showMapError(message) {
  const box = document.getElementById('map-error');
  const text = document.getElementById('map-error-text');
  if (!box) return;
  if (message) {
    if (text) text.textContent = message;
    box.hidden = false;
  } else {
    box.hidden = true;
  }
}

function hideMapLoading() {
  document.getElementById('map-loading')?.classList.add('is-done');
}

async function loadEarthquakeData() {
  const activeCount = document.getElementById('map-active-count');
  showMapError(null);

  let ok = true;
  try {
    if (typeof ResQAPI === 'undefined') {
      throw new Error('ResQAPI is unavailable. Check the api.js script.');
    }

    const response = await ResQAPI.getEarthquakes();
    setEarthquakesData(response.earthquakes);
  } catch (error) {
    ok = false;
    setEarthquakesData([]);
    console.error('Standalone map initialization failed:', error);
    showMapError('Check that the backend is running and the browser console for details. GIS planning can still be run.');
  }

  if (!mapInstance) {
    // Always build the map, even with no data, so GIS routes can still be drawn.
    initMapComponent('full-leaflet-map', allEarthquakes);
  } else {
    renderEarthquakeSymbolMarkers(allEarthquakes);
  }

  if (mapSelectedEventId && !findEarthquake(mapSelectedEventId)) {
    mapSelectedEventId = null;
    const card = document.getElementById('gis-incident-detail');
    if (card) {
      card.className = 'incident-card is-empty';
      card.innerHTML = '<i class="fa-solid fa-hand-pointer"></i>' +
        '<p>Select a marker on the map, or an event below, to see incident details.</p>';
    }
  }

  applyMagnitudeFilter();
  if (!ok && activeCount) activeCount.textContent = 'Unavailable';
  hideMapLoading();
  return ok;
}


/* ==========================================================================
   Standalone Map Page Initialization
   ========================================================================== */

document.addEventListener('DOMContentLoaded', async () => {
  const mapContainer = document.getElementById('full-leaflet-map');

  // This initializer is only for the standalone map page.
  if (!mapContainer) return;

  initNavDrawer();
  initPanelTabs();
  initModalDismiss();
  initClockFallback();

  const resetButton = document.getElementById('reset-map-view');
  const magnitudeSlider = document.getElementById('mag-slider');
  const layerToggle = document.getElementById('map-layer-toggle');
  const syncButton = document.getElementById('map-sync-btn');
  const retryButton = document.getElementById('map-error-retry');

  // Controls are wired before data arrives so they never feel dead.
  if (magnitudeSlider) {
    magnitudeSlider.addEventListener('input', scheduleMagnitudeFilter);
  }

  // Reset the map to its initial view.
  if (resetButton) {
    resetButton.addEventListener('click', () => {
      if (mapInstance) {
        mapInstance.setView(DEFAULT_MAP_VIEW.center, DEFAULT_MAP_VIEW.zoom);
      }
    });
  }

  // Toggle the base map layer between street and satellite imagery.
  if (layerToggle) {
    layerToggle.addEventListener('click', () => {
      if (!mapInstance || !baseLayer) return;
      setBasemap(!satelliteEnabled);
    });
  }

  // Telemetry sync: re-fetch earthquake data without resetting the view or route overlay.
  if (syncButton) {
    syncButton.addEventListener('click', async () => {
      syncButton.classList.add('is-spinning');
      syncButton.disabled = true;
      const ok = await loadEarthquakeData();
      syncButton.classList.remove('is-spinning');
      syncButton.disabled = false;
      notify(ok ? 'Geospatial layer updated' : 'Could not refresh geospatial layer', ok ? 'info' : 'error');
    });
  }

  if (retryButton) {
    retryButton.addEventListener('click', () => loadEarthquakeData());
  }

  if (mapResizeHandler) window.removeEventListener('resize', mapResizeHandler);
  mapResizeHandler = () => scheduleMapInvalidateSize();
  window.addEventListener('resize', mapResizeHandler);
  window.addEventListener('pagehide', cleanupMapResources, { once: true });

  await loadEarthquakeData();
});

/* ==========================================================================
   GIS Planning API Integration
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  const planningButton = document.getElementById('run-gis-planning');

  // Do nothing on pages without the GIS planning button.
  if (!planningButton) return;

  let isGisPlanningInFlight = false;
  let activeGisController = null;

  planningButton.addEventListener('click', async () => {
    if (isGisPlanningInFlight) {
      notify('GIS planning is already running. Please wait for it to finish.', 'info');
      return;
    }

    const selectedEvent = mapSelectedEventId ? findEarthquake(mapSelectedEventId) : null;
    if (!selectedEvent) {
      const msg = 'Select an earthquake on the map or seismic feed before running GIS planning.';
      setPlanningState('error', msg);
      notify(msg, 'info');
      return;
    }

    const selectedEventContext = {
      event_id: selectedEvent.source_event_id,
      source_event_id: selectedEvent.source_event_id,
      latitude: Number(selectedEvent.latitude),
      longitude: Number(selectedEvent.longitude),
      magnitude: selectedEvent.magnitude !== null && selectedEvent.magnitude !== undefined
        ? Number(selectedEvent.magnitude)
        : null,
      place: selectedEvent.place || null,
      event_time: selectedEvent.event_time || null,
      data_source: selectedEvent.data_source || 'USGS',
    };

    isGisPlanningInFlight = true;
    activeGisController = new AbortController();
    planningButton.disabled = true;
    setPlanningState('loading', `Preparing GIS plan for ${selectedEventContext.place || selectedEventContext.event_id}...`);

    try {
      // Step 1: Fetch the unified Digital Twin state.
      const twinState = await ResQAPI.getDigitalTwinState({
        signal: activeGisController.signal,
      });

      setPlanningState('loading', 'Loading OSM road network and calculating routes...');

      // Step 2: Submit the selected event context to the OSM GIS planner.
      // Only include Digital Twin drill locations for local drill events; real/arbitrary events
      // resolve their own geographic context dynamically on the backend.
      const isDrillEvent = ['DRILL', 'SIMULATED_DRILL'].includes(
        String(selectedEventContext.data_source || '').toUpperCase()
      );
      const osmPlanPayload = isDrillEvent
        ? {
            ...twinState,
            locations: Array.isArray(twinState?.locations) ? twinState.locations : [],
            resources: Array.isArray(twinState?.resources) ? twinState.resources : [],
            resource_requirements: Array.isArray(twinState?.resource_requirements)
              ? twinState.resource_requirements
              : [],
            selected_event: selectedEventContext,
          }
        : {
            selected_event: selectedEventContext,
          };

      const plan = await ResQAPI.getOSMGISPlan(
        osmPlanPayload,
        { signal: activeGisController.signal }
      );

      // Step 3: Display a readable summary.
      const routes = plan.routes_checked || {};
      const allocation = plan.allocation || {};

      const routeEntries = Object.entries(routes);
      const assignments = allocation.allocations || [];
      const unmetDemand = allocation.unmet_demands || [];
      window.resqaiGISPlan = plan;
      window.resqaiDigitalTwinState = twinState;
      drawGISRoutes(plan, twinState);
      renderGISPlanningResults(plan);

      // Surface the new results: unmet demand needs attention first, otherwise show routes.
      showPanelTab(routeEntries.length > 0 ? 'routes' : 'resources');

      const summary =
        `Planning complete: ${routeEntries.length} routes checked, ` +
        `${assignments.length} allocations, ` +
        `${unmetDemand.length} unmet demands.`;
      setPlanningState('success', summary);

      console.log('Digital Twin state:', twinState);
      console.log('GIS planning response:', plan);
      console.log('Route entries:', routeEntries);
      console.log('Resource allocations:', assignments);
      console.log('Unmet demands:', unmetDemand);

      // Non-blocking confirmation replaces the former alert(); full results are in the panel.
      notify(summary, unmetDemand.length > 0 ? 'info' : 'success');
    } catch (error) {
      console.error('GIS planning failed:', error);
      let userMessage;
      if (error?.code === 'TIMEOUT' || error?.name === 'TimeoutError') {
        userMessage = `GIS planning timed out: ${error.message}`;
      } else if (error?.code === 'CANCELLED' || error?.name === 'AbortError') {
        userMessage = 'GIS planning request was cancelled.';
      } else {
        userMessage = `GIS planning failed: ${error.message}`;
      }
      clearGISPlanningResults(userMessage);
      setPlanningState('error', userMessage);
      notify(userMessage, 'error');
    } finally {
      isGisPlanningInFlight = false;
      activeGisController = null;
      planningButton.disabled = false;
    }
  });
});


document.addEventListener("DOMContentLoaded", () => {
    const toggle = document.getElementById("gis-panel-toggle");
    const content = document.getElementById("gis-panel-content");

    if (!toggle || !content) return;

    toggle.addEventListener("click", () => {
        const expanded = toggle.getAttribute("aria-expanded") === "true";

        content.hidden = expanded;
        toggle.setAttribute("aria-expanded", String(!expanded));
        toggle.textContent = expanded ? "Show" : "Hide";
    });
});

/* ==========================================================================
   Road Closure Controls, Dynamic Recalculation & Agentic Panel
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  const blockBtn = document.getElementById('btn-block-road');
  const unblockBtn = document.getElementById('btn-unblock-road');
  const recalcBtn = document.getElementById('btn-recalc-routes');
  const agentBtn = document.getElementById('btn-map-run-agent');
  const inputEl = document.getElementById('closure-segment-input');
  const listEl = document.getElementById('gis-closures-list');

  async function refreshClosuresList() {
    if (!listEl) return;
    try {
      const data = await ResQAPI.getRoadClosures();
      const osmIds = data.osm_road_closures?.blocked_segment_ids || [];
      const simBlocked = (data.simulated_roads || []).filter(r => r.status !== 'open');
      if (osmIds.length === 0 && simBlocked.length === 0) {
        listEl.innerHTML = '<p>No active road closures.</p>';
        return;
      }
      listEl.innerHTML = [
        ...osmIds.map(id => `<div class="gis-result-item"><strong>OSM Blocked:</strong> <span class="mono">${safeText(id)}</span></div>`),
        ...simBlocked.map(r => `<div class="gis-result-item"><strong>Simulated Blocked:</strong> <span class="mono">${safeText(r.road_id)}</span> (${safeText(r.from_node)} → ${safeText(r.to_node)})</div>`),
      ].join('');
    } catch (err) {
      listEl.innerHTML = `<p>Unable to load closures: ${safeText(err.message)}</p>`;
    }
  }

  if (listEl) refreshClosuresList();

  async function toggleClosure(block) {
    const id = inputEl?.value.trim();
    if (!id) {
      notify('Enter an OSM segment ID (osm:...) or simulated road ID (e.g. ROAD001).', 'info');
      return;
    }
    try {
      if (id.startsWith('osm:')) {
        if (block) await ResQAPI.blockOSMRoad(id);
        else await ResQAPI.unblockOSMRoad(id);
      } else {
        if (block) await ResQAPI.blockSimulatedRoad(id);
        else await ResQAPI.unblockSimulatedRoad(id);
      }
      notify(`Road ${id} ${block ? 'blocked' : 'reopened'} in Digital Twin.`, 'success');
      await refreshClosuresList();
    } catch (err) {
      notify(`Closure update failed: ${err.message}`, 'error');
    }
  }

  if (blockBtn) blockBtn.addEventListener('click', () => toggleClosure(true));
  if (unblockBtn) unblockBtn.addEventListener('click', () => toggleClosure(false));

  function renderRouteChanges(changes) {
    const changesEl = document.getElementById('gis-route-changes');
    if (!changesEl) return;
    if (!Array.isArray(changes) || changes.length === 0) {
      changesEl.innerHTML = '<p>No baseline comparison available.</p>';
      return;
    }
    changesEl.innerHTML = changes.map(c => {
      const prev = c.previous_seconds != null ? `${Math.round(c.previous_seconds)}s` : 'N/A';
      const next = c.new_seconds != null ? `${Math.round(c.new_seconds)}s` : 'unreachable';
      const delta = c.delta_seconds != null
        ? `${c.delta_seconds >= 0 ? '+' : ''}${Math.round(c.delta_seconds)}s, `
        : '';
      return `<div class="gis-result-item"><span class="mono">${safeText(c.route)}</span>: ${prev} → ${next} (${delta}${safeText(c.status)})</div>`;
    }).join('');
  }

  if (recalcBtn) {
    recalcBtn.addEventListener('click', async () => {
      try {
        const baselinePlan = window.resqaiGISPlan || null;
        const res = await ResQAPI.recalculateGISPlan('simulated', null, baselinePlan);
        const plan = res.plan || {};
        window.resqaiGISPlan = plan;
        const twinState = await ResQAPI.getDigitalTwinState();
        drawGISRoutes(plan, twinState);
        renderGISPlanningResults(plan);
        renderRouteChanges(res.route_changes);
        notify(`Recalculated routes. Unreachable: ${(res.unreachable_routes || []).length}`, 'info');
      } catch (err) {
        notify(`Recalculation failed: ${err.message}`, 'error');
      }
    });
  }

  if (agentBtn) {
    agentBtn.addEventListener('click', async () => {
      const statusEl = document.getElementById('map-agent-status');
      agentBtn.disabled = true;
      if (statusEl) statusEl.textContent = 'Running agent tools...';
      try {
        const run = await ResQAPI.runAgentWorkflow({});
        if (statusEl) {
          statusEl.innerHTML = `<strong>${safeText(run.status)}</strong>: ${safeText(run.recommendation?.summary || '')} (Approval: ${safeText(run.approval?.status || 'proposed')})`;
        }
        notify('Agentic recommendation created (awaiting human approval).', 'success');
      } catch (err) {
        if (statusEl) statusEl.textContent = `Failed: ${err.message}`;
        notify(`Agent run failed: ${err.message}`, 'error');
      } finally {
        agentBtn.disabled = false;
      }
    });
  }
});

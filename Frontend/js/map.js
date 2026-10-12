/* ==========================================================================
   ResQAI - Leaflet + OpenStreetMap Full-Height Workspace
   Vector Symbols & Operational Meanings (Single Event: Uttarkashi, Uttarakhand, India)
   ========================================================================== */

let mapInstance = null;
let mapMarkerDict = {};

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
  let centerLat = 20.5937;
  let centerLng = 78.9629;
  let zoom = 5;

  if (
  earthquakes.length > 0 &&
  Number.isFinite(Number(earthquakes[0].latitude)) &&
  Number.isFinite(Number(earthquakes[0].longitude)) &&
  earthquakes[0].latitude !== null &&
  earthquakes[0].longitude !== null &&
  earthquakes[0].latitude !== '' &&
  earthquakes[0].longitude !== ''
) {
    centerLat = earthquakes[0].latitude;
    centerLng = earthquakes[0].longitude;
    zoom = 6;
  }

  // Create Leaflet Map Instance occupying 100% full height of right panel
  mapInstance = L.map(containerId, {
    zoomControl: false,
    attributionControl: false
  }).setView([centerLat, centerLng], zoom);

  // OpenStreetMap Standard Tiles (Fast, 100% Free, Zero Watermarks)
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    subdomains: ['a', 'b', 'c']
  }).addTo(mapInstance);

  // Add zoom control inside map bottom-left
  L.control.zoom({ position: 'bottomleft' }).addTo(mapInstance);

  renderEarthquakeSymbolMarkers(earthquakes);

  // Recalculate container dimensions for flexbox containers
  setTimeout(() => {
    if (mapInstance) {
      mapInstance.invalidateSize();
    }
  }, 200);

  return mapInstance;
}

function renderEarthquakeSymbolMarkers(earthquakes) {
  if (!mapInstance) return;

  mapMarkerDict = {};

  earthquakes.forEach(eq => {
    if (
  eq.latitude !== null &&
  eq.latitude !== '' &&
  eq.longitude !== null &&
  eq.longitude !== '' &&
  Number.isFinite(Number(eq.latitude)) &&
  Number.isFinite(Number(eq.longitude)) &&
  eq.source_event_id
) {
      const mag = parseFloat(eq.magnitude) || 0;

      // Symbols with Clear Meanings
      let markerStyleClass = 'marker-critical';
      let iconClass = 'fa-fire-flame-curved';
      let magColor = '#DC2626';

      if (mag < 4.0) {
        markerStyleClass = 'marker-success';
        iconClass = 'fa-shield-halved';
        magColor = '#16A34A';
      } else if (mag < 5.0) {
        markerStyleClass = 'marker-info';
        iconClass = 'fa-water';
        magColor = '#2563EB';
      } else if (mag < 6.0) {
        markerStyleClass = 'marker-warning';
        iconClass = 'fa-triangle-exclamation';
        magColor = '#D97706';
      }

      const markerHtml = `
        <div class="symbol-map-marker" id="marker-symbol-${eq.source_event_id}">
          <div class="marker-symbol-box ${markerStyleClass}">
            <i class="fa-solid ${iconClass}"></i>
          </div>
        </div>
      `;

      const customIcon = L.divIcon({
        className: 'gis-map-pin',
        html: markerHtml,
        iconSize: [32, 32],
        iconAnchor: [16, 16]
      });

      const marker = L.marker([eq.latitude, eq.longitude], { icon: customIcon }).addTo(mapInstance);

      // Map Callout Tooltip
      marker.bindPopup(`
        <div class="map-popup-callout">
          <div class="popup-head">
            <span class="mono" style="color:var(--text-muted);">#${eq.source_event_id}</span>
            <span class="popup-mag" style="color:${magColor}">Mag ${mag.toFixed(1)}</span>
          </div>
          <div class="popup-place">${escapeHTML(eq.place)}</div>
          <div style="font-size:12px; color:var(--text-secondary); line-height:1.45;">
            Depth: ${eq.depth_km} km | ${timeAgo(eq.event_time)}
          </div>
        </div>
      `, {
        closeButton: false,
        className: 'gis-popup-container'
      });

      // Clicking map marker automatically opens Incident Brief drawer & updates details
      marker.on('click', () => {
        selectEarthquakeAndOpenBrief(eq.source_event_id);
      });

      mapMarkerDict[eq.source_event_id] = { marker, lat: eq.latitude, lng: eq.longitude };

      // Auto-open popup on initial load for the single event in India
      setTimeout(() => {
        if (marker) marker.openPopup();
      }, 500);
    }
  });
}

function focusMapOnPin(eventId) {
  if (!mapInstance || !mapMarkerDict[eventId]) return;

  const item = mapMarkerDict[eventId];
  mapInstance.setView([item.lat, item.lng], 7, { animate: true });
  item.marker.openPopup();

  // Highlight selected pin
  document.querySelectorAll('.symbol-map-marker').forEach(el => el.style.transform = 'scale(1)');
  const target = document.getElementById(`marker-symbol-${eventId}`);
  if (target) {
    target.style.transform = 'scale(1.35)';
  }
}

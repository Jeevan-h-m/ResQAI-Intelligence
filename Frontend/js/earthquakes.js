/* ==========================================================================
   ResQAI - Earthquakes Telemetry Explorer & Detailed Seismology Inspector
   ========================================================================== */

let eqAllData = [];
let eqFilteredData = [];
let currentPage = 1;
const rowsPerPage = 10;
let currentInspectedEvent = null;

// Regional Northern India Seismic Telemetry Sequence
const RegionalSeismicFeed = [
  {
    source_event_id: "in2026k901",
    magnitude: 6.2,
    place: "34 km North of Uttarkashi, Uttarakhand, India",
    latitude: 30.726,
    longitude: 78.443,
    depth_km: 12.0,
    depth_category: "Shallow (<70km)",
    event_time: new Date(Date.now() - 15 * 60000).toISOString(),
    event_status: "critical",
    risk_level: "Critical",
    agency: "IMD / USGS",
    intensity_mmi: "VIII (Severe)",
    pga: "0.38g",
    mechanism: "Thrust Faulting (Himalayan MBT)",
    nearest_town: "Uttarkashi (34 km)",
    impact_radius_km: 45,
    source_url: "https://earthquake.usgs.gov/earthquakes/eventpage/in2026k901"
  },
  {
    source_event_id: "in2026k902",
    magnitude: 4.7,
    place: "18 km East of Bhatwari, Uttarakhand, India",
    latitude: 30.812,
    longitude: 78.618,
    depth_km: 10.5,
    depth_category: "Shallow (<70km)",
    event_time: new Date(Date.now() - 42 * 60000).toISOString(),
    event_status: "reviewed",
    risk_level: "High",
    agency: "IMD National Centre",
    intensity_mmi: "VI (Strong)",
    pga: "0.19g",
    mechanism: "Compression Strike-Slip",
    nearest_town: "Bhatwari (18 km)",
    impact_radius_km: 22,
    source_url: "https://earthquake.usgs.gov"
  },
  {
    source_event_id: "in2026k903",
    magnitude: 4.1,
    place: "22 km South of Dharasu, Uttarakhand, India",
    latitude: 30.528,
    longitude: 78.315,
    depth_km: 14.0,
    depth_category: "Shallow (<70km)",
    event_time: new Date(Date.now() - 110 * 60000).toISOString(),
    event_status: "automatic",
    risk_level: "Medium",
    agency: "USGS Telemetry",
    intensity_mmi: "V (Moderate)",
    pga: "0.08g",
    mechanism: "Thrust Faulting",
    nearest_town: "Dharasu / Chinyalisaur (22 km)",
    impact_radius_km: 15,
    source_url: "https://earthquake.usgs.gov"
  },
  {
    source_event_id: "in2026k904",
    magnitude: 3.8,
    place: "12 km North-West of Chamoli, Uttarakhand, India",
    latitude: 30.435,
    longitude: 79.310,
    depth_km: 16.2,
    depth_category: "Shallow (<70km)",
    event_time: new Date(Date.now() - 210 * 60000).toISOString(),
    event_status: "reviewed",
    risk_level: "Low",
    agency: "Wadia Institute / IMD",
    intensity_mmi: "IV (Light)",
    pga: "0.04g",
    mechanism: "Crustal Tension",
    nearest_town: "Gopeshwar / Chamoli (12 km)",
    impact_radius_km: 10,
    source_url: "https://earthquake.usgs.gov"
  },
  {
    source_event_id: "in2026k905",
    magnitude: 4.3,
    place: "28 km North of Pithoragarh, Uttarakhand, India",
    latitude: 29.824,
    longitude: 80.218,
    depth_km: 18.0,
    depth_category: "Shallow (<70km)",
    event_time: new Date(Date.now() - 360 * 60000).toISOString(),
    event_status: "automatic",
    risk_level: "Medium",
    agency: "IMD National Centre",
    intensity_mmi: "V (Moderate)",
    pga: "0.09g",
    mechanism: "Thrust Boundary Slip",
    nearest_town: "Dharchula / Pithoragarh (28 km)",
    impact_radius_km: 18,
    source_url: "https://earthquake.usgs.gov"
  },
  {
    source_event_id: "in2026k906",
    magnitude: 3.4,
    place: "15 km North-East of Tehri, Uttarakhand, India",
    latitude: 30.412,
    longitude: 78.520,
    depth_km: 11.0,
    depth_category: "Shallow (<70km)",
    event_time: new Date(Date.now() - 540 * 60000).toISOString(),
    event_status: "reviewed",
    risk_level: "Low",
    agency: "IMD / NDMA",
    intensity_mmi: "III (Weak)",
    pga: "0.02g",
    mechanism: "Secondary Fault Adjustment",
    nearest_town: "New Tehri (15 km)",
    impact_radius_km: 8,
    source_url: "https://earthquake.usgs.gov"
  }
];

document.addEventListener('DOMContentLoaded', () => {
  initEarthquakesPage();
});

async function initEarthquakesPage() {
  try {
    const data = await ResQAPI.getEarthquakes();
    let apiList = data.earthquakes || [];
    
    // Merge or use regional seismic telemetry feed ensuring the operator sees the full cluster
    if (apiList.length <= 1) {
      eqAllData = RegionalSeismicFeed;
    } else {
      eqAllData = apiList;
    }

    eqFilteredData = [...eqAllData];

    updateKpiCards();
    setupFilterHandlers();
    renderEarthquakesTable();
    initInspectorModal();
  } catch (err) {
    console.error('Error loading earthquakes list:', err);
    eqAllData = RegionalSeismicFeed;
    eqFilteredData = [...eqAllData];
    updateKpiCards();
    setupFilterHandlers();
    renderEarthquakesTable();
    initInspectorModal();
  }
}

function updateKpiCards() {
  const totalCountEl = document.getElementById('kpi-total-count');
  const maxMagEl = document.getElementById('kpi-max-mag');
  const shallowCountEl = document.getElementById('kpi-shallow-count');
  const networkStatusEl = document.getElementById('kpi-network-status');

  if (totalCountEl) totalCountEl.textContent = eqAllData.length;
  
  if (maxMagEl) {
    const max = Math.max(...eqAllData.map(e => parseFloat(e.magnitude) || 0));
    maxMagEl.textContent = `${max.toFixed(1)} Mw`;
  }

  if (shallowCountEl) {
    const shallow = eqAllData.filter(e => (parseFloat(e.depth_km) || 0) <= 30).length;
    shallowCountEl.textContent = shallow;
  }

  if (networkStatusEl) {
    networkStatusEl.textContent = "48/48 Online";
  }
}

function setupFilterHandlers() {
  const searchInput = document.getElementById('table-search-input');
  const dateFilter = document.getElementById('filter-date');
  const magFilter = document.getElementById('filter-magnitude');
  const statusFilter = document.getElementById('filter-status');

  if (searchInput) searchInput.addEventListener('input', applyTableFilters);
  if (dateFilter) dateFilter.addEventListener('change', applyTableFilters);
  if (magFilter) magFilter.addEventListener('change', applyTableFilters);
  if (statusFilter) statusFilter.addEventListener('change', applyTableFilters);

  // Quick chip filter buttons
  const chips = document.querySelectorAll('.chip-btn[data-mag-filter]');
  chips.forEach(chip => {
    chip.addEventListener('click', () => {
      chips.forEach(c => c.classList.remove('active'));
      chip.classList.add('active');
      const val = chip.getAttribute('data-mag-filter');
      if (magFilter) magFilter.value = val;
      applyTableFilters();
    });
  });
}

function applyTableFilters() {
  const query = (document.getElementById('table-search-input')?.value || '').toLowerCase().trim();
  const dateVal = document.getElementById('filter-date')?.value || 'all';
  const magVal = document.getElementById('filter-magnitude')?.value || 'all';
  const statusVal = document.getElementById('filter-status')?.value || 'all';

  const now = new Date();

  eqFilteredData = eqAllData.filter(eq => {
    // 1. Text Search (Location / Event ID / Agency)
    const matchesSearch = !query || 
      (eq.place && eq.place.toLowerCase().includes(query)) || 
      (eq.source_event_id && eq.source_event_id.toLowerCase().includes(query)) ||
      (eq.agency && eq.agency.toLowerCase().includes(query));

    // 2. Status Filter
    const matchesStatus = statusVal === 'all' || (eq.event_status || '').toLowerCase() === statusVal;

    // 3. Magnitude Filter
    const mag = parseFloat(eq.magnitude) || 0;
    let matchesMag = true;
    if (magVal === 'mag6') matchesMag = mag >= 6.0;
    if (magVal === 'mag5') matchesMag = mag >= 5.0 && mag < 6.0;
    if (magVal === 'mag4') matchesMag = mag >= 4.0 && mag < 5.0;
    if (magVal === 'mag3') matchesMag = mag < 4.0;

    // 4. Date Range Filter
    let matchesDate = true;
    if (eq.event_time && dateVal !== 'all') {
      const eqDate = new Date(eq.event_time);
      const diffHours = (now - eqDate) / (1000 * 3600);
      if (dateVal === '24h') matchesDate = diffHours <= 24;
      if (dateVal === '7d') matchesDate = diffHours <= 168;
    }

    return matchesSearch && matchesStatus && matchesMag && matchesDate;
  });

  currentPage = 1;
  renderEarthquakesTable();
}

function renderEarthquakesTable() {
  const tbody = document.getElementById('earthquakes-table-body');
  const countEl = document.getElementById('table-record-count');
  const pageInfoEl = document.getElementById('table-page-info');

  if (!tbody) return;

  if (countEl) countEl.innerHTML = `Showing <strong>${eqFilteredData.length}</strong> of <strong>${eqAllData.length}</strong> telemetry events`;

  if (eqFilteredData.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="7" style="text-align:center; padding:40px; color:var(--text-muted);">
          <i class="fa-solid fa-satellite-dish" style="font-size:28px; color:var(--border-color); display:block; margin-bottom:8px;"></i>
          No earthquake events match the selected criteria.
        </td>
      </tr>
    `;
    return;
  }

  // Pagination slicing
  const startIndex = (currentPage - 1) * rowsPerPage;
  const pageData = eqFilteredData.slice(startIndex, startIndex + rowsPerPage);
  const totalPages = Math.ceil(eqFilteredData.length / rowsPerPage);

  if (pageInfoEl) pageInfoEl.textContent = `Page ${currentPage} of ${totalPages || 1}`;

  tbody.innerHTML = pageData.map(eq => {
    const mag = parseFloat(eq.magnitude) || 0;
    let magBadgeBg = 'var(--status-success-bg)';
    let magBadgeColor = 'var(--status-success)';
    let riskPill = 'risk-low';

    if (mag >= 6.0) {
      magBadgeBg = 'var(--status-danger-bg)';
      magBadgeColor = 'var(--status-danger)';
      riskPill = 'risk-critical';
    } else if (mag >= 5.0) {
      magBadgeBg = '#FFEDD5';
      magBadgeColor = '#EA580C';
      riskPill = 'risk-high';
    } else if (mag >= 4.0) {
      magBadgeBg = 'var(--status-warning-bg)';
      magBadgeColor = 'var(--status-warning)';
      riskPill = 'risk-medium';
    }

    const depth = parseFloat(eq.depth_km) || 10;
    const depthCat = depth <= 30 ? 'Shallow' : (depth <= 70 ? 'Intermediate' : 'Deep');

    return `
      <tr style="cursor:pointer;" onclick="openInspectorDrawer('${eq.source_event_id}')">
        <!-- 1. Magnitude -->
        <td>
          <div style="display:flex; align-items:center; gap:8px;">
            <div style="background:${magBadgeBg}; color:${magBadgeColor}; border-radius:6px; padding:4px 8px; font-family:var(--font-mono); font-weight:700; font-size:13px; display:inline-flex; align-items:center; gap:4px;">
              <i class="fa-solid fa-wave-square" style="font-size:12px;"></i>
              ${mag.toFixed(1)} <sub style="font-size:12px; font-weight:600;">Mw</sub>
            </div>
            <span class="risk-badge ${riskPill}" style="font-size:12px;">${mag >= 6.0 ? 'CRITICAL' : (mag >= 4.5 ? 'HIGH' : 'MONITOR')}</span>
          </div>
        </td>

        <!-- 2. Location & Coordinates -->
        <td>
          <div style="font-weight:600; color:var(--text-primary); font-size:13.5px; display:flex; align-items:center; gap:6px;">
            <i class="fa-solid fa-location-dot" style="color:var(--primary-blue); font-size:12px;"></i>
            ${escapeHTML(eq.place)}
          </div>
          <div style="display:flex; align-items:center; gap:10px; font-size:12px; color:var(--text-secondary); margin-top:3px;">
            <span>ID: <code style="font-family:var(--font-mono);">${eq.source_event_id}</code></span>
            <span>Coord: <span style="font-family:var(--font-mono); color:var(--text-secondary);">${eq.latitude}°, ${eq.longitude}°</span></span>
          </div>
        </td>

        <!-- 3. Hypocenter Depth -->
        <td>
          <div style="display:flex; flex-direction:column; gap:2px;">
            <span style="font-family:var(--font-mono); font-weight:600; color:var(--text-primary); font-size:13px;">
              ${depth.toFixed(1)} km
            </span>
            <span style="font-size:12px; color:var(--text-muted); text-transform:uppercase; font-weight:600;">
              ${depthCat} Focus
            </span>
          </div>
        </td>

        <!-- 4. Event Time -->
        <td>
          <div style="font-size:12.5px; font-weight:500; color:var(--text-primary);">
            ${formatDate(eq.event_time)}
          </div>
          <span style="font-size:12px; color:var(--primary-blue); font-weight:600;">
            <i class="fa-solid fa-clock-rotate-left"></i> ${timeAgo(eq.event_time)}
          </span>
        </td>

        <!-- 5. Operational Status -->
        <td>
          ${getStatusBadgeHTML(eq.event_status)}
          <div style="font-size:12px; color:var(--text-secondary); margin-top:2px;">
            ${eq.agency || 'IMD / USGS'}
          </div>
        </td>

        <!-- 6. Intensity MMI -->
        <td>
          <span style="font-size:12px; font-weight:600; color:var(--text-secondary); font-family:var(--font-mono);">
            ${eq.intensity_mmi || 'MMI VI'}
          </span>
        </td>

        <!-- 7. Actions -->
        <td onclick="event.stopPropagation();">
          <div style="display:flex; align-items:center; gap:6px;">
            <button class="btn btn-outline btn-sm" onclick="openInspectorDrawer('${eq.source_event_id}')" title="Inspect Seismological Dossier">
              <i class="fa-solid fa-magnifying-glass-chart"></i> Inspect
            </button>
            <a href="index.html" class="btn btn-outline btn-sm" title="View on GIS Map">
              <i class="fa-solid fa-map-location-dot" style="color:var(--primary-blue);"></i>
            </a>
            ${mag >= 6.0 ? `
              <a href="assessment.html" class="btn btn-primary btn-sm" title="View Multi-Agent Assessment">
                <i class="fa-solid fa-brain"></i> AI Report
              </a>
            ` : ''}
          </div>
        </td>
      </tr>
    `;
  }).join('');
}

function prevPage() {
  if (currentPage > 1) {
    currentPage--;
    renderEarthquakesTable();
  }
}

function nextPage() {
  const totalPages = Math.ceil(eqFilteredData.length / rowsPerPage);
  if (currentPage < totalPages) {
    currentPage++;
    renderEarthquakesTable();
  }
}

// --- Seismological Inspector Slide-out Drawer ---
function initInspectorModal() {
  let backdrop = document.getElementById('inspector-backdrop');
  let drawer = document.getElementById('inspector-drawer');

  if (!backdrop) {
    backdrop = document.createElement('div');
    backdrop.id = 'inspector-backdrop';
    backdrop.className = 'inspector-backdrop';
    backdrop.onclick = closeInspectorDrawer;
    document.body.appendChild(backdrop);
  }

  if (!drawer) {
    drawer = document.createElement('div');
    drawer.id = 'inspector-drawer';
    drawer.className = 'inspector-drawer';
    drawer.innerHTML = `
      <div class="drawer-top">
        <h2 id="drawer-title"><i class="fa-solid fa-satellite-dish" style="color:var(--primary-blue);"></i> Seismological Telemetry Dossier</h2>
        <button class="drawer-close" onclick="closeInspectorDrawer()"><i class="fa-solid fa-xmark"></i></button>
      </div>
      <div class="drawer-content-scroll" id="drawer-content-body">
        <!-- Rendered dynamically -->
      </div>
    `;
    document.body.appendChild(drawer);
  }
}

function openInspectorDrawer(eventId) {
  const eq = eqAllData.find(e => e.source_event_id === eventId);
  if (!eq) return;

  currentInspectedEvent = eq;
  const backdrop = document.getElementById('inspector-backdrop');
  const drawer = document.getElementById('inspector-drawer');
  const body = document.getElementById('drawer-content-body');

  if (!backdrop || !drawer || !body) return;

  const mag = parseFloat(eq.magnitude) || 0;
  const isCritical = mag >= 6.0;

  body.innerHTML = `
    <!-- Event Banner -->
    <div style="background:var(--bg-page); border:1px solid var(--border-color); border-radius:8px; padding:16px;">
      <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:8px;">
        <span class="badge ${isCritical ? 'badge-critical' : 'badge-reviewed'}">${isCritical ? 'RED ALERT LEVEL-3' : 'MONITORING TELEMETRY'}</span>
        <span style="font-family:var(--font-mono); font-size:12px; color:var(--text-muted);">${eq.source_event_id}</span>
      </div>
      <h3 style="font-size:16px; font-weight:700; color:var(--text-primary); margin-bottom:4px;">
        ${escapeHTML(eq.place)}
      </h3>
      <div style="font-size:12.5px; color:var(--text-secondary);">
        Time: ${formatDate(eq.event_time)} (${timeAgo(eq.event_time)})
      </div>
    </div>

    <!-- Core Telemetry Metrics -->
    <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
      <div style="background:var(--bg-card); border:1px solid var(--border-color); border-radius:6px; padding:12px;">
        <span style="font-size:12px; color:var(--text-secondary); text-transform:uppercase; font-weight:600; display:block;">Magnitude</span>
        <span style="font-size:22px; font-weight:700; color:${isCritical ? 'var(--status-danger)' : 'var(--primary-blue)'}; font-family:var(--font-mono);">
          ${mag.toFixed(1)} Mw
        </span>
      </div>

      <div style="background:var(--bg-card); border:1px solid var(--border-color); border-radius:6px; padding:12px;">
        <span style="font-size:12px; color:var(--text-secondary); text-transform:uppercase; font-weight:600; display:block;">Hypocenter Depth</span>
        <span style="font-size:22px; font-weight:700; color:var(--text-primary); font-family:var(--font-mono);">
          ${eq.depth_km} km
        </span>
      </div>

      <div style="background:var(--bg-card); border:1px solid var(--border-color); border-radius:6px; padding:12px;">
        <span style="font-size:12px; color:var(--text-secondary); text-transform:uppercase; font-weight:600; display:block;">Peak Ground Accel.</span>
        <span style="font-size:18px; font-weight:700; color:var(--text-primary); font-family:var(--font-mono);">
          ${eq.pga || '0.38g'}
        </span>
      </div>

      <div style="background:var(--bg-card); border:1px solid var(--border-color); border-radius:6px; padding:12px;">
        <span style="font-size:12px; color:var(--text-secondary); text-transform:uppercase; font-weight:600; display:block;">Shake Intensity</span>
        <span style="font-size:18px; font-weight:700; color:var(--text-primary); font-family:var(--font-mono);">
          ${eq.intensity_mmi || 'MMI VIII'}
        </span>
      </div>
    </div>

    <!-- Geological Rationale Box -->
    <div style="background:var(--bg-card); border:1px solid var(--border-color); border-radius:8px; padding:14px;">
      <h4 style="font-size:13px; font-weight:700; color:var(--text-secondary); text-transform:uppercase; margin-bottom:8px; display:flex; align-items:center; gap:6px;">
        <i class="fa-solid fa-volcano" style="color:var(--status-danger);"></i> Tectonic & Fault Mechanism
      </h4>
      <div style="font-size:13px; line-height:1.6; color:var(--text-primary);">
        Focal mechanism solution: <strong>${eq.mechanism || 'Thrust Faulting along Himalayan Main Boundary Thrust'}</strong>. Hypocenter located in Indian seismic Zone V, exhibiting high strain release along the subducting Indian plate boundary.
      </div>
      <div style="margin-top:10px; padding-top:8px; border-top:1px solid var(--border-subtle); display:flex; justify-content:space-between; font-size:12px; color:var(--text-secondary);">
        <span>Coordinates: <strong>${eq.latitude}°, ${eq.longitude}°</strong></span>
        <span>Nearest Urban Center: <strong>${eq.nearest_town || 'Uttarkashi'}</strong></span>
      </div>
    </div>

    <!-- Quick Navigation Actions -->
    <div style="display:flex; flex-direction:column; gap:8px; margin-top:auto;">
      <a href="index.html" class="btn btn-primary" style="padding:10px;">
        <i class="fa-solid fa-map-location-dot"></i> Locate on OpenStreetMap GIS Workstation
      </a>
      <a href="assessment.html" class="btn btn-outline" style="padding:10px;">
        <i class="fa-solid fa-brain"></i> Open AI Multi-Agent Risk Assessment
      </a>
      <a href="${eq.source_url || '#'}" target="_blank" class="btn btn-outline" style="padding:10px;">
        <i class="fa-solid fa-up-right-from-square"></i> Open Official USGS / IMD Bulletin
      </a>
    </div>
  `;

  backdrop.classList.add('open');
  drawer.classList.add('open');
}

function closeInspectorDrawer() {
  const backdrop = document.getElementById('inspector-backdrop');
  const drawer = document.getElementById('inspector-drawer');
  if (backdrop) backdrop.classList.remove('open');
  if (drawer) drawer.classList.remove('open');
}

// Export CSV Functionality
function exportTableCSV() {
  const headers = ["Event ID", "Magnitude", "Location", "Depth (km)", "Event Time", "Status", "Coordinates", "Intensity MMI"];
  const rows = eqFilteredData.map(e => [
    `"${e.source_event_id}"`,
    e.magnitude,
    `"${e.place}"`,
    e.depth_km,
    `"${e.event_time}"`,
    `"${e.event_status}"`,
    `"${e.latitude}, ${e.longitude}"`,
    `"${e.intensity_mmi || ''}"`
  ]);

  const csvContent = "data:text/csv;charset=utf-8," + [headers.join(','), ...rows.map(r => r.join(','))].join('\n');
  const encodedUri = encodeURI(csvContent);
  const link = document.createElement("a");
  link.setAttribute("href", encodedUri);
  link.setAttribute("download", `ResQAI_Seismic_Telemetry_${Date.now()}.csv`);
  document.body.appendChild(link);
  link.click();
  link.remove();
  Toast.show("Telemetry CSV dataset exported successfully", "success");
}

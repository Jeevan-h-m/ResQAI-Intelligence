/* ==========================================================================
   ResQAI - GIS Operations Center Workstation Controller
   ========================================================================== */

let dashboardEarthquakes = [];
let dashboardAssessments = [];
let selectedEventId = null;

document.addEventListener('DOMContentLoaded', () => {
  initWorkstationDashboard();
});

async function initWorkstationDashboard() {
  // Only run workstation initialization on pages that host the workstation map.
  if (!document.getElementById('permanent-full-map')) return;

  try {
    const [eqData, assData] = await Promise.all([
      ResQAPI.getEarthquakes(),
      ResQAPI.getAssessments()
    ]);

    dashboardEarthquakes = eqData.earthquakes || [];
    dashboardAssessments = assData.assessments || [];

    // 1. Render Topbar Status Items
    renderTopbarStatus(dashboardEarthquakes, dashboardAssessments);

    // 2. Render Left Drawer Panes (Overview metrics, Live Feed, AI Assessments)
    renderOverviewMetricsPane(dashboardEarthquakes, dashboardAssessments);
    renderLiveFeedPane(dashboardEarthquakes);
    renderAIAssessmentsPane(dashboardAssessments);

    // 3. Initialize Permanent Full-Height Map on Right Side (Top to Bottom)
    initMapComponent('permanent-full-map', dashboardEarthquakes);

    // 4. Default Select First Earthquake & Open Live Feed / Brief Tab
    if (dashboardEarthquakes.length > 0) {
      selectEarthquakeAndOpenBrief(dashboardEarthquakes[0].source_event_id);
    }

  } catch (err) {
    console.error('Workstation initialization error:', err);
    Toast.show(
      'Unable to load live backend data. Check the API connection.',
      'info'
    );
  }
}


// Render Topbar Status
function renderTopbarStatus(earthquakes, assessments) {
  const activeEl = document.getElementById('top-active-count');
  const highestEl = document.getElementById('top-highest-mag');

  if (activeEl) activeEl.textContent = earthquakes.length;

  if (highestEl && earthquakes.length > 0) {
    const maxMag = Math.max(...earthquakes.map(e => parseFloat(e.magnitude) || 0));
    highestEl.textContent = maxMag.toFixed(1) + ' Mw';
  }
}

/**
 * Expandable Drawer Tab Switcher
 * Expands the information drawer towards its right side (between sidebar and map)
 */
function openDrawerTab(tabId, navBtnEl) {
  const drawer = document.getElementById('expandable-drawer-panel');
  if (drawer) {
    drawer.classList.remove('collapsed');
  }

  // Update nav button active states
  if (navBtnEl) {
    document.querySelectorAll('.left-nav-sidebar .nav-btn').forEach(btn => btn.classList.remove('active'));
    navBtnEl.classList.add('active');
  }

  // Show target tab pane
  document.querySelectorAll('.drawer-body-content .tab-pane').forEach(pane => pane.classList.remove('active'));
  const targetPane = document.getElementById(`pane-${tabId}`);
  if (targetPane) {
    targetPane.classList.add('active');
  }

  // Update drawer header title
  const drawerTitleEl = document.getElementById('drawer-active-title');
  if (drawerTitleEl) {
    const titleText = tabId === 'feed' ? 'Live Telemetry Feed' :
      tabId === 'brief' ? 'Incident Operational Brief' :
        tabId === 'assessment' ? 'AI Risk Reports' :
          tabId === 'overview' ? 'Overview Metrics' : 'Workstation Config';
    const iconClass = tabId === 'feed' ? 'fa-rss' :
      tabId === 'brief' ? 'fa-file-waveform' :
        tabId === 'assessment' ? 'fa-brain' :
          tabId === 'overview' ? 'fa-chart-pie' : 'fa-sliders';

    drawerTitleEl.innerHTML = `<i class="fa-solid ${iconClass}"></i> ${titleText}`;
  }
}

function closeDrawer() {
  const drawer = document.getElementById('expandable-drawer-panel');
  if (drawer) {
    drawer.classList.add('collapsed');
  }
  document.querySelectorAll('.left-nav-sidebar .nav-btn').forEach(btn => btn.classList.remove('active'));
}

// Render Left Drawer Overview Pane
function renderOverviewMetricsPane(earthquakes, assessments) {
  const countMajor = earthquakes.filter(e => parseFloat(e.magnitude) >= 6.0).length;
  const countMod = earthquakes.filter(e => parseFloat(e.magnitude) >= 5.0 && parseFloat(e.magnitude) < 6.0).length;
  const countLight = earthquakes.filter(e => parseFloat(e.magnitude) >= 4.0 && parseFloat(e.magnitude) < 5.0).length;
  const countMinor = earthquakes.filter(e => parseFloat(e.magnitude) < 4.0).length;
  const total = earthquakes.length || 1;

  setMetricBar('bar-major', 'pct-major', countMajor, total);
  setMetricBar('bar-mod', 'pct-mod', countMod, total);
  setMetricBar('bar-light', 'pct-light', countLight, total);
  setMetricBar('bar-minor', 'pct-minor', countMinor, total);

  const meanDepth = (earthquakes.reduce((acc, e) => acc + (parseFloat(e.depth_km) || 0), 0) / total).toFixed(1);
  const depthEl = document.getElementById('metric-depth-val');
  if (depthEl) depthEl.textContent = `${meanDepth} km`;
}

function setMetricBar(barId, pctId, count, total) {
  const bar = document.getElementById(barId);
  const pctEl = document.getElementById(pctId);
  const pct = Math.round((count / total) * 100);

  if (bar) bar.style.width = `${pct}%`;
  if (pctEl) pctEl.textContent = `${count} (${pct}%)`;
}

// Render Left Drawer Live Feed Pane
function renderLiveFeedPane(earthquakes) {
  const container = document.getElementById('drawer-live-feed-list');
  if (!container) return;

  if (earthquakes.length === 0) {
    container.innerHTML = `<div style="padding:10px; color:var(--text-muted);">No active telemetry events.</div>`;
    return;
  }

  container.innerHTML = earthquakes.map(eq => {
    const mag = parseFloat(eq.magnitude) || 0;
    let magClass = 'mag-green';
    if (mag >= 6.0) magClass = 'mag-red';
    else if (mag >= 5.0) magClass = 'mag-orange';
    else if (mag >= 4.0) magClass = 'mag-yellow';

    const isSelected = selectedEventId === eq.source_event_id ? 'selected' : '';

    return `
      <div class="feed-card-compact ${isSelected}" id="drawer-feed-${eq.source_event_id}" onclick="selectEarthquakeAndOpenBrief('${eq.source_event_id}')">
        <div class="feed-mag-badge ${magClass}">${mag.toFixed(1)}</div>
        <div class="feed-item-info">
          <div class="feed-item-place">${escapeHTML(eq.place)}</div>
          <div style="font-size:12px; color:var(--text-secondary); line-height:1.4;">
            Depth: ${eq.depth_km} km | ${timeAgo(eq.event_time)}
          </div>
        </div>
        <div>${getStatusBadgeHTML(eq.event_status)}</div>
      </div>
    `;
  }).join('');
}

// Render Left Drawer AI Assessments Pane
function renderAIAssessmentsPane(assessments) {
  const container = document.getElementById('drawer-ai-assessments-list');
  if (!container) return;

  container.innerHTML = assessments.map(ass => {
    const mag = parseFloat(ass.magnitude) || 0;
    const riskInfo = getRiskLevel(mag, 15);

    return `
      <div class="brief-box-card" style="margin-bottom:8px;">
        <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:4px;">
          <span class="risk-badge ${riskInfo.css}">${riskInfo.level} Risk</span>
          <span style="font-size:12px; color:var(--text-secondary);">ID: <code>${ass.event_id || 'USGS'}</code></span>
        </div>
        <strong style="font-size:13px; color:var(--text-primary); display:block; margin-bottom:4px;">${escapeHTML(ass.assessment)}</strong>
        <p style="font-size:12.5px; color:var(--text-secondary); line-height:1.5; margin-bottom:6px;">${escapeHTML(ass.reason)}</p>
        <div style="font-size:12px; font-weight:600; color:var(--primary-blue);">
          <i class="fa-solid fa-angles-right"></i> ${escapeHTML(ass.next_action)}
        </div>
      </div>
    `;
  }).join('');
}

/**
 * UNIFIED SELECTION HANDLER
 * Clicking a map marker OR a live feed item:
 * - Centers map on marker,
 * - Opens/expands the Incident Brief tab in the drawer,
 * - Updates Incident Brief operational text, risk level, actions checklist, and AI assessment.
 */
function selectEarthquakeAndOpenBrief(eventId) {
  const eq = dashboardEarthquakes.find(e => e.source_event_id === eventId) || dashboardEarthquakes[0];
  if (!eq) return;

  selectedEventId = eq.source_event_id;

  // 1. Highlight live feed item
  document.querySelectorAll('.feed-card-compact').forEach(item => item.classList.remove('selected'));
  const feedItem = document.getElementById(`drawer-feed-${eventId}`);
  if (feedItem) feedItem.classList.add('selected');

  // 2. Center map & highlight marker pin
  focusMapOnPin(eventId);

  // 3. Update Incident Brief Text
  const { briefText, actions } = generateSituationBrief(eq);
  const riskInfo = getRiskLevel(eq.magnitude, eq.depth_km);

  const riskBadgeEl = document.getElementById('drawer-brief-risk');
  const briefTextEl = document.getElementById('drawer-brief-text');
  const locEl = document.getElementById('drawer-brief-loc');
  const magEl = document.getElementById('drawer-brief-mag');
  const depthEl = document.getElementById('drawer-brief-depth');
  const timeEl = document.getElementById('drawer-brief-time');
  const statusEl = document.getElementById('drawer-brief-status');
  const actionsEl = document.getElementById('drawer-brief-actions');

  if (riskBadgeEl) {
    riskBadgeEl.className = `risk-badge ${riskInfo.css}`;
    riskBadgeEl.textContent = `${riskInfo.level} Risk`;
  }

  if (briefTextEl) briefTextEl.textContent = briefText;
  if (locEl) locEl.textContent = eq.place || 'Unknown Location';
  if (magEl) magEl.innerHTML = `<strong>${eq.magnitude}</strong> Mw`;
  if (depthEl) depthEl.textContent = `${eq.depth_km} km`;
  if (timeEl) timeEl.textContent = formatDate(eq.event_time);
  if (statusEl) statusEl.innerHTML = getStatusBadgeHTML(eq.event_status);

  if (actionsEl) {
    actionsEl.innerHTML = actions.map(act => `
      <div style="display:flex; align-items:flex-start; gap:6px; font-size:12px; line-height:1.45; background:var(--bg-card); padding:6px 10px; border:1px solid var(--border-subtle); border-radius:4px;">
        <i class="fa-solid fa-circle-check" style="color:var(--primary-blue); font-size:12px; margin-top:2px;"></i>
        <span>${escapeHTML(act)}</span>
      </div>
    `).join('');
  }

  // 4. Open Incident Brief tab in drawer
  openDrawerTab('brief', document.getElementById('nav-btn-brief'));
}

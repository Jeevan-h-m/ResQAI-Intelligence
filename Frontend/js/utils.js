/* ==========================================================================
   ResQAI - Utility Helpers, Situation Summary Generator & Mock Dataset
   ========================================================================== */

// --- Toast Notification Manager ---
const Toast = {
  show(message, type = 'info', duration = 3500) {
    let container = document.getElementById('toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toast-container';
      container.style.cssText = 'position:fixed; bottom:20px; right:20px; z-index:9999; display:flex; flex-direction:column; gap:8px;';
      document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.style.cssText = `
      background: #FFFFFF;
      border: 1px solid #E2E8F0;
      border-left: 4px solid ${type === 'danger' ? '#DC2626' : type === 'warning' ? '#F59E0B' : type === 'success' ? '#16A34A' : '#2563EB'};
      padding: 12px 16px;
      border-radius: 6px;
      box-shadow: 0 4px 12px rgba(0,0,0,0.08);
      font-size: 13px;
      color: #0F172A;
      display: flex;
      align-items: center;
      gap: 10px;
      min-width: 280px;
      max-width: 400px;
      transition: all 0.2s ease;
    `;

    const icon = type === 'danger' ? 'fa-triangle-exclamation' : type === 'warning' ? 'fa-circle-exclamation' : type === 'success' ? 'fa-circle-check' : 'fa-circle-info';
    toast.innerHTML = `
      <i class="fa-solid ${icon}" style="color:${type === 'danger' ? '#DC2626' : type === 'warning' ? '#F59E0B' : type === 'success' ? '#16A34A' : '#2563EB'}; font-size:16px;"></i>
      <span style="flex:1;">${escapeHTML(message)}</span>
      <i class="fa-solid fa-xmark" style="cursor:pointer; color:#94A3B8;" onclick="this.parentElement.remove()"></i>
    `;

    container.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = '0';
      setTimeout(() => toast.remove(), 200);
    }, duration);
  }
};

// --- HTML Escaping for Safety ---
function escapeHTML(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

// --- Status Badge Generator ---
function getStatusBadgeHTML(status) {
  const norm = (status || 'pending').toLowerCase();
  if (norm === 'reviewed') {
    return `<span class="badge badge-reviewed"><i class="fa-solid fa-check"></i> Reviewed</span>`;
  } else if (norm === 'automatic') {
    return `<span class="badge badge-automatic"><i class="fa-solid fa-robot"></i> Automatic</span>`;
  } else if (norm === 'critical') {
    return `<span class="badge badge-critical"><i class="fa-solid fa-fire"></i> Critical</span>`;
  } else {
    return `<span class="badge badge-pending"><i class="fa-solid fa-clock"></i> Pending</span>`;
  }
}

// --- Risk Level Calculator ---
function getRiskLevel(magnitude, depth) {
  const mag = parseFloat(magnitude) || 0;
  const dp = parseFloat(depth) || 0;

  if (mag >= 6.0 || (mag >= 5.5 && dp < 20)) return { level: 'Critical', css: 'risk-critical' };
  if (mag >= 5.0) return { level: 'High', css: 'risk-high' };
  if (mag >= 4.0) return { level: 'Medium', css: 'risk-medium' };
  return { level: 'Low', css: 'risk-low' };
}

// --- Operational Situation Summary Briefing Generator ---
function generateSituationBrief(eq) {
  if (!eq || typeof eq !== 'object') {
    return {
      briefText: 'Situation brief unavailable: no seismic event data provided.',
      actions: ['Awaiting backend earthquake and assessment data'],
      risk: 'Unavailable'
    };
  }

  const hasMag = eq.magnitude !== null && eq.magnitude !== undefined && !Number.isNaN(Number(eq.magnitude));
  const hasDepth = eq.depth_km !== null && eq.depth_km !== undefined && !Number.isNaN(Number(eq.depth_km));
  const magText = hasMag ? `M${Number(eq.magnitude).toFixed(1)}` : 'magnitude unavailable';
  const placeText = eq.place ? String(eq.place) : 'location unavailable';
  const depthText = hasDepth ? `${Number(eq.depth_km).toFixed(1)} km` : 'depth unavailable';
  const sourceText = eq.data_source ? `Source: ${eq.data_source}. ` : '';

  const briefText = eq.assessment
    ? `${sourceText}${eq.assessment} — ${magText} near ${placeText} (depth: ${depthText}). ${eq.reason || ''}`.trim()
    : `${sourceText}Seismic event ${magText} recorded near ${placeText} (depth: ${depthText}). Rule-based impact assessment is pending or unavailable.`;

  const actions = [];
  if (eq.next_action) {
    actions.push(String(eq.next_action));
  } else {
    actions.push('Awaiting verified backend assessment and human operator review');
  }

  const riskInfo = hasMag ? getRiskLevel(eq.magnitude, eq.depth_km) : { level: 'Unavailable' };
  return { briefText, actions, risk: riskInfo.level };
}

// --- Date & Relative Time Formatters ---
function formatDate(dateString) {
  if (!dateString) return 'Just now';
  const d = new Date(dateString);
  if (isNaN(d.getTime())) return dateString;
  return d.toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: true
  });
}

function timeAgo(dateString) {
  if (!dateString) return 'Recent';
  const d = new Date(dateString);
  if (isNaN(d.getTime())) return 'Recently';

  const seconds = Math.floor((new Date() - d) / 1000);
  if (seconds < 60) return 'Just now';
  let interval = Math.floor(seconds / 3600);
  if (interval >= 1) return interval + (interval === 1 ? ' hour ago' : ' hours ago');
  interval = Math.floor(seconds / 60);
  return interval + ' mins ago';
}

// --- Explicit Simulated Drill Fixture (only used if offline simulation is requested) ---
const SimulatedDrillFallback = {
  dataset_label: "SIMULATED_DRILL_NOT_LIVE",
  earthquakes: [],
  assessments: []
};

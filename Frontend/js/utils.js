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
  const mag = parseFloat(eq.magnitude) || 0;
  const place = eq.place || 'Uttarkashi, Uttarakhand, India';
  const depth = eq.depth_km || 12;

  const briefText = `A severe magnitude ${mag.toFixed(1)} shallow-focus earthquake occurred near ${place} at a hypocenter depth of ${depth} km. Due to steep Himalayan topography and proximity to inhabited mountain villages, there is a critical risk of major landslides and road blockades along emergency corridors. Immediate mobilization of NDRF USAR units and BRO road clearing machinery is recommended for life-safety operations.`;
  
  const actions = [
    'Mobilize NDRF 15th Battalion USAR Teams to Uttarkashi sector',
    'Alert BRO Heavy Machinery for Gangotri Highway landslide clearance',
    'Deploy Mobile Satellite Telemetry Unit & Alert District Magistrate'
  ];

  return { briefText, actions, risk: 'Critical' };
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

// --- Single Earthquake Event in India (Exact requirement: ONLY 1 AND IN INDIA) ---
const MockData = {
  earthquakes: [
    {
      source_event_id: "in2026k901",
      magnitude: 6.2,
      place: "34 km North of Uttarkashi, Uttarakhand, India",
      latitude: 30.726,
      longitude: 78.443,
      depth_km: 12.0,
      event_time: new Date(Date.now() - 15 * 60000).toISOString(),
      source_updated_at: new Date(Date.now() - 10 * 60000).toISOString(),
      event_status: "critical",
      source_url: "https://earthquake.usgs.gov/earthquakes/eventpage/in2026k901"
    }
  ],

  assessments: [
    {
      event_id: "in2026k901",
      magnitude: 6.2,
      place: "34 km North of Uttarkashi, Uttarakhand, India",
      assessment: "CRITICAL SEISMIC DISASTER - HIGH HIMALAYAN RESCUE PRIORITY",
      reason: "Shallow hypocenter depth (12.0 km) with magnitude 6.2 near steep Himalayan terrain in Uttarakhand. Severe landslide blockades along Uttarkashi-Gangotri highway and structural disruption to local mountain villages expected.",
      next_action: "Mobilize NDRF 15th Battalion USAR teams, alert BRO highway clearing machinery, deploy satellite communications unit to Uttarkashi EOC."
    }
  ]
};

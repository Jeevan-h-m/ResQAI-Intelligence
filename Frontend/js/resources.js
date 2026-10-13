/* ==========================================================================
   ResQAI - Resource Intelligence & Emergency Operations Controller
   ========================================================================== */

const MockResources = {
  hospitals: [
    { name: "Apex Trauma & Disaster Care", location: "Sector 4, Central District", beds: 42, status: "Available", contact: "+91 1800-112-9901" },
    { name: "National Institute of Emergency Medicine", location: "North Corridor", beds: 8, status: "Near Capacity", contact: "+91 1800-112-9902" },
    { name: "St. Jude Relief Field Hospital", location: "Eastern Zone", beds: 85, status: "Available", contact: "+91 1800-112-9903" }
  ],
  reliefCenters: [
    { name: "NDRF Forward Logistics Hub #1", items: "12,400 Food Packs, Clean Water Purifiers", status: "Operational" },
    { name: "Air Force Base Shelter Alpha", items: "3,500 Emergency Tents, Field Generators", status: "Operational" }
  ]
};

document.addEventListener('DOMContentLoaded', () => {
  initResourcesPage();
});

function initResourcesPage() {
  renderHospitals();
  renderReliefCenters();
}

function renderHospitals() {
  const container = document.getElementById('hospitals-list');
  if (!container) return;

  container.innerHTML = MockResources.hospitals.map(h => {
    const isAvailable = h.status === 'Available';
    const badgeClass = isAvailable ? 'badge-reviewed' : 'badge-automatic';
    
    return `
      <div class="eq-card">
        <div style="width: 44px; height: 44px; border-radius: 8px; background: rgba(59,130,246,0.12); color: var(--accent-blue); display:flex; align-items:center; justify-content:center; font-size: 1.2rem;">
          <i class="fa-solid fa-hospital"></i>
        </div>
        <div class="eq-details-col">
          <h4 class="eq-place">${escapeHTML(h.name)}</h4>
          <div class="eq-meta-info">
            <span class="eq-meta-item"><i class="fa-solid fa-location-dot"></i> ${escapeHTML(h.location)}</span>
            <span class="eq-meta-item"><i class="fa-solid fa-bed"></i> ${h.beds} Emergency ICU Beds</span>
          </div>
        </div>
        <div class="eq-status-col">
          <span class="badge ${badgeClass}"><span class="badge-dot"></span>${h.status}</span>
          <a href="tel:${h.contact}" class="btn btn-outline btn-sm">
            <i class="fa-solid fa-phone"></i> ${h.contact}
          </a>
        </div>
      </div>
    `;
  }).join('');
}

function renderReliefCenters() {
  const container = document.getElementById('relief-centers-list');
  if (!container) return;

  container.innerHTML = MockResources.reliefCenters.map(r => {
    return `
      <div class="eq-card">
        <div style="width: 44px; height: 44px; border-radius: 8px; background: rgba(16,185,129,0.12); color: var(--status-success); display:flex; align-items:center; justify-content:center; font-size: 1.2rem;">
          <i class="fa-solid fa-boxes-stacked"></i>
        </div>
        <div class="eq-details-col">
          <h4 class="eq-place">${escapeHTML(r.name)}</h4>
          <div class="eq-meta-info">
            <span class="eq-meta-item"><i class="fa-solid fa-cubes"></i> Stock: ${escapeHTML(r.items)}</span>
          </div>
        </div>
        <div class="eq-status-col">
          <span class="badge badge-reviewed"><span class="badge-dot"></span>${r.status}</span>
          <button class="btn btn-primary btn-sm" onclick="Toast.show('Dispatch request sent to logistics manager', 'success')">
            <i class="fa-solid fa-truck-ramp-box"></i> Request Dispatch
          </button>
        </div>
      </div>
    `;
  }).join('');
}

function generateDisasterChecklist() {
  const output = document.getElementById('ai-checklist-output');
  if (!output) return;

  output.innerHTML = `
    <div style="background: rgba(11,18,32,0.8); border: 1px solid var(--card-border-glow); padding: 18px; border-radius: var(--border-radius-sm); margin-top: 14px;">
      <h4 style="color: var(--accent-blue); font-size: 0.95rem; margin-bottom: 10px;"><i class="fa-solid fa-list-check"></i> Immediate Seismic Action Protocol</h4>
      <ul style="list-style: none; padding-left: 0; display: flex; flex-direction: column; gap: 8px; font-size: 13px; color: #D1D5DB;">
        <li><i class="fa-solid fa-square-check" style="color:var(--status-success); margin-right:8px;"></i> <strong>Drop, Cover & Hold On:</strong> Seek shelter under heavy furniture away from exterior glass.</li>
        <li><i class="fa-solid fa-square-check" style="color:var(--status-success); margin-right:8px;"></i> <strong>Utility Shutdown:</strong> Cut main electrical breaker & LPG gas lines to prevent fire outbreaks.</li>
        <li><i class="fa-solid fa-square-check" style="color:var(--status-success); margin-right:8px;"></i> <strong>Communication Line:</strong> Keep phone lines clear for 112 emergency calls; use SMS/satellite data.</li>
      </ul>
    </div>
  `;
  Toast.show('Generated AI Safety Protocol', 'info');
}

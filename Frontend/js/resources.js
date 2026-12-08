/* ==========================================================================
   ResQAI - Resource Intelligence & Emergency Operations Controller
   Loads real Digital Twin inventory and locations from backend APIs.
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  initResourcesPage();
});

async function initResourcesPage() {
  const hospitalsContainer = document.getElementById('hospitals-list');
  const reliefContainer = document.getElementById('relief-centers-list');

  try {
    const [locData, resData] = await Promise.all([
      ResQAPI.getDigitalTwinLocations(),
      ResQAPI.getDigitalTwinResources(),
    ]);

    const locations = Array.isArray(locData.locations) ? locData.locations : [];
    const resources = Array.isArray(resData.resources) ? resData.resources : [];
    const requirements = Array.isArray(resData.resource_requirements) ? resData.resource_requirements : [];

    renderLocationsInventory(hospitalsContainer, locations);
    renderResourcesAndRequirements(reliefContainer, resources, requirements);
  } catch (err) {
    console.error('Failed to load Digital Twin resources:', err);
    if (hospitalsContainer) {
      hospitalsContainer.innerHTML = `
        <div class="empty-state">
          <p class="empty-state-text">Backend unavailable: cannot load Digital Twin locations (${escapeHTML(err.message)}).</p>
        </div>`;
    }
    if (reliefContainer) {
      reliefContainer.innerHTML = `
        <div class="empty-state">
          <p class="empty-state-text">Backend unavailable: cannot load configured resource inventory.</p>
        </div>`;
    }
  }
}

function renderLocationsInventory(container, locations) {
  if (!container) return;
  if (locations.length === 0) {
    container.innerHTML = `<div class="empty-state"><p class="empty-state-text">No Digital Twin locations configured.</p></div>`;
    return;
  }

  container.innerHTML = locations.map(loc => {
    const isOperational = loc.status === 'operational';
    const badgeClass = isOperational ? 'badge-reviewed' : 'badge-pending';
    return `
      <div class="eq-card">
        <div style="width: 44px; height: 44px; border-radius: 8px; background: rgba(59,130,246,0.12); color: var(--accent-blue); display:flex; align-items:center; justify-content:center; font-size: 1.2rem;">
          <i class="fa-solid fa-location-dot"></i>
        </div>
        <div class="eq-details-col">
          <h4 class="eq-place">${escapeHTML(loc.name)} <span class="mono" style="font-size:12px; color:var(--text-secondary);">(${escapeHTML(loc.location_id)})</span></h4>
          <div class="eq-meta-info">
            <span class="eq-meta-item"><i class="fa-solid fa-tag"></i> ${escapeHTML(loc.location_type)}</span>
            <span class="eq-meta-item"><i class="fa-solid fa-compass"></i> ${Number(loc.latitude).toFixed(4)}, ${Number(loc.longitude).toFixed(4)}</span>
          </div>
        </div>
        <div class="eq-status-col">
          <span class="badge ${badgeClass}"><span class="badge-dot"></span>${escapeHTML(loc.status)}</span>
        </div>
      </div>
    `;
  }).join('');
}

function renderResourcesAndRequirements(container, resources, requirements) {
  if (!container) return;
  if (resources.length === 0 && requirements.length === 0) {
    container.innerHTML = `<div class="empty-state"><p class="empty-state-text">No resources or demand requirements configured.</p></div>`;
    return;
  }

  const resHtml = resources.map(r => {
    const badgeClass = r.status === 'available' ? 'badge-reviewed' : 'badge-pending';
    return `
      <div class="eq-card">
        <div style="width: 44px; height: 44px; border-radius: 8px; background: rgba(16,185,129,0.12); color: var(--status-success); display:flex; align-items:center; justify-content:center; font-size: 1.2rem;">
          <i class="fa-solid fa-truck-medical"></i>
        </div>
        <div class="eq-details-col">
          <h4 class="eq-place">${escapeHTML(r.resource_type)} <span class="mono" style="font-size:12px; color:var(--text-secondary);">(${escapeHTML(r.resource_id)} @ ${escapeHTML(r.location_id)})</span></h4>
          <div class="eq-meta-info">
            <span class="eq-meta-item"><i class="fa-solid fa-cubes"></i> Available: <strong>${r.available_quantity}</strong> ${escapeHTML(r.unit)}</span>
            <span class="eq-meta-item"><i class="fa-solid fa-database"></i> Source: ${escapeHTML(r.quantity_source || 'simulated_dataset')}</span>
          </div>
        </div>
        <div class="eq-status-col">
          <span class="badge ${badgeClass}"><span class="badge-dot"></span>${escapeHTML(r.status)}</span>
        </div>
      </div>
    `;
  }).join('');

  const reqHtml = requirements.map(req => `
    <div class="eq-card">
      <div style="width: 44px; height: 44px; border-radius: 8px; background: rgba(245,158,11,0.12); color: var(--status-warning); display:flex; align-items:center; justify-content:center; font-size: 1.2rem;">
        <i class="fa-solid fa-triangle-exclamation"></i>
      </div>
      <div class="eq-details-col">
        <h4 class="eq-place">Demand: ${escapeHTML(req.resource_type)} for ${escapeHTML(req.zone_id)}</h4>
        <div class="eq-meta-info">
          <span class="eq-meta-item">Required: <strong>${req.required_quantity}</strong></span>
          <span class="eq-meta-item">Priority: <strong>${req.priority}/5</strong></span>
        </div>
      </div>
      <div class="eq-status-col">
        <span class="badge badge-automatic">Pending Optimization</span>
      </div>
    </div>
  `).join('');

  container.innerHTML = resHtml + reqHtml;
}

function generateDisasterChecklist() {
  const output = document.getElementById('ai-checklist-output');
  if (!output) return;

  output.innerHTML = `
    <div style="background: rgba(11,18,32,0.8); border: 1px solid var(--card-border-glow); padding: 18px; border-radius: var(--border-radius-sm); margin-top: 14px;">
      <h4 style="color: var(--accent-blue); font-size: 0.95rem; margin-bottom: 10px;"><i class="fa-solid fa-list-check"></i> Standard Preparedness Checklist</h4>
      <ul style="list-style: none; padding-left: 0; display: flex; flex-direction: column; gap: 8px; font-size: 13px; color: #D1D5DB;">
        <li><i class="fa-solid fa-square-check" style="color:var(--status-success); margin-right:8px;"></i> <strong>Drop, Cover & Hold On:</strong> Seek shelter under sturdy structures away from glass.</li>
        <li><i class="fa-solid fa-square-check" style="color:var(--status-success); margin-right:8px;"></i> <strong>Utility Isolation:</strong> Shut off main electrical breakers and gas valves if structural damage occurs.</li>
        <li><i class="fa-solid fa-square-check" style="color:var(--status-success); margin-right:8px;"></i> <strong>Operator Verification:</strong> All GIS allocations require human commander approval before dispatch.</li>
      </ul>
    </div>
  `;
  Toast.show('Displayed preparedness checklist', 'info');
}

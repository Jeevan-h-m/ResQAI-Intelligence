/* ==========================================================================
   ResQAI - AI Disaster Assessments Page Controller
   ========================================================================== */

let allAssessments = [];

document.addEventListener('DOMContentLoaded', () => {
  initAssessmentsPage();
});

async function initAssessmentsPage() {
  const container = document.getElementById('assessments-page-list');
  if (!container) return;

  container.innerHTML = Array(3).fill(0).map(() => `<div class="skeleton skeleton-card"></div>`).join('');

  try {
    const data = await ResQAPI.getAssessments();
    allAssessments = data.assessments || [];
    renderPageAssessments(allAssessments);
  } catch (err) {
    console.error('Failed to load assessments page:', err);
    container.innerHTML = `
      <div class="error-card">
        <i class="fa-solid fa-triangle-exclamation"></i>
        <h4>Error Loading AI Intelligence</h4>
        <p>Could not retrieve agent risk evaluations.</p>
        <button class="btn btn-primary btn-sm" onclick="initAssessmentsPage()">
          <i class="fa-solid fa-rotate-right"></i> Retry
        </button>
      </div>
    `;
  }
}

function renderPageAssessments(assessments) {
  const container = document.getElementById('assessments-page-list');
  if (!container) return;

  if (assessments.length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <i class="fa-solid fa-robot empty-state-icon"></i>
        <h4 class="empty-state-title">No AI Assessments Available</h4>
        <p class="empty-state-text">There are currently no active AI risk reports generated.</p>
      </div>
    `;
    return;
  }

  container.innerHTML = assessments.map((ass, i) => {
    const mag = parseFloat(ass.magnitude) || 0;
    let borderClass = 'border-info';
    let icon = 'fa-brain';
    let severityTag = '<span class="badge badge-automatic">Moderate Risk</span>';

    if (mag >= 6.5 || (ass.assessment && ass.assessment.includes('CRITICAL'))) {
      borderClass = 'border-danger';
      icon = 'fa-triangle-exclamation';
      severityTag = '<span class="badge badge-pending"><i class="fa-solid fa-fire"></i> Critical Severity</span>';
    } else if (mag >= 5.0) {
      borderClass = 'border-warning';
      icon = 'fa-shield-halved';
      severityTag = '<span class="badge badge-automatic"><i class="fa-solid fa-triangle-exclamation"></i> High Watch</span>';
    } else {
      severityTag = '<span class="badge badge-reviewed"><i class="fa-solid fa-check"></i> Low Hazard</span>';
    }

    const severityLabel = escapeHTML((ass.severity || 'unknown').toUpperCase());
    const dataSourceLabel = escapeHTML(ass.data_source || 'Backend');

    return `
      <div class="assessment-card ${borderClass} expanded" style="margin-bottom: 20px;">
        <div class="assessment-header" style="cursor: default;">
          <div class="assessment-title-group">
            <div class="assessment-icon">
              <i class="fa-solid ${icon}"></i>
            </div>
            <div>
              <div style="display: flex; align-items: center; gap: 10px;">
                <h3 class="assessment-heading" style="font-size: 1.1rem;">${escapeHTML(ass.assessment)}</h3>
                ${severityTag}
              </div>
              <div class="assessment-location" style="font-size: 13px; margin-top: 4px;">
                <i class="fa-solid fa-location-dot" style="color:var(--accent-blue)"></i> ${escapeHTML(ass.place)} | 
                <span class="mono">Mag: ${ass.magnitude} M<sub>w</sub></span>
              </div>
            </div>
          </div>
          <div style="text-align: right;">
            <span style="font-size: 12px; color: var(--text-secondary); display: block; font-weight: 500;">Severity / Source</span>
            <span class="mono" style="font-size: 0.95rem; font-weight: 700; color: var(--text-primary);">${severityLabel} · ${dataSourceLabel}</span>
          </div>
        </div>

        <div class="assessment-body" style="display: block; margin-top: 18px; padding-top: 18px;">
          <div class="assessment-section-block">
            <div class="block-title"><i class="fa-solid fa-microchip"></i> Multi-Agent Analysis Rationale</div>
            <p class="reason-text" style="font-size: 0.9rem; line-height: 1.6;">${escapeHTML(ass.reason)}</p>
          </div>

          <div class="assessment-section-block" style="margin-top: 16px;">
            <div class="block-title"><i class="fa-solid fa-compass-drafting"></i> Mandatory Action Checklist</div>
            <div class="action-pill" style="padding: 12px 16px; font-size: 0.9rem;">
              <i class="fa-solid fa-circle-check" style="color: var(--status-success); font-size: 1.1rem;"></i>
              <div>${escapeHTML(ass.next_action)}</div>
            </div>
          </div>

          <div style="display: flex; gap: 12px; margin-top: 18px; justify-content: flex-end;">
            <button class="btn btn-outline btn-sm" onclick="Toast.show('Assessment report exported to NDMA logs', 'info')">
              <i class="fa-solid fa-download"></i> Export PDF Log
            </button>
            <button class="btn btn-primary btn-sm" onclick="Toast.show('Emergency Response Team notified!', 'success')">
              <i class="fa-solid fa-paper-plane"></i> Deploy Rescue Directive
            </button>
          </div>
        </div>
      </div>
    `;
  }).join('');
}

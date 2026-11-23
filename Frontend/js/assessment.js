
/* ==========================================================================
   ResQAI - Disaster Assessment Controller
   Displays only assessment fields returned by the backend.
   ========================================================================== */

let assessmentDataList = [];
let activeAssessmentFilter = 'all';

document.addEventListener('DOMContentLoaded', () => {
  initAssessmentPage();
});

async function initAssessmentPage() {
  try {
    const data = await ResQAPI.getAssessments();

    assessmentDataList = Array.isArray(data?.assessments)
      ? data.assessments
      : [];

    renderAssessmentPageList();
    setupAssessmentFilterHandlers();

  } catch (err) {
    console.error('Failed to load assessments:', err);
    Toast.show('Error fetching risk assessments', 'danger');
  }
}

function setupAssessmentFilterHandlers() {
  const chips = document.querySelectorAll('.chip-btn[data-filter]');

  chips.forEach(chip => {
    chip.addEventListener('click', () => {
      chips.forEach(item => item.classList.remove('active'));
      chip.classList.add('active');

      activeAssessmentFilter =
        chip.getAttribute('data-filter') || 'all';

      renderAssessmentPageList();
    });
  });

  const searchInput =
    document.getElementById('assessment-search-input');

  if (searchInput) {
    searchInput.addEventListener(
      'input',
      renderAssessmentPageList
    );
  }
}

function renderAssessmentPageList() {
  const container =
    document.getElementById('assessment-page-list');

  if (!container) return;

  const searchQuery = (
    document.getElementById('assessment-search-input')?.value || ''
  ).toLowerCase().trim();

  const filtered = assessmentDataList.filter(ass => {
    const magnitude = Number.parseFloat(ass.magnitude);
    const hasMagnitude = Number.isFinite(magnitude);

    // Magnitude-based severity filtering
    if (
      activeAssessmentFilter === 'critical' &&
      (!hasMagnitude || magnitude < 6.0)
    ) {
      return false;
    }

    if (
      activeAssessmentFilter === 'moderate' &&
      hasMagnitude &&
      magnitude >= 6.0
    ) {
      return false;
    }

    // Search only backend-provided fields
    if (searchQuery) {
      const searchableFields = [
        ass.event_id,
        ass.place,
        ass.assessment,
        ass.reason,
        ass.next_action
      ];

      const matchesSearch = searchableFields.some(value =>
        String(value ?? '')
          .toLowerCase()
          .includes(searchQuery)
      );

      if (!matchesSearch) return false;
    }

    return true;
  });

  if (filtered.length === 0) {
    container.innerHTML = `
      <div class="card"
           style="padding:40px; text-align:center; color:var(--text-muted);">

        <i class="fa-solid fa-file-circle-xmark"
           style="font-size:32px; color:var(--border-color);
           margin-bottom:12px; display:block;"></i>

        <h4 style="font-size:14px;
                   color:var(--text-secondary);
                   margin-bottom:4px;">
          No Assessments Match Filter
        </h4>

        <p style="font-size:12px;">
          Try adjusting the search query or risk filter.
        </p>
      </div>
    `;

    return;
  }

  container.innerHTML = filtered.map(ass => {

    const magnitude = Number.parseFloat(ass.magnitude);
    const hasMagnitude = Number.isFinite(magnitude);

    const isCritical =
      hasMagnitude && magnitude >= 6.0;

    const riskInfo = hasMagnitude
      ? getRiskLevel(magnitude, 12)
      : { level: 'UNKNOWN', css: '' };

    // Safely display actual backend values
    const eventId = escapeHTML(ass.event_id ?? '—');
    const assessment = escapeHTML(ass.assessment ?? '—');
    const place = escapeHTML(ass.place ?? '—');
    const reason = escapeHTML(ass.reason ?? '—');
    const nextAction = escapeHTML(ass.next_action ?? '—');

    const magnitudeText = hasMagnitude
      ? magnitude.toFixed(1)
      : '—';

    return `
      <div class="assessment-master-card"
           style="border-left: 4px solid
           ${isCritical
             ? 'var(--status-danger)'
             : 'var(--status-warning)'};">

        <!-- Assessment Header -->
        <div class="assessment-header-banner">

          <div class="assessment-title-wrap">

            <div style="display:flex; align-items:center;
                        gap:8px; flex-wrap:wrap;">

              <span class="risk-badge ${riskInfo.css}">
                <i class="fa-solid
                  ${isCritical
                    ? 'fa-triangle-exclamation'
                    : 'fa-bell'}"></i>

                ${escapeHTML(riskInfo.level)} SEVERITY
              </span>

              <span class="badge
                ${isCritical
                  ? 'badge-critical'
                  : 'badge-pending'}">

                ${isCritical
                  ? 'RED ALERT LEVEL-3'
                  : 'AMBER ADVISORY'}
              </span>

              <span style="font-family:var(--font-mono);
                           font-size:12px;
                           color:var(--text-secondary);">

                EVENT ID: <strong>${eventId}</strong>
              </span>

            </div>

            <h3>${assessment}</h3>

            <div class="assessment-meta-row">

              <div class="assessment-meta-item">
                <i class="fa-solid fa-location-dot"
                   style="color:var(--primary-blue);"></i>

                <span>
                  Location: <strong>${place}</strong>
                </span>
              </div>

              <div class="assessment-meta-item">
                <i class="fa-solid fa-wave-square"
                   style="color:var(--status-danger);"></i>

                <span>
                  Magnitude:

                  <strong style="font-family:var(--font-mono);">
                    ${magnitudeText} M<sub>w</sub>
                  </strong>
                </span>
              </div>

            </div>

          </div>

          <div style="display:flex; gap:8px;">

            <a href="index.html"
               class="btn btn-primary btn-sm">

              <i class="fa-solid fa-map-location-dot"></i>
              View on GIS Map

            </a>

          </div>

        </div>

        <!-- Actual Backend Assessment Reason -->
        <div class="assessment-reason-section"
             style="padding:20px 24px;">

          <h4 style="margin:0 0 8px; font-size:13px;">
            Assessment Reason
          </h4>

          <p style="margin:0;
                    color:var(--text-secondary);
                    line-height:1.6;
                    font-size:13px;">

            ${reason}

          </p>

        </div>

        <!-- Actual Backend Recommended Action -->
        <div class="assessment-action-bar">

          <div class="action-highlight-pill">

            <i class="fa-solid fa-circle-check"></i>

            <div>

              <span style="font-size:12px;
                           color:var(--text-secondary);
                           display:block;
                           text-transform:uppercase;
                           font-weight:700;
                           letter-spacing:0.02em;">

                Recommended Next Action

              </span>

              <span>${nextAction}</span>

            </div>

          </div>

        </div>

      </div>
    `;

  }).join('');
}

/* ==========================================================================
   Integrated Assessment, Agentic AI & Human Approval Gate
   ========================================================================== */

let latestApprovalId = null;

document.addEventListener('DOMContentLoaded', () => {
  initIntegratedAssessmentAndAgent();
});

async function initIntegratedAssessmentAndAgent() {
  try {
    const [integrated, approvals] = await Promise.all([
      ResQAPI.getIntegratedAssessment().catch(() => null),
      ResQAPI.getApprovals().catch(() => ({ approvals: [] })),
    ]);

    const sevEl = document.getElementById('kpi-max-severity');
    const placeEl = document.getElementById('kpi-max-place');
    const radEl = document.getElementById('kpi-impact-radius');
    const srcEl = document.getElementById('kpi-data-source');
    const zonesEl = document.getElementById('kpi-affected-zones');
    const aprEl = document.getElementById('kpi-approval-status');
    const aprSubEl = document.getElementById('kpi-approval-sub');

    if (integrated) {
      if (sevEl) sevEl.textContent = integrated.magnitude != null ? `${integrated.magnitude} Mw (${integrated.severity})` : integrated.severity;
      if (placeEl) placeEl.textContent = integrated.event_location?.place || 'Location unavailable';
      if (radEl) radEl.textContent = `${integrated.impact_radius_km} km`;
      if (srcEl) srcEl.textContent = `Source: ${integrated.data_source}`;
      if (zonesEl) zonesEl.textContent = String((integrated.affected_zones || []).length);
    }

    const latestApproval = (approvals?.approvals || [])[0];
    if (latestApproval && aprEl) {
      latestApprovalId = latestApproval.approval_id;
      aprEl.textContent = latestApproval.status.toUpperCase();
      if (aprSubEl) aprSubEl.textContent = `${latestApproval.approval_id} (${latestApproval.operator_id || 'pending operator'})`;
    }
  } catch (err) {
    console.error('Integrated assessment init error:', err);
  }

  const runBtn = document.getElementById('btn-run-agent');
  const approveBtn = document.getElementById('btn-approve-rec');
  const rejectBtn = document.getElementById('btn-reject-rec');

  if (runBtn) {
    runBtn.addEventListener('click', async () => {
      runBtn.disabled = true;
      const outEl = document.getElementById('agent-recommendation-output');
      const controlsEl = document.getElementById('agent-approval-controls');
      if (outEl) outEl.textContent = 'Running agentic workflow (GIS routing + OR-Tools optimization)...';
      try {
        const result = await ResQAPI.runAgentWorkflow({});
        latestApprovalId = result.approval?.approval_id || null;
        if (outEl) {
          outEl.innerHTML = `
            <div><strong>Run ID:</strong> <span class="mono">${escapeHTML(result.run_id)}</span> | <strong>Mode:</strong> ${escapeHTML(result.agent_mode)} | <strong>Status:</strong> ${escapeHTML(result.status)}</div>
            <div style="margin-top:6px;">${escapeHTML(result.recommendation?.summary || '')}</div>
            <div style="margin-top:6px; font-size:12px;">Approval Gate: <strong>${escapeHTML(result.approval?.status || 'proposed')}</strong> (${escapeHTML(latestApprovalId || 'N/A')})</div>
          `;
        }
        if (controlsEl && latestApprovalId) controlsEl.style.display = 'flex';
        const aprEl = document.getElementById('kpi-approval-status');
        if (aprEl && result.approval?.status) aprEl.textContent = result.approval.status.toUpperCase();
        Toast.show('Agentic recommendation generated. Awaiting human approval.', 'info');
      } catch (err) {
        if (outEl) outEl.textContent = `Agent run failed: ${err.message}`;
        Toast.show(`Agent run failed: ${err.message}`, 'danger');
      } finally {
        runBtn.disabled = false;
      }
    });
  }

  async function handleDecision(isApprove) {
    if (!latestApprovalId) return;
    const comments = document.getElementById('approval-comments')?.value || '';
    try {
      const updated = isApprove
        ? await ResQAPI.approveRecommendation(latestApprovalId, { comments })
        : await ResQAPI.rejectRecommendation(latestApprovalId, { comments });
      const aprEl = document.getElementById('kpi-approval-status');
      const aprSubEl = document.getElementById('kpi-approval-sub');
      if (aprEl) aprEl.textContent = updated.status.toUpperCase();
      if (aprSubEl) aprSubEl.textContent = `${updated.approval_id} by ${updated.operator_id}`;
      const controlsEl = document.getElementById('agent-approval-controls');
      if (controlsEl) controlsEl.style.display = 'none';
      Toast.show(`Recommendation ${updated.status} and persisted to audit log.`, isApprove ? 'success' : 'info');
    } catch (err) {
      Toast.show(`Approval decision failed: ${err.message}`, 'danger');
    }
  }

  if (approveBtn) approveBtn.addEventListener('click', () => handleDecision(true));
  if (rejectBtn) rejectBtn.addEventListener('click', () => handleDecision(false));
}

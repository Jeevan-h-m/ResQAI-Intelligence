/* ==========================================================================
   ResQAI - Settings & Mission Control Config Controller
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  initSettingsForm();
});

async function initSettingsForm() {
  const apiUrlInput = document.getElementById('setting-api-url');
  if (apiUrlInput) {
    apiUrlInput.value = localStorage.getItem('resqai_api_url') || 'http://127.0.0.1:8000/api/v1';
  }
  const providerEl = document.getElementById('setting-provider-status');
  if (providerEl) {
    try {
      const status = await ResQAPI.getSystemStatus();
      providerEl.value = `mode=${status.effective_mode}, db=${status.database?.mysql_connected ? 'mysql' : 'offline_json'}, agent=${status.agent?.mode}`;
    } catch {
      providerEl.value = 'Backend unreachable - start FastAPI server';
    }
  }
}

function saveEnterpriseSettings(e) {
  if (e) e.preventDefault();
  const apiUrlInput = document.getElementById('setting-api-url');
  if (apiUrlInput) {
    localStorage.setItem('resqai_api_url', apiUrlInput.value.trim());
    API_CONFIG.baseUrl = apiUrlInput.value.trim();
  }
  Toast.show('Platform configuration saved.', 'success');
}

async function exportTelemetryJSON() {
  try {
    const data = await ResQAPI.getEarthquakes();
    const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(data, null, 2));
    const anchor = document.createElement('a');
    anchor.setAttribute("href", dataStr);
    anchor.setAttribute("download", `ResQAI_Earthquake_Telemetry_${new Date().toISOString().slice(0, 10)}.json`);
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    Toast.show('Backend earthquake telemetry exported.', 'info');
  } catch (err) {
    Toast.show(`Export failed: ${err.message}`, 'danger');
  }
}

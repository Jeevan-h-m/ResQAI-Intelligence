/* ==========================================================================
   ResQAI - Settings & Mission Control Config Controller
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  initSettingsForm();
});

function initSettingsForm() {
  const apiUrlInput = document.getElementById('setting-api-url');
  if (apiUrlInput) {
    apiUrlInput.value = localStorage.getItem('resqai_api_url') || '/api/v1';
  }
}

function saveEnterpriseSettings(e) {
  if (e) e.preventDefault();
  const apiUrlInput = document.getElementById('setting-api-url');
  if (apiUrlInput) {
    localStorage.setItem('resqai_api_url', apiUrlInput.value.trim());
    API_CONFIG.baseUrl = apiUrlInput.value.trim();
  }
  Toast.show('Enterprise platform configurations saved successfully.', 'success');
}

function exportTelemetryJSON() {
  const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(MockData, null, 2));
  const anchor = document.createElement('a');
  anchor.setAttribute("href", dataStr);
  anchor.setAttribute("download", `ResQAI_Earthquake_Telemetry_${new Date().toISOString().slice(0,10)}.json`);
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  Toast.show('Telemetry JSON dataset exported.', 'info');
}

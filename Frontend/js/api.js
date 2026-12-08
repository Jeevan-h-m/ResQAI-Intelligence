/* ==========================================================================
   ResQAI - Live Backend API Client
   Real backend data only. No fabricated responses.
   ========================================================================== */

const _storageGet = key => (typeof localStorage !== 'undefined' ? localStorage.getItem(key) : null);

const API_CONFIG = {
  baseUrl:
    _storageGet('resqai_api_url') ||
    'http://127.0.0.1:8000/api/v1',
  timeoutMs: Number(_storageGet('resqai_api_timeout_ms')) || 30000,
  gisTimeoutMs: Number(_storageGet('resqai_gis_timeout_ms')) || 120000
};

const ResQAPI = {
  async request(path, options = {}) {
    const response = await this.fetchWithTimeout(`${API_CONFIG.baseUrl}${path}`, options);
    if (!response.ok) {
      const rawText = await response.text();
      let friendlyMessage = rawText;
      let structuredDetail = null;
      try {
        const parsed = JSON.parse(rawText);
        if (parsed && typeof parsed === 'object') {
          structuredDetail = parsed.detail ?? null;
          if (typeof parsed.message === 'string' && parsed.message.trim()) {
            friendlyMessage = parsed.error_code
              ? `[${parsed.error_code}] ${parsed.message}`
              : parsed.message;
          } else if (typeof parsed.detail === 'string' && parsed.detail.trim()) {
            friendlyMessage = parsed.detail;
          } else if (parsed.detail && typeof parsed.detail.message === 'string') {
            friendlyMessage = parsed.detail.message;
          }
        }
      } catch (e) {
        // Keep rawText if response is not JSON.
      }
      const apiError = new Error(`API ${path} failed: HTTP ${response.status} - ${friendlyMessage}`);
      apiError.status = response.status;
      apiError.detail = structuredDetail;
      throw apiError;
    }
    return await response.json();
  },

  async getHealth() {
    return this.request('/health');
  },

  async getSystemStatus() {
    return this.request('/system/status');
  },

  async getEarthquakes() {
    const data = await this.request('/earthquakes');
    if (!Array.isArray(data.earthquakes)) {
      throw new Error('Invalid earthquake API response: earthquakes array missing');
    }
    return data;
  },

  async syncEarthquakes() {
    return this.request('/earthquakes/sync', { method: 'POST' });
  },

  async getSyncStatus() {
    return this.request('/earthquakes/sync/status');
  },

  async getAssessments() {
    const data = await this.request('/disaster/assessments');
    if (!Array.isArray(data.assessments)) {
      throw new Error('Invalid assessments API response: assessments array missing');
    }
    return data;
  },

  async getEarthquakeAssessments() {
    const data = await this.request('/disaster/assessments/earthquakes');
    if (!Array.isArray(data.assessments)) {
      throw new Error('Invalid earthquake assessments API response: assessments array missing');
    }
    return data;
  },

  async getIntegratedAssessment(params = {}) {
    const qs = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== '') qs.set(k, String(v));
    }
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return this.request(`/disaster/assessments/integrated${suffix}`);
  },

  async getDigitalTwinState(options = {}) {
    return this.request('/digital-twin/state', options);
  },

  async getDigitalTwinLocations() {
    return this.request('/digital-twin/locations');
  },

  async getDigitalTwinResources() {
    return this.request('/digital-twin/resources');
  },

  async getRoadClosures() {
    return this.request('/digital-twin/roads/closures');
  },

  async blockOSMRoad(segmentId) {
    return this.request('/digital-twin/roads/block', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ segment_id: segmentId })
    });
  },

  async unblockOSMRoad(segmentId) {
    return this.request('/digital-twin/roads/unblock', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ segment_id: segmentId })
    });
  },

  async blockSimulatedRoad(roadId) {
    return this.request('/digital-twin/roads/simulated/block', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ road_id: roadId })
    });
  },

  async unblockSimulatedRoad(roadId) {
    return this.request('/digital-twin/roads/simulated/unblock', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ road_id: roadId })
    });
  },

  async getGISPlan(twinState, options = {}) {
    return this.request('/gis/plan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(twinState),
      timeoutMs: options.timeoutMs ?? API_CONFIG.gisTimeoutMs,
      signal: options.signal
    });
  },

  async getOSMGISPlan(twinState, options = {}) {
    return this.request('/gis/osm-plan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(twinState),
      timeoutMs: options.timeoutMs ?? API_CONFIG.gisTimeoutMs,
      signal: options.signal
    });
  },

  async recalculateGISPlan(mode = 'simulated', payload = null, baselinePlan = null, options = {}) {
    return this.request('/gis/recalculate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode, payload, baseline_plan: baselinePlan }),
      timeoutMs: options.timeoutMs ?? API_CONFIG.gisTimeoutMs,
      signal: options.signal
    });
  },

  async getGenericSample() {
    return this.request('/gis/plan-generic/sample');
  },

  async validateGenericInput(payload) {
    return this.request('/gis/plan-generic/validate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
  },

  async planGeneric(payload, options = {}) {
    return this.request('/gis/plan-generic', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      timeoutMs: options.timeoutMs ?? API_CONFIG.gisTimeoutMs,
      signal: options.signal
    });
  },

  async runAgentWorkflow(payload = {}) {
    return this.request('/agent/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
  },

  async getAgentRuns() {
    return this.request('/agent/runs');
  },

  async getApprovals() {
    return this.request('/approvals');
  },

  async approveRecommendation(approvalId, payload = {}) {
    return this.request(`/approvals/${encodeURIComponent(approvalId)}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
  },

  async rejectRecommendation(approvalId, payload = {}) {
    return this.request(`/approvals/${encodeURIComponent(approvalId)}/reject`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
  },

  async fetchWithTimeout(resource, options = {}) {
    const timeoutMs = options.timeoutMs ?? API_CONFIG.timeoutMs;
    const externalSignal = options.signal;
    const controller = new AbortController();
    let timedOut = false;

    const onExternalAbort = () => {
      const reason = externalSignal?.reason || new Error('Request was cancelled.');
      controller.abort(reason);
    };

    if (externalSignal) {
      if (externalSignal.aborted) {
        onExternalAbort();
      } else {
        externalSignal.addEventListener('abort', onExternalAbort, { once: true });
      }
    }

    const timeoutId = setTimeout(() => {
      timedOut = true;
      const timeoutErr = new Error(
        `Request timed out after ${Math.round(timeoutMs / 1000)}s while waiting for the server.`
      );
      timeoutErr.name = 'TimeoutError';
      controller.abort(timeoutErr);
    }, timeoutMs);

    try {
      const fetchOptions = { ...options, signal: controller.signal };
      delete fetchOptions.timeoutMs;
      return await fetch(resource, fetchOptions);
    } catch (error) {
      if (timedOut || error?.name === 'TimeoutError') {
        const timeoutErr = new Error(
          `Request timed out after ${Math.round(timeoutMs / 1000)}s while waiting for GIS/OSM data. Please retry.`
        );
        timeoutErr.name = 'TimeoutError';
        timeoutErr.code = 'TIMEOUT';
        throw timeoutErr;
      }
      if (externalSignal?.aborted || error?.name === 'AbortError') {
        const cancelErr = new Error('GIS planning request was cancelled.');
        cancelErr.name = 'AbortError';
        cancelErr.code = 'CANCELLED';
        throw cancelErr;
      }
      throw error;
    } finally {
      clearTimeout(timeoutId);
      if (externalSignal) {
        externalSignal.removeEventListener('abort', onExternalAbort);
      }
    }
  }
};

if (typeof module !== 'undefined' && module.exports) {
  module.exports = { API_CONFIG, ResQAPI };
}

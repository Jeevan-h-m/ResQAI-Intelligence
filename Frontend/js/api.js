
/* ==========================================================================
   ResQAI - Live Backend API Client
   Real backend data only. No mock-data fallback.
   ========================================================================== */

const API_CONFIG = {
  baseUrl:
    localStorage.getItem('resqai_api_url') ||
    'http://127.0.0.1:8000/api/v1',
  timeoutMs: 30000
};

const ResQAPI = {
  /**
   * Health API: GET /api/v1/health
   */
  async getHealth() {
    const response = await this.fetchWithTimeout(
      `${API_CONFIG.baseUrl}/health`
    );

    if (!response.ok) {
      throw new Error(`Health API failed: HTTP ${response.status}`);
    }

    return await response.json();
  },

  /**
   * Earthquakes API: GET /api/v1/earthquakes
   */
  async getEarthquakes() {
    const response = await this.fetchWithTimeout(
      `${API_CONFIG.baseUrl}/earthquakes`
    );

    if (!response.ok) {
      throw new Error(`Earthquakes API failed: HTTP ${response.status}`);
    }

    const data = await response.json();

    if (!Array.isArray(data.earthquakes)) {
      throw new Error('Invalid earthquake API response: earthquakes array missing');
    }

    return data;
  },

  /**
   * Disaster Assessment API: GET /api/v1/disaster/assessments
   */
  async getAssessments() {
    const response = await this.fetchWithTimeout(
      `${API_CONFIG.baseUrl}/disaster/assessments`
    );

    if (!response.ok) {
      throw new Error(`Disaster assessments API failed: HTTP ${response.status}`);
    }

    const data = await response.json();

    if (!Array.isArray(data.assessments)) {
      throw new Error('Invalid assessments API response: assessments array missing');
    }

    return data;
  },
  
  async getDigitalTwinState() {
    const response = await this.fetchWithTimeout(
      `${API_CONFIG.baseUrl}/digital-twin/state`
    );

    if (!response.ok) {
      const detail = await response.text();
      throw new Error(
        `Digital Twin API failed: HTTP ${response.status} - ${detail}`
      );
    }

    return await response.json();
  },

  /**
   * GIS Planning API: POST /api/v1/gis/plan
   * Accepts a unified Digital Twin state.
   */
  async getGISPlan(twinState) {
    const response = await this.fetchWithTimeout(
      `${API_CONFIG.baseUrl}/gis/plan`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(twinState)
      }
    );

    if (!response.ok) {
      const detail = await response.text();
      throw new Error(`GIS planning API failed: HTTP ${response.status} - ${detail}`);
    }

    return await response.json();
  },

    /**
   * OSM GIS Planning API: POST /api/v1/gis/osm-plan
   * Generates routes using OpenStreetMap and optimizes resources.
   */
  async getOSMGISPlan(twinState) {
    const response = await this.fetchWithTimeout(
      `${API_CONFIG.baseUrl}/gis/osm-plan`,
      {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(twinState)
      }
    );

    if (!response.ok) {
      const detail = await response.text();
      throw new Error(
        `OSM GIS planning API failed: HTTP ${response.status} - ${detail}`
      );
    }

    return await response.json();
  },

  async fetchWithTimeout(resource, options = {}) {
    const controller = new AbortController();
    const timeoutId = setTimeout(
      () => controller.abort(),
      options.timeoutMs ?? API_CONFIG.timeoutMs
    );

    try {
      return await fetch(resource, {
        ...options,
        signal: controller.signal
      });
    } finally {
      clearTimeout(timeoutId);
    }
  }
};

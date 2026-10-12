/* ==========================================================================
   ResQAI - API Client & Data Service Module
   ========================================================================== */

const API_CONFIG = {
  baseUrl: localStorage.getItem('resqai_api_url') || '/api/v1',
  mockFallback: true,
  timeoutMs: 4000
};

const ResQAPI = {
  /**
   * Health API: GET /api/v1/health
   */
  async getHealth() {
    try {
      const response = await this.fetchWithTimeout(`${API_CONFIG.baseUrl}/health`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return await response.json();
    } catch (err) {
      console.warn('API /health endpoint unreachable, using system status:', err.message);
      return { status: 'healthy', version: 'v1.4-ai', mode: 'demo_fallback' };
    }
  },

  /**
   * Earthquakes API: GET /api/v1/earthquakes
   */
  async getEarthquakes() {
    try {
      const response = await this.fetchWithTimeout(`${API_CONFIG.baseUrl}/earthquakes`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      return data;
    } catch (err) {
      console.warn('API /earthquakes unreachable, using fallback telemetry:', err.message);
      if (API_CONFIG.mockFallback && typeof MockData !== 'undefined') {
        return {
          count: MockData.earthquakes.length,
          earthquakes: MockData.earthquakes,
          isMock: true
        };
      }
      throw err;
    }
  },

  /**
   * Disaster Assessment API: GET /api/v1/disaster/assessments
   */
  async getAssessments() {
    try {
      const response = await this.fetchWithTimeout(`${API_CONFIG.baseUrl}/disaster/assessments`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      return data;
    } catch (err) {
      console.warn('API /disaster/assessments unreachable, using fallback dataset:', err.message);
      if (API_CONFIG.mockFallback && typeof MockData !== 'undefined') {
        return {
          count: MockData.assessments.length,
          assessments: MockData.assessments,
          isMock: true
        };
      }
      throw err;
    }
  },

  async fetchWithTimeout(resource, options = {}) {
    const { timeoutMs = API_CONFIG.timeoutMs } = options;
    const controller = new AbortController();
    const id = setTimeout(() => controller.abort(), timeoutMs);

    const response = await fetch(resource, {
      ...options,
      signal: controller.signal
    });
    clearTimeout(id);
    return response;
  }
};

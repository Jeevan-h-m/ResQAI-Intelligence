/* ==========================================================================
   ResQAI - Analytics & Telemetry Metrics Controller
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  initAnalyticsPage();
});

async function initAnalyticsPage() {
  try {
    const [eqData, statusData] = await Promise.all([
      ResQAPI.getEarthquakes(),
      ResQAPI.getSystemStatus().catch(() => null),
    ]);
    const earthquakes = eqData.earthquakes || [];
    renderAnalyticsMetrics(earthquakes, statusData);
  } catch (err) {
    console.error('Failed to load analytics:', err);
  }
}

function renderAnalyticsMetrics(earthquakes, statusData) {
  const avgMagEl = document.getElementById('metric-avg-mag');
  const avgDepthEl = document.getElementById('metric-avg-depth');
  const providerEl = document.getElementById('metric-provider');
  const agentModeEl = document.getElementById('metric-agent-mode');

  if (avgMagEl) {
    if (earthquakes.length > 0) {
      const sumMag = earthquakes.reduce((acc, e) => acc + (parseFloat(e.magnitude) || 0), 0);
      avgMagEl.textContent = (sumMag / earthquakes.length).toFixed(1);
    } else {
      avgMagEl.textContent = 'Unavailable';
    }
  }

  if (avgDepthEl) {
    if (earthquakes.length > 0) {
      const sumDepth = earthquakes.reduce((acc, e) => acc + (parseFloat(e.depth_km) || 0), 0);
      avgDepthEl.textContent = (sumDepth / earthquakes.length).toFixed(1) + ' km';
    } else {
      avgDepthEl.textContent = 'Unavailable';
    }
  }

  if (providerEl) {
    providerEl.textContent = statusData ? statusData.effective_mode.toUpperCase() : 'Unavailable';
  }
  if (agentModeEl) {
    agentModeEl.textContent = statusData?.agent?.mode ? statusData.agent.mode.toUpperCase() : 'Unavailable';
  }
}

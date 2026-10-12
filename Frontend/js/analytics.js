/* ==========================================================================
   ResQAI - Analytics & Telemetry Metrics Controller
   ========================================================================== */

document.addEventListener('DOMContentLoaded', () => {
  initAnalyticsPage();
});

async function initAnalyticsPage() {
  try {
    const data = await ResQAPI.getEarthquakes();
    const earthquakes = data.earthquakes || [];
    renderAnalyticsMetrics(earthquakes);
  } catch (err) {
    console.error('Failed to load analytics:', err);
  }
}

function renderAnalyticsMetrics(earthquakes) {
  const avgMagEl = document.getElementById('metric-avg-mag');
  const avgDepthEl = document.getElementById('metric-avg-depth');

  if (avgMagEl && earthquakes.length > 0) {
    const sumMag = earthquakes.reduce((acc, e) => acc + (parseFloat(e.magnitude) || 0), 0);
    avgMagEl.textContent = (sumMag / earthquakes.length).toFixed(1);
  }

  if (avgDepthEl && earthquakes.length > 0) {
    const sumDepth = earthquakes.reduce((acc, e) => acc + (parseFloat(e.depth_km) || 0), 0);
    avgDepthEl.textContent = (sumDepth / earthquakes.length).toFixed(1) + ' km';
  }
}

/* ResQAI - Custom Zone Planner: user-supplied zones/facilities -> validated plan */
(() => {
  const $ = id => document.getElementById(id);
  let map, layer, lastPlan = null;

  // ---------- CSV helpers ----------
  function parseCSV(text) {
    const rows = []; let row = [], cell = '', q = false;
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (q) { if (c === '"' && text[i+1] === '"') { cell += '"'; i++; } else if (c === '"') q = false; else cell += c; }
      else if (c === '"') q = true;
      else if (c === ',') { row.push(cell); cell = ''; }
      else if (c === '\n' || c === '\r') { if (c === '\r' && text[i+1] === '\n') i++; row.push(cell); cell = ''; if (row.some(x => x.trim() !== '')) rows.push(row); row = []; }
      else cell += c;
    }
    row.push(cell); if (row.some(x => x.trim() !== '')) rows.push(row);
    if (!rows.length) return [];
    const head = rows[0].map(h => h.trim().toLowerCase());
    return rows.slice(1).map(r => Object.fromEntries(head.map((h, i) => [h, (r[i] ?? '').trim()])));
  }
  const num = v => (v === '' || v === undefined ? undefined : Number(v));

  function zonesFromCSV(text) {
    const byId = new Map();
    for (const r of parseCSV(text)) {
      if (!r.zone_id) continue;
      if (!byId.has(r.zone_id)) byId.set(r.zone_id, {
        zone_id: r.zone_id, name: r.name || r.zone_id, latitude: num(r.latitude), longitude: num(r.longitude),
        priority: num(r.priority) || 1, resource_requirements: [],
        ...(r.affected_population ? { affected_population: num(r.affected_population) } : {})
      });
      if (r.resource_type) byId.get(r.zone_id).resource_requirements.push(
        { resource_type: r.resource_type, required_quantity: num(r.required_quantity ?? r.quantity) ?? 0 });
    }
    return [...byId.values()];
  }
  function facilitiesFromCSV(text) {
    const byId = new Map();
    for (const r of parseCSV(text)) {
      if (!r.facility_id) continue;
      if (!byId.has(r.facility_id)) byId.set(r.facility_id, {
        facility_id: r.facility_id, name: r.name || r.facility_id, facility_type: r.facility_type || 'resource_station',
        latitude: num(r.latitude), longitude: num(r.longitude), operational_status: r.status || 'operational', available_resources: []
      });
      if (r.resource_type) byId.get(r.facility_id).available_resources.push({
        resource_id: r.resource_id || `${r.facility_id}_${r.resource_type}`, resource_type: r.resource_type, quantity: num(r.quantity) ?? 0 });
    }
    return [...byId.values()];
  }

  // ---------- input state ----------
  function readInput() {
    let data;
    try { data = JSON.parse($('input-json').value); }
    catch (e) { throw new Error('The JSON is not valid: ' + e.message); }
    data.routing_mode = $('opt-mode').value;
    if (data.disaster) data.disaster.disaster_type = $('opt-type').value.trim() || data.disaster.disaster_type;
    return data;
  }
  function writeInput(data) {
    $('input-json').value = JSON.stringify(data, null, 2);
    if (data.routing_mode) $('opt-mode').value = data.routing_mode;
    if (data.disaster?.disaster_type) $('opt-type').value = data.disaster.disaster_type;
  }
  function currentOrBlank() {
    try { return JSON.parse($('input-json').value); } catch { /* fall through */ }
    return { disaster: { disaster_id: 'MY-EVENT-1', disaster_type: $('opt-type').value || 'earthquake', latitude: 0, longitude: 0 },
             affected_zones: [], facilities: [] };
  }
  function centerDisaster(d) {
    const pts = [...(d.affected_zones || []), ...(d.facilities || [])].filter(p => Number.isFinite(p.latitude));
    if (pts.length && d.disaster && !d.disaster.latitude && !d.disaster.longitude) {
      d.disaster.latitude = +(pts.reduce((s, p) => s + p.latitude, 0) / pts.length).toFixed(5);
      d.disaster.longitude = +(pts.reduce((s, p) => s + p.longitude, 0) / pts.length).toFixed(5);
    }
  }
  const readFile = f => new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(r.result); r.onerror = rej; r.readAsText(f); });

  // ---------- rendering ----------
  const esc = s => escapeHTML(String(s ?? ''));
  function showIssues(report, extra) {
    const items = [];
    (report?.errors || []).forEach(e => items.push(`<li class="pl-err"><i class="fa-solid fa-circle-xmark"></i> ${esc(e.message)}${e.path ? ` <small>(${esc(e.path)})</small>` : ''}</li>`));
    (report?.warnings || []).forEach(w => items.push(`<li class="pl-warn"><i class="fa-solid fa-triangle-exclamation"></i> ${esc(w.message)}</li>`));
    if (extra) items.unshift(`<li class="pl-err">${esc(extra)}</li>`);
    if (report?.valid && !report.warnings.length && !extra) items.push('<li class="pl-ok"><i class="fa-solid fa-circle-check"></i> Input looks good.</li>');
    $('issues').innerHTML = `<ul style="padding-left:18px;line-height:1.7">${items.join('')}</ul>`;
    $('issues-card').hidden = false;
  }
  const fmt = o => Object.entries(o || {}).map(([k, v]) => `${esc(k)}: ${v}`).join(', ') || '-';

  function renderPlan(plan) {
    lastPlan = plan;
    const s = plan.summary;
    $('results').hidden = false;
    $('kpis').innerHTML = [
      ['Overall coverage', `${s.overall_coverage_pct}%`],
      ['Delivered / required', `${s.total_delivered} / ${s.total_required}`],
      ['Longest dispatch', `${s.longest_dispatch_minutes} min`],
      ['Outcome', esc(s.allocation_outcome || '-')],
      ['Unreachable routes', s.unreachable_routes.length]
    ].map(([k, v]) => `<div class="pl-kpi"><span class="pl-muted">${k}</span><b>${v}</b></div>`).join('');
    const est = plan.routing_source === 'estimated_straight_line';
    $('routing-note').innerHTML = est
      ? '<i class="fa-solid fa-circle-info"></i> <b>Estimated routing</b> (straight line x detour). Not real road geometry. ' + esc((plan.routing_fallback || {}).reason ? 'OpenStreetMap was unreachable.' : '')
      : `<i class="fa-solid fa-circle-check"></i> Routed on ${esc(plan.routing_source)} roads.`;
    $('tbl-zones').innerHTML = s.zones.map(z => `<tr><td>${esc(z.name)}</td><td>${fmt(z.required)}</td><td>${fmt(z.delivered)}</td>
      <td><div class="pl-bar"><i style="width:${z.coverage_pct}%"></i></div>${z.coverage_pct}%</td></tr>`).join('');
    const names = Object.fromEntries((plan.mapped_locations || []).map(l => [l.location_id, l.name || l.location_id]));
    $('tbl-alloc').innerHTML = (plan.allocation.allocations || []).map(a => `<tr><td>${esc(names[a.from_location_id] || a.from_location_id)}</td>
      <td>${esc(names[a.zone_id] || a.zone_id)}</td><td>${esc(a.resource_type)}</td><td>${a.quantity}</td>
      <td>${(a.travel_cost / 60).toFixed(1)}</td></tr>`).join('') || '<tr><td colspan="5">No allocations possible.</td></tr>';
    $('unmet').innerHTML = (s.unmet_demands || []).length
      ? '<h4 style="margin-top:12px">Unmet demand</h4><ul>' + s.unmet_demands.map(u =>
          `<li class="pl-warn">${esc(names[u.zone_id] || u.zone_id)}: ${u.unmet_quantity} x ${esc(u.resource_type)} (${esc(String(u.reason).replace(/_/g, ' '))})</li>`).join('') + '</ul>' : '';
    drawMap(plan);
  }

  function drawMap(plan) {
    if (typeof L === 'undefined') return;
    if (!map) { map = L.map('plan-map'); L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', { attribution: '&copy; OpenStreetMap contributors', maxZoom: 19 }).addTo(map); }
    if (layer) layer.remove();
    layer = L.featureGroup().addTo(map);
    const zoneIds = new Set((plan.affected_zones || []).map(z => z.zone_id));
    (plan.mapped_locations || []).forEach(l => {
      const isZone = zoneIds.has(l.location_id);
      L.circleMarker([l.latitude, l.longitude], { radius: 8, color: isZone ? '#dc2626' : '#2563eb', fillOpacity: .8 })
        .bindPopup(`<b>${esc(l.name || l.location_id)}</b><br>${isZone ? 'Affected zone' : 'Facility'}`).addTo(layer);
    });
    const used = new Set((plan.allocation.allocations || []).map(a => `${a.from_location_id}->${a.zone_id}`));
    used.forEach(key => {
      const r = (plan.routes_checked || {})[key];
      if (r?.found && r.coordinates?.length) L.polyline(r.coordinates.map(c => [c.latitude, c.longitude]),
        { color: '#16a34a', weight: 4, dashArray: plan.routing_source === 'estimated_straight_line' ? '8 6' : null }).bindPopup(key).addTo(layer);
    });
    const b = layer.getBounds(); if (b.isValid()) map.fitBounds(b.pad(.2)); else map.setView([0, 0], 2);
    setTimeout(() => map.invalidateSize(), 50);
  }

  // ---------- actions ----------
  async function guarded(btn, fn) {
    const old = btn.innerHTML; btn.disabled = true; btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Working...';
    try { await fn(); } catch (e) { showIssues(null, e.message); } finally { btn.disabled = false; btn.innerHTML = old; }
  }
  function parseApiError(e) {
    if (e.detail && typeof e.detail === 'object' && e.detail.errors) return e.detail;
    const m = String(e.message).match(/HTTP \d+ - (.*)$/s);
    if (m) { try { const d = JSON.parse(m[1]).detail; if (d && d.errors) return d; return { message: typeof d === 'string' ? d : JSON.stringify(d) }; } catch { return { message: m[1] }; } }
    return null;
  }

  window.addEventListener('DOMContentLoaded', async () => {
    $('btn-csv-help').onclick = () => { $('csv-help').hidden = !$('csv-help').hidden; };
    $('btn-sample').onclick = () => guarded($('btn-sample'), async () => writeInput(await ResQAPI.getGenericSample()));
    $('file-json').onchange = async e => { if (e.target.files[0]) writeInput(JSON.parse(await readFile(e.target.files[0]))); e.target.value = ''; };
    $('file-zones').onchange = async e => {
      if (!e.target.files[0]) return; const d = currentOrBlank();
      d.affected_zones = zonesFromCSV(await readFile(e.target.files[0])); centerDisaster(d); writeInput(d); e.target.value = '';
    };
    $('file-facilities').onchange = async e => {
      if (!e.target.files[0]) return; const d = currentOrBlank();
      d.facilities = facilitiesFromCSV(await readFile(e.target.files[0])); centerDisaster(d); writeInput(d); e.target.value = '';
    };
    $('btn-validate').onclick = () => guarded($('btn-validate'), async () => showIssues(await ResQAPI.validateGenericInput(readInput())));
    $('btn-run').onclick = () => guarded($('btn-run'), async () => {
      const input = readInput();
      const report = await ResQAPI.validateGenericInput(input);
      showIssues(report);
      if (!report.valid) return;
      try { renderPlan(await ResQAPI.planGeneric(input)); }
      catch (e) { const d = parseApiError(e); if (d?.errors) showIssues(d); else throw new Error(d?.message || e.message); }
    });
    $('btn-download').onclick = () => {
      if (!lastPlan) return;
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([JSON.stringify(lastPlan, null, 2)], { type: 'application/json' }));
      a.download = 'resqai_plan.json'; a.click(); URL.revokeObjectURL(a.href);
    };
    try { writeInput(await ResQAPI.getGenericSample()); } catch { $('input-json').value = '// Backend unreachable - start uvicorn, then click "Load sample".'; }
  });
})();

function loadOSMHospitals() {
    const map = window.permanentMap;
    if (!map) {
        setTimeout(loadOSMHospitals, 500); 
        return;
    }

    console.log("Fetching 5,483 OSM hospitals from MySQL...");

    if (window.osmHospitalLayer) {
        map.removeLayer(window.osmHospitalLayer);
    }
    window.osmHospitalLayer = L.layerGroup().addTo(map);

    // Fetch from YOUR fast database!
    fetch('http://127.0.0.1:8000/api/v1/osm-hospitals')
    .then(response => response.json())
    .then(data => {
        console.log(`Found ${data.length} hospitals in MySQL!`);

        const clinicIcon = L.divIcon({
            className: 'osm-hospital-marker',
            html: `<div style="background:#ef4444; color:white; width:24px; height:24px; border-radius:50%; display:flex; justify-content:center; align-items:center; border:2px solid white; box-shadow:0 2px 4px rgba(0,0,0,0.4); font-size:12px;"><i class="fa-solid fa-plus"></i></div>`,
            iconSize: [24, 24],
            iconAnchor: [12, 12]
        });

        data.forEach(h => {
            const lat = parseFloat(h.latitude);
            const lon = parseFloat(h.longitude);
            if (isNaN(lat) || isNaN(lon)) return;

            L.marker([lat, lon], { icon: clinicIcon })
             .bindPopup(`<b>🏥 ${h.name}</b><br>Type: ${h.hospital_type}<br><i>Source: OSM (Cached in MySQL)</i>`)
             .addTo(window.osmHospitalLayer);
        });

        console.log(`Successfully plotted ${data.length} hospitals instantly!`);
    })
    .catch(err => console.error("Error loading OSM hospitals:", err));
}

document.addEventListener('DOMContentLoaded', () => {
    loadOSMHospitals();
});
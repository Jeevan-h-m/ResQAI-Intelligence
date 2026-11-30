// ================= HOSPITAL MAP INTEGRATION =================

function loadHospitalsOnMap() {
    // 1. Check if map exists first
    const map = window.permanentMap;
    if (!map) {
        console.log("Waiting for map to load...");
        setTimeout(loadHospitalsOnMap, 500); // Try again in 500ms
        return;
    }

    console.log("Map found! Fetching hospitals...");

    // 2. Create the hospital layer
    if (window.hospitalLayer) {
        map.removeLayer(window.hospitalLayer);
    }
    window.hospitalLayer = L.layerGroup().addTo(map);

    // 3. Fetch from Backend
    fetch('http://127.0.0.1:8000/api/v1/hospitals/approved')
        .then(res => res.json())
        .then(data => {
            console.log("Hospitals found from DB:", data); // Debug print
            
            if (data.length === 0) {
                console.warn("No approved hospitals in database. Approve one first!");
                return;
            }

            data.forEach(h => {
                const lat = parseFloat(h.latitude);
                const lng = parseFloat(h.longitude);
                
                // Validate coordinate
                if (isNaN(lat) || isNaN(lng)) {
                    console.error("Invalid coordinate for hospital:", h.hospital_name);
                    return;
                }

                // Create the Blue Hospital Pin
                const hospitalIcon = L.divIcon({
                    className: 'hospital-map-marker',
                    html: `<div style="background:#3b82f6; color:white; width:36px; height:36px; border-radius:50%; display:flex; justify-content:center; align-items:center; border:3px solid white; box-shadow:0 3px 8px rgba(0,0,0,0.4); font-size:18px;">
                            <i class="fa-solid fa-hospital"></i>
                           </div>`,
                    iconSize: [36, 36],
                    iconAnchor: [18, 18]
                });

                const marker = L.marker([lat, lng], { icon: hospitalIcon }).addTo(window.hospitalLayer);

                // Popup Content
                marker.bindPopup(`
                    <div style="font-family: sans-serif; min-width: 250px;">
                        <h3 style="margin: 0 0 5px 0; color: #2563eb;"><i class="fa-solid fa-hospital"></i> ${h.hospital_name}</h3>
                        <span class="badge-pending" style="background:#dcfce7; color:#16a34a; padding:3px 8px; border-radius:12px; font-size:11px; font-weight:700;">APPROVED</span>
                        <p style="margin: 8px 0 4px 0; font-size: 13px;"><b>Type:</b> ${h.hospital_type}</p>
                        <p style="margin: 0 0 4px 0; font-size: 13px;"><b>Contact:</b> ${h.contact_number}</p>
                        <p style="margin: 0 0 4px 0; font-size: 13px;"><b>Address:</b> ${h.address}</p>
                        <p style="margin: 0 0 4px 0; font-size: 13px;"><b>Beds:</b> ${h.total_beds} (ICU: ${h.icu_beds})</p>
                        <p style="margin: 0 0 4px 0; font-size: 13px;"><b>Facilities:</b> ${h.facilities || 'N/A'}</p>
                    </div>
                `);
                
                console.log(`Plotted ${h.hospital_name} at [${lat}, ${lng}]`);
            });
        })
        .catch(err => {
            console.error("Failed to fetch hospitals:", err);
        });
}

// Start looking for the map when the page loads
document.addEventListener('DOMContentLoaded', () => {
    loadHospitalsOnMap();
});
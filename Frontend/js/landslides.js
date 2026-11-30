// ================= DISASTER MODE SWITCHER & MAP INTEGRATION =================
document.addEventListener('DOMContentLoaded', () => {
    const btnEarthquake = document.getElementById('btn-mode-earthquake');
    const btnLandslide = document.getElementById('btn-mode-landslide');

    if (!btnEarthquake || !btnLandslide) return; 

    let landslideLayer = null;

    // --- EARTHQUAKE MODE ---
    btnEarthquake.addEventListener('click', () => {
        btnEarthquake.classList.add('active');
        btnLandslide.classList.remove('active');
        
        const map = window.permanentMap;
        if (!map) return;
        
        if (landslideLayer) map.removeLayer(landslideLayer);
        if (window.earthquakeLayer) window.earthquakeLayer.addTo(map);
        
        map.setView([20.5937, 78.9629], 4); // Zoom out to Global
    });

    // --- LANDSLIDE MODE ---
    btnLandslide.addEventListener('click', async () => {
        btnLandslide.classList.add('active');
        btnEarthquake.classList.remove('active');

        const map = window.permanentMap;
        if (!map) return;
        
        // Remove earthquake pins
        if (window.earthquakeLayer) map.removeLayer(window.earthquakeLayer);

        // If we already fetched landslides, just show them again
        if (landslideLayer) {
            landslideLayer.addTo(map);
            map.setView([14.5, 75.5], 7); // Zoom to Karnataka
            return;
        }

        // Fetch Landslides from API
        try {
            console.log("Fetching landslides from API...");
            const response = await fetch('http://127.0.0.1:8000/api/v1/landslides?limit=2000');
            const data = await response.json();

            landslideLayer = L.layerGroup();
            
            // Filter: Only show MAJOR landslides on the map initially (> 5000 m³)
            const majorLandslides = data.landslides.filter(l => parseFloat(l.volume_cum) >= 5000);
            
            majorLandslides.forEach(landslide => {
                const marker = L.circleMarker([landslide.latitude, landslide.longitude], {
                    radius: 8,
                    fillColor: "#f97316", // Orange
                    color: "#ffffff",
                    weight: 2,
                    opacity: 1,
                    fillOpacity: 0.9
                });

                marker.bindPopup(`
                    <div style="font-family: sans-serif;">
                        <h4 style="margin: 0 0 5px 0; color: #f97316;">⚠️ Major Landslide</h4>
                        <b>District:</b> ${landslide.district || 'Unknown'}<br>
                        <b>Location:</b> ${landslide.location_name || 'Unknown'}<br>
                        <b>Volume:</b> ${landslide.volume_cum || 0} m³
                    </div>
                `);

                // Hover effect
                marker.on('mouseover', function () {
                    this.setStyle({ radius: 12, fillColor: "#ea580c" });
                });
                marker.on('mouseout', function () {
                    this.setStyle({ radius: 8, fillColor: "#f97316" });
                });

                marker.addTo(landslideLayer);
            });

            landslideLayer.addTo(map);
            map.setView([14.5, 75.5], 7); // Zoom to Karnataka
            console.log(`Plotted ${majorLandslides.length} major landslides.`);
            
        } catch (error) {
            console.error("Failed to load landslides:", error);
        }
    });
});
// Expose a global function that the Chatbot can call to draw specific landslides
window.displayChatbotLandslides = function(landslides) {
    const map = window.permanentMap;
    if (!map) return;

    // 1. Force the UI to switch to "Landslide Mode"
    const btnEarthquake = document.getElementById('btn-mode-earthquake');
    const btnLandslide = document.getElementById('btn-mode-landslide');
    if (btnEarthquake && btnLandslide) {
        btnLandslide.classList.add('active');
        btnEarthquake.classList.remove('active');
    }

    // 2. Remove the earthquake layer
    if (window.earthquakeLayer) {
        map.removeLayer(window.earthquakeLayer);
    }

    // 3. Remove the "Major" landslide layer if it exists
    if (window.earthquakeLayer) {
        // Do nothing, just checking
    }
    
    // 4. Create a brand new layer for the Chatbot results
    if (window.chatbotLandslideLayer) {
        map.removeLayer(window.chatbotLandslideLayer);
    }
    window.chatbotLandslideLayer = L.layerGroup().addTo(map);

    // 5. Draw the markers
    const bounds = [];
    landslides.forEach(landslide => {
        const marker = L.circleMarker([landslide.latitude, landslide.longitude], {
            radius: 10,
            fillColor: "#ef4444", // Bright Red for Chatbot results
            color: "#ffffff",
            weight: 2,
            opacity: 1,
            fillOpacity: 1
        });

        marker.bindPopup(`
            <div style="font-family: sans-serif;">
                <h4 style="margin: 0 0 5px 0; color: #ef4444;">⚠️ AI Found Landslide</h4>
                <b>District:</b> ${landslide.district || 'Unknown'}<br>
                <b>Volume:</b> ${landslide.volume_cum || 0} m³
            </div>
        `);
        
        marker.addTo(window.chatbotLandslideLayer);
        bounds.push([landslide.latitude, landslide.longitude]);
    });

    // 6. Automatically zoom the map to fit these new pins perfectly!
    if (bounds.length > 0) {
        map.fitBounds(bounds, { padding: [50, 50], maxZoom: 12 });
    }
};
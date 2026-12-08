let modalMap = null;
let modalMarker = null;

function openHospitalModal() {
    document.getElementById('hospitalModal').style.display = 'flex';
    
    // Initialize map ONLY when modal opens (otherwise it won't render correctly)
    if (!modalMap) {
        modalMap = L.map('modal-map').setView([14.5, 75.5], 7);
        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png').addTo(modalMap);
        
        modalMarker = L.marker([14.5, 75.5], { draggable: true }).addTo(modalMap);

        modalMap.on('click', function(e) {
            modalMarker.setLatLng(e.latlng);
            document.getElementById('modal_lat').value = e.latlng.lat.toFixed(6);
            document.getElementById('modal_lng').value = e.latlng.lng.toFixed(6);
        });

        modalMarker.on('dragend', function() {
            const pos = modalMarker.getLatLng();
            document.getElementById('modal_lat').value = pos.lat.toFixed(6);
            document.getElementById('modal_lng').value = pos.lng.toFixed(6);
        });
    }
    
    // Fix leaflet rendering issue inside modals
    setTimeout(() => { modalMap.invalidateSize(); }, 200);
}

function closeHospitalModal() {
    document.getElementById('hospitalModal').style.display = 'none';
}

// Handle Form Submit
document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('hospitalModalForm');
    if(form) {
        form.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const payload = {
                hospital_name: document.getElementById('modal_hospital_name').value,
                hospital_type: document.getElementById('modal_hospital_type').value,
                contact_number: document.getElementById('modal_contact').value,
                address: document.getElementById('modal_address').value,
                total_beds: parseInt(document.getElementById('modal_beds').value) || 0,
                icu_beds: 0, // Defaulting for quick test
                available_beds: 0,
                available_icu_beds: 0,
                facilities: "Emergency", // Defaulting for quick test
                ambulance_available: true,
                ambulance_count: 1,
                latitude: parseFloat(document.getElementById('modal_lat').value) || 14.5,
                longitude: parseFloat(document.getElementById('modal_lng').value) || 75.5
            };

            try {
                const res = await fetch('http://127.0.0.1:8000/api/v1/hospitals/register', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload)
                });
                
                if (res.ok) {
                    alert("Hospital Submitted Successfully! Pending Admin Approval.");
                    closeHospitalModal();
                    form.reset();
                } else {
                    alert("Error submitting form.");
                }
            } catch (err) {
                alert("Failed to connect to server.");
            }
        });
    }
});
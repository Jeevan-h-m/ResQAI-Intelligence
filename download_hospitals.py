import osmium
from database.connection import get_connection

class HospitalHandler(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.hospitals = []

    def node(self, n):
        if 'amenity' in n.tags:
            if n.tags['amenity'] in ['hospital', 'clinic', 'doctors']:
                self.hospitals.append({
                    "osm_id": n.id,
                    "name": n.tags.get('name', 'Unnamed Medical Facility'),
                    "hospital_type": n.tags.get('amenity'),
                    "lat": n.location.lat,
                    "lon": n.location.lon
                })

def process_osm_data():
    print("Processing Karnataka OSM file... (This might take 1 minute)")
    
    # 1. Parse the file
    handler = HospitalHandler()
   # Change this line:
    handler.apply_file("karnataka.pbf")
    
    print(f"Found {len(handler.hospitals)} hospitals/clinics in the file!")
    
    # 2. Save to MySQL
    print("Saving to MySQL...")
    connection = get_connection()
    cursor = connection.cursor()

    insert_query = """
        INSERT INTO osm_hospitals (osm_id, name, hospital_type, latitude, longitude)
        VALUES (%s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            name = VALUES(name),
            hospital_type = VALUES(hospital_type),
            latitude = VALUES(latitude),
            longitude = VALUES(longitude)
    """

    inserted = 0
    for h in handler.hospitals:
        cursor.execute(insert_query, (h["osm_id"], h["name"], h["hospital_type"], h["lat"], h["lon"]))
        inserted += 1

    connection.commit()
    cursor.close()
    connection.close()

    print(f"✅ Successfully saved {inserted} hospitals to MySQL!")

if __name__ == "__main__":
    process_osm_data()
from database.connection import get_connection

def upsert_landslides(records: list[dict]) -> int:
    """
    Insert landslide records or update existing records
    using source_record_id as the unique identifier.
    """
    if not records:
        return 0

    query = """
        INSERT INTO landslides (
            source, source_record_id, latitude, longitude, state, district,
            location_name, toposheet, activity, style, slide_type, material_type,
            triggering_factor, geology, depth_m, length_m, width_m, height_m,
            area_sqm, volume_cum, citation
        )
        VALUES (
            %(source)s, %(source_record_id)s, %(latitude)s, %(longitude)s, %(state)s, %(district)s,
            %(location_name)s, %(toposheet)s, %(activity)s, %(style)s, %(slide_type)s, %(material_type)s,
            %(triggering_factor)s, %(geology)s, %(depth_m)s, %(length_m)s, %(width_m)s, %(height_m)s,
            %(area_sqm)s, %(volume_cum)s, %(citation)s
        )
        ON DUPLICATE KEY UPDATE
            latitude = VALUES(latitude),
            longitude = VALUES(longitude),
            state = VALUES(state),
            district = VALUES(district),
            location_name = VALUES(location_name),
            toposheet = VALUES(toposheet),
            activity = VALUES(activity),
            style = VALUES(style),
            slide_type = VALUES(slide_type),
            material_type = VALUES(material_type),
            triggering_factor = VALUES(triggering_factor),
            geology = VALUES(geology),
            depth_m = VALUES(depth_m),
            length_m = VALUES(length_m),
            width_m = VALUES(width_m),
            height_m = VALUES(height_m),
            area_sqm = VALUES(area_sqm),
            volume_cum = VALUES(volume_cum),
            citation = VALUES(citation)
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.executemany(query, records)
        connection.commit()
        return cursor.rowcount

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def get_landslides(limit: int = 1000) -> list[dict]:
    """Retrieve stored landslide records from MySQL."""
    if not 1 <= limit <= 5000:
        raise ValueError("limit must be between 1 and 5000")

    query = """
        SELECT
            id, -- <--- ADDED THIS LINE
            source_record_id, latitude, longitude, state, district,
            location_name, toposheet, activity, style, slide_type, material_type,
            triggering_factor, geology, depth_m, length_m, width_m, height_m,
            area_sqm, volume_cum, citation, source, created_at, updated_at
        FROM landslides
        ORDER BY source_record_id DESC
        LIMIT %s
    """

    connection = get_connection()

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query, (limit,))
        return cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

def get_landslide_by_id(landslide_id: int) -> dict | None:
    """Retrieve a single landslide record by its numeric ID."""
    query = """
        SELECT
            id, source_record_id, latitude, longitude, state, district,
            location_name, toposheet, activity, style, slide_type, material_type,
            triggering_factor, geology, depth_m, length_m, width_m, height_m,
            area_sqm, volume_cum, citation, source, created_at, updated_at
        FROM landslides
        WHERE id = %s
        LIMIT 1
    """

    connection = get_connection()

    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query, (landslide_id,))
        return cursor.fetchone()

    finally:
        cursor.close()
        connection.close()



def search_landslides(filters: dict) -> list[dict]:
    """
    Dynamically search landslides based on provided filters.
    Supported filters: district, year, activity, min_volume.
    """
    query = """
        SELECT id, source_record_id, district, activity, volume_cum, location_name
        FROM landslides
        WHERE 1=1
    """
    params = []

    # 1. Filter by District (Using fuzzy matching)
    if "district" in filters and filters["district"]:
        # If user asks for "Dakshina Kannada", we search for "%Dakshin%" 
        # to match both "Dakshin" and "Dakshina" in the database.
        search_term = filters["district"].replace("Dakshina", "Dakshin")
        
        # But if user asks for "Mangalore", we search for "%Dakshin%"
        if search_term.lower() == "mangalore" or search_term.lower() == "mangaluru":
            search_term = "Dakshin"
            
        query += " AND district LIKE %s"
        params.append(f"%{search_term}%")

    if "year" in filters and filters["year"]:
        query += " AND source_record_id LIKE %s"
        params.append(f"%{filters['year']}%")

    if "activity" in filters and filters["activity"]:
        query += " AND activity = %s"
        params.append(filters["activity"])

    if "min_volume" in filters and filters["min_volume"]:
        query += " AND volume_cum >= %s"
        params.append(filters["min_volume"])

    # 5. Filter out 0 volume (not mappable/unknown)
    query += " AND volume_cum > 0"

        # Add Sorting logic
    if "sort_asc" in filters and filters["sort_asc"]:
        query += " ORDER BY volume_cum ASC LIMIT 50" # Smallest first
    else:
        query += " ORDER BY volume_cum DESC LIMIT 50" # Biggest first


    connection = get_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query, tuple(params))
        return cursor.fetchall()
    finally:
        cursor.close()
        connection.close()
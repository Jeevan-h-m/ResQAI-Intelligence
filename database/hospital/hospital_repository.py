from database.connection import get_connection

def insert_hospital(record: dict) -> int:
    query = """
        INSERT INTO hospitals (
            hospital_name, hospital_type, contact_number, email, address,
            total_beds, icu_beds, available_beds, available_icu_beds,
            facilities, ambulance_available, ambulance_count,
            latitude, longitude
        ) VALUES (
            %(hospital_name)s, %(hospital_type)s, %(contact_number)s, %(email)s, %(address)s,
            %(total_beds)s, %(icu_beds)s, %(available_beds)s, %(available_icu_beds)s,
            %(facilities)s, %(ambulance_available)s, %(ambulance_count)s,
            %(latitude)s, %(longitude)s
        )
    """
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(query, record)
        connection.commit()
        return cursor.lastrowid
    except Exception as e:
        connection.rollback()
        raise e
    finally:
        cursor.close()
        connection.close()

def get_hospitals_by_status(status: str) -> list[dict]:
    query = "SELECT * FROM hospitals WHERE approval_status = %s ORDER BY submitted_at DESC"
    connection = get_connection()
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(query, (status,))
        return cursor.fetchall()
    finally:
        cursor.close()
        connection.close()

def update_hospital_status(hospital_id: int, status: str, reason: str = None) -> bool:
    query = """
        UPDATE hospitals 
        SET approval_status = %s, rejection_reason = %s, reviewed_at = CURRENT_TIMESTAMP 
        WHERE id = %s
    """
    connection = get_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(query, (status, reason, hospital_id))
        connection.commit()
        return cursor.rowcount > 0
    except Exception as e:
        connection.rollback()
        raise e
    finally:
        cursor.close()
        connection.close()
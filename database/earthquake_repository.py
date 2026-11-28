from database.connection import get_connection


def upsert_earthquakes(records):
    """
    Insert earthquake records or update existing records
    using source_event_id as the unique identifier.
    """
    if not records:
        return 0

    query = """
        INSERT INTO earthquakes (
            source_event_id,
            magnitude,
            place,
            latitude,
            longitude,
            depth_km,
            event_time,
            source_updated_at,
            event_status,
            source_url
        )
        VALUES (
            %(source_event_id)s,
            %(magnitude)s,
            %(place)s,
            %(latitude)s,
            %(longitude)s,
            %(depth_km)s,
            %(event_time)s,
            %(source_updated_at)s,
            %(event_status)s,
            %(source_url)s
        )
        ON DUPLICATE KEY UPDATE
            magnitude = VALUES(magnitude),
            place = VALUES(place),
            latitude = VALUES(latitude),
            longitude = VALUES(longitude),
            depth_km = VALUES(depth_km),
            event_time = VALUES(event_time),
            source_updated_at = VALUES(source_updated_at),
            event_status = VALUES(event_status),
            source_url = VALUES(source_url)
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


def get_earthquakes(limit=100):
    """Retrieve the latest earthquake records."""
    if not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000")

    query = """
        SELECT
            source_event_id,
            magnitude,
            place,
            latitude,
            longitude,
            depth_km,
            event_time,
            source_updated_at,
            event_status,
            source_url
        FROM earthquakes
        ORDER BY event_time DESC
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

def delete_old_earthquakes():
    """Delete earthquake records older than seven days."""

    query = """
        DELETE FROM earthquakes
        WHERE event_time < UTC_TIMESTAMP() - INTERVAL 7 DAY
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute(query)
        connection.commit()

        return cursor.rowcount

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()

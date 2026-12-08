from database.connection import get_connection


def upsert_earthquakes(records):
    """
    Insert earthquake records or update existing records.

    Each earthquake is uniquely identified by the combination of:
    data_source + source_event_id.

    Defaults to USGS for existing records that do not specify
    a data_source.
    """

    if not records:
        return 0

    query = """
        INSERT INTO earthquakes (
            data_source,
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
            %(data_source)s,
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

    # Copy records and assign a default source when missing.
    prepared_records = []

    for record in records:
        prepared_record = record.copy()

        prepared_record.setdefault("data_source", "USGS")

        prepared_records.append(prepared_record)

    connection = get_connection()
    cursor = None

    try:
        cursor = connection.cursor()

        cursor.executemany(query, prepared_records)

        connection.commit()

        return cursor.rowcount

    except Exception:
        connection.rollback()
        raise

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()


def delete_old_earthquakes():
    """Delete earthquake records older than seven days."""
    connection = get_connection()
    cursor = None

    try:
        cursor = connection.cursor()
        cursor.execute(
            """
            DELETE FROM earthquakes
            WHERE event_time < UTC_TIMESTAMP() - INTERVAL 7 DAY
            """
        )
        connection.commit()
        return cursor.rowcount
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def get_earthquakes(limit=100):
    """
    Retrieve the latest earthquake records,
    including their data source.
    """

    if not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000")

    query = """
        SELECT
            data_source,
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
    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute(query, (limit,))

        return cursor.fetchall()

    finally:
        if cursor is not None:
            cursor.close()

        connection.close()
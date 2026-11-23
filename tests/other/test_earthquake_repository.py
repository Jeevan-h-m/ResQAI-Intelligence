from database.earthquake_repository import (
    upsert_earthquakes,
    get_earthquakes,
)

sample_earthquake = {
    "source_event_id": "resqai-test-001",
    "magnitude": 4.5,
    "place": "Test Location",
    "latitude": 12.9716,
    "longitude": 77.5946,
    "depth_km": 10.0,
    "event_time": "2026-10-10 05:30:00",
    "source_updated_at": "2026-10-10 05:45:00",
    "event_status": "reviewed",
    "source_url": "https://example.com/test-event",
}


def main():
    try:
        affected_rows = upsert_earthquakes([sample_earthquake])
        print(f"Insert/update successful. Affected rows: {affected_rows}")

        earthquakes = get_earthquakes(limit=10)

        print("\nStored earthquakes:")

        for earthquake in earthquakes:
            print(earthquake)

    except Exception as error:
        print("Test failed:", error)


if __name__ == "__main__":
    main()
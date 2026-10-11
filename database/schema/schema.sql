 CREATE DATABASE IF NOT EXISTS resqai;

USE resqai;

CREATE TABLE IF NOT EXISTS earthquakes (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,

    source_event_id VARCHAR(50) NOT NULL UNIQUE,

    magnitude DECIMAL(4,2),
    place VARCHAR(255),

    latitude DECIMAL(10,7) NOT NULL,
    longitude DECIMAL(10,7) NOT NULL,

    depth_km DECIMAL(8,3),

    event_time DATETIME(3) NOT NULL,
    source_updated_at DATETIME(3),

    event_status VARCHAR(30),
    source_url VARCHAR(500),

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,

    INDEX idx_event_time (event_time),
    INDEX idx_magnitude (magnitude)
);
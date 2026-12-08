CREATE DATABASE IF NOT EXISTS resqai;

USE resqai;

CREATE TABLE IF NOT EXISTS earthquakes (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    data_source VARCHAR(30) NOT NULL DEFAULT 'USGS',
    source_event_id VARCHAR(50) NOT NULL,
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
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_source_event (data_source, source_event_id),
    INDEX idx_event_time (event_time),
    INDEX idx_magnitude (magnitude),
    INDEX idx_data_source (data_source)
);

CREATE TABLE IF NOT EXISTS locations (
    location_id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    location_type VARCHAR(64) NOT NULL,
    node_id VARCHAR(64) NULL,
    latitude DECIMAL(10,7) NOT NULL,
    longitude DECIMAL(10,7) NOT NULL,
    geo_point POINT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'operational',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_location_type (location_type),
    INDEX idx_location_status (status),
    INDEX idx_location_coords (latitude, longitude)
);

CREATE TABLE IF NOT EXISTS resources (
    resource_id VARCHAR(64) PRIMARY KEY,
    resource_type VARCHAR(64) NOT NULL,
    location_id VARCHAR(64) NOT NULL,
    available_quantity INT NOT NULL DEFAULT 0,
    status ENUM('available', 'deployed', 'unavailable') NOT NULL DEFAULT 'available',
    unit VARCHAR(32) NOT NULL,
    quantity_source VARCHAR(64) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_resources_location FOREIGN KEY (location_id) REFERENCES locations(location_id) ON DELETE CASCADE,
    CONSTRAINT chk_resources_qty CHECK (available_quantity >= 0),
    INDEX idx_resource_type (resource_type),
    INDEX idx_resource_status (status)
);

CREATE TABLE IF NOT EXISTS resource_requirements (
    requirement_id VARCHAR(64) PRIMARY KEY,
    zone_id VARCHAR(64) NOT NULL,
    resource_type VARCHAR(64) NOT NULL,
    required_quantity INT NOT NULL,
    priority TINYINT NOT NULL,
    quantity_source VARCHAR(64) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_requirements_zone FOREIGN KEY (zone_id) REFERENCES locations(location_id) ON DELETE CASCADE,
    CONSTRAINT chk_req_qty CHECK (required_quantity > 0),
    CONSTRAINT chk_req_priority CHECK (priority BETWEEN 1 AND 5),
    INDEX idx_req_zone (zone_id),
    INDEX idx_req_priority (priority)
);

CREATE TABLE IF NOT EXISTS road_closures (
    segment_id VARCHAR(128) PRIMARY KEY,
    road_id VARCHAR(64) NULL,
    status ENUM('open', 'blocked') NOT NULL DEFAULT 'blocked',
    reason VARCHAR(255) NULL,
    updated_by VARCHAR(100) NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_closure_status (status)
);

CREATE TABLE IF NOT EXISTS agent_runs (
    run_id VARCHAR(64) PRIMARY KEY,
    event_id VARCHAR(64) NOT NULL,
    agent_mode VARCHAR(32) NOT NULL,
    status ENUM('running', 'completed', 'failed') NOT NULL,
    input_state JSON NOT NULL,
    tool_calls JSON NOT NULL,
    tool_results JSON NOT NULL,
    recommendation JSON NULL,
    errors JSON NOT NULL,
    created_at DATETIME(3) NOT NULL,
    completed_at DATETIME(3) NULL,
    INDEX idx_agent_event (event_id),
    INDEX idx_agent_status (status),
    INDEX idx_agent_created (created_at)
);

CREATE TABLE IF NOT EXISTS human_approvals (
    approval_id VARCHAR(64) PRIMARY KEY,
    run_id VARCHAR(64) NOT NULL,
    event_id VARCHAR(64) NOT NULL,
    status ENUM('proposed', 'approved', 'rejected') NOT NULL DEFAULT 'proposed',
    operator_id VARCHAR(100) NULL,
    comments TEXT NULL,
    proposed_at DATETIME(3) NOT NULL,
    decided_at DATETIME(3) NULL,
    CONSTRAINT fk_approvals_run FOREIGN KEY (run_id) REFERENCES agent_runs(run_id) ON DELETE CASCADE,
    INDEX idx_approval_status (status),
    INDEX idx_approval_event (event_id),
    INDEX idx_approval_run (run_id)
);

CREATE TABLE IF NOT EXISTS sync_status (
    sync_id VARCHAR(64) PRIMARY KEY,
    source_name VARCHAR(64) NOT NULL,
    status ENUM('success', 'failed', 'disabled') NOT NULL,
    records_processed INT NOT NULL DEFAULT 0,
    records_upserted INT NOT NULL DEFAULT 0,
    error_message TEXT NULL,
    synced_at DATETIME(3) NOT NULL,
    INDEX idx_sync_source_time (source_name, synced_at)
);

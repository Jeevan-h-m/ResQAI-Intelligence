CREATE DATABASE IF NOT EXISTS resqai;
USE resqai;

CREATE TABLE IF NOT EXISTS landslides (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    
    -- Source Information
    source VARCHAR(50) NOT NULL DEFAULT 'GSI_Bharatlas',
    source_record_id VARCHAR(100) NOT NULL UNIQUE, -- Maps to SLIDE_NO
    
    -- Location Data
    latitude DECIMAL(10,7) NOT NULL,
    longitude DECIMAL(10,7) NOT NULL,
    state VARCHAR(100),
    district VARCHAR(100),
    location_name VARCHAR(255), -- Maps to NH_SH_LOCATION
    toposheet VARCHAR(50),
    
    -- Classification & Impact
    activity VARCHAR(50),
    style VARCHAR(50),
    slide_type VARCHAR(100), -- Maps to MOVEMENT_TYPE
    material_type VARCHAR(100),
    triggering_factor VARCHAR(100), -- Maps to TRIGGERING
    geology VARCHAR(255),
    
    -- Dimensions & Metrics
    depth_m DECIMAL(8,2), -- Maps to DEPTH
    length_m DECIMAL(10,2), -- Maps to LENGTH
    width_m DECIMAL(10,2), -- Maps to WIDTH
    height_m DECIMAL(10,2), -- Maps to HEIGHT
    area_sqm DECIMAL(12,2), -- Maps to LS_AREA
    volume_cum DECIMAL(12,2), -- Maps to LS_VOLUME
    
    -- Metadata
    citation TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    INDEX idx_location (latitude, longitude),
    INDEX idx_district (district),
    INDEX idx_state (state)
);
CREATE TABLE IF NOT EXISTS landslides (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    
    -- Source Information
    source VARCHAR(50) NOT NULL DEFAULT 'GSI_Bharatlas',
    source_record_id VARCHAR(100) NOT NULL UNIQUE, -- Maps to SLIDE_NO
    
    -- Location Data
    latitude DECIMAL(10,7) NOT NULL,
    longitude DECIMAL(10,7) NOT NULL,
    state VARCHAR(100),
    district VARCHAR(100),
    location_name VARCHAR(255), -- Maps to NH_SH_LOCATION
    toposheet VARCHAR(50),
    
    -- Classification & Impact
    activity VARCHAR(50),
    style VARCHAR(50),
    slide_type VARCHAR(100), -- Maps to MOVEMENT_TYPE
    material_type VARCHAR(100),
    triggering_factor VARCHAR(100), -- Maps to TRIGGERING
    geology VARCHAR(255),
    
    -- Dimensions & Metrics
    depth_m DECIMAL(8,2), -- Maps to DEPTH
    length_m DECIMAL(10,2), -- Maps to LENGTH
    width_m DECIMAL(10,2), -- Maps to WIDTH
    height_m DECIMAL(10,2), -- Maps to HEIGHT
    area_sqm DECIMAL(12,2), -- Maps to LS_AREA
    volume_cum DECIMAL(12,2), -- Maps to LS_VOLUME
    
    -- Metadata
    citation TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    INDEX idx_location (latitude, longitude),
    INDEX idx_district (district),
    INDEX idx_state (state)
);
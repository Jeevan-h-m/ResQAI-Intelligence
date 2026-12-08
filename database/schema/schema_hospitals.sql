USE resqai;
CREATE TABLE IF NOT EXISTS hospitals (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    
    -- Basic Information
    hospital_name VARCHAR(255) NOT NULL,
    hospital_type VARCHAR(50) NOT NULL, -- Government, Private, Clinic, Other
    contact_number VARCHAR(20) NOT NULL,
    email VARCHAR(100),
    address TEXT NOT NULL,
    
    -- Capacity
    total_beds INT DEFAULT 0,
    icu_beds INT DEFAULT 0,
    available_beds INT DEFAULT NULL,
    available_icu_beds INT DEFAULT NULL,
    
    -- Facilities & Ambulances
    facilities TEXT, -- Stored as comma-separated string
    ambulance_available BOOLEAN DEFAULT FALSE,
    ambulance_count INT DEFAULT 0,
    
    -- Location
    latitude DECIMAL(10,7) NOT NULL,
    longitude DECIMAL(10,7) NOT NULL,
    
    -- Approval Workflow
    approval_status ENUM('PENDING', 'APPROVED', 'REJECTED') DEFAULT 'PENDING',
    rejection_reason TEXT,
    
    -- Timestamps
    submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    reviewed_at TIMESTAMP NULL,
    reviewed_by VARCHAR(100) DEFAULT 'Admin',
    
    INDEX idx_status (approval_status)
);
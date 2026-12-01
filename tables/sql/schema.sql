CREATE DATABASE IF NOT EXISTS itsm_sla_dw
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE itsm_sla_dw;

-- 1. Category & Symptom Dimension
CREATE TABLE IF NOT EXISTS Dim_Category (
    category_id INT AUTO_INCREMENT PRIMARY KEY,
    category VARCHAR(100) NOT NULL,
    subcategory VARCHAR(100) NOT NULL,
    symptom VARCHAR(100) NOT NULL,
    UNIQUE KEY uq_cat (category, subcategory, symptom)
);

-- 2. Support Group & Resolver Dimension
CREATE TABLE IF NOT EXISTS Dim_SupportGroup (
    group_id INT AUTO_INCREMENT PRIMARY KEY,
    assignment_group VARCHAR(100) NOT NULL UNIQUE
);

-- 3. Location Dimension
CREATE TABLE IF NOT EXISTS Dim_Location (
    location_id INT AUTO_INCREMENT PRIMARY KEY,
    location_name VARCHAR(100) NOT NULL UNIQUE
);

-- 4. Date Dimension
CREATE TABLE IF NOT EXISTS Dim_Date (
    date_key DATE PRIMARY KEY,
    year_num INT NOT NULL,
    month_num INT NOT NULL,
    month_name VARCHAR(20) NOT NULL,
    week_of_year INT NOT NULL,
    day_name VARCHAR(20) NOT NULL,
    is_weekend TINYINT(1) NOT NULL
);

-- 5. Central Incident Fact Table (1 row per unique incident)
CREATE TABLE IF NOT EXISTS Fact_Incidents (
    incident_id VARCHAR(30) PRIMARY KEY,
    incident_state VARCHAR(50),
    opened_at DATETIME NOT NULL,
    opened_date DATE NOT NULL,
    opened_hour INT NOT NULL,
    resolved_at DATETIME NULL,
    closed_at DATETIME NULL,
    category_id INT NOT NULL,
    group_id INT NOT NULL,
    location_id INT NOT NULL,
    priority VARCHAR(30) NOT NULL,
    contact_type VARCHAR(50),
    resolved_by VARCHAR(100),
    closed_code VARCHAR(100),
    reassignment_count INT NOT NULL DEFAULT 0,
    reopen_count INT NOT NULL DEFAULT 0,
    sys_mod_count INT NOT NULL DEFAULT 0,
    made_sla TINYINT(1) NOT NULL DEFAULT 0,
    knowledge TINYINT(1) NOT NULL DEFAULT 0,
    is_fcr TINYINT(1) NOT NULL DEFAULT 0,
    is_reopened TINYINT(1) NOT NULL DEFAULT 0,
    mttr_hrs DECIMAL(10, 2) NULL,
    CONSTRAINT fk_inc_cat FOREIGN KEY (category_id) REFERENCES Dim_Category(category_id),
    CONSTRAINT fk_inc_grp FOREIGN KEY (group_id) REFERENCES Dim_SupportGroup(group_id),
    CONSTRAINT fk_inc_loc FOREIGN KEY (location_id) REFERENCES Dim_Location(location_id),
    CONSTRAINT fk_inc_date FOREIGN KEY (opened_date) REFERENCES Dim_Date(date_key)
);

-- 6. Event Transition Fact Table (141,712 state audit rows for LAG/LEAD process mining)
CREATE TABLE IF NOT EXISTS Fact_IncidentEvents (
    event_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    incident_id VARCHAR(30) NOT NULL,
    sys_mod_count INT NOT NULL,
    incident_state VARCHAR(50),
    sys_updated_at DATETIME NULL,
    assignment_group VARCHAR(100),
    priority VARCHAR(30),
    reassignment_count INT NOT NULL DEFAULT 0,
    reopen_count INT NOT NULL DEFAULT 0,
    INDEX idx_event_inc (incident_id, sys_mod_count),
    CONSTRAINT fk_evt_inc FOREIGN KEY (incident_id) REFERENCES Fact_Incidents(incident_id) ON DELETE CASCADE
);
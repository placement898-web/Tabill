-- TA/DA Bill Management System - MySQL Schema
-- State Institute of Technical Teachers Training & Research, Kalamassery

CREATE DATABASE IF NOT EXISTS sitttr_ta_bill
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE sitttr_ta_bill;

-- 1. Users Table (Admin & Teachers)
CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(80) NOT NULL UNIQUE,
  email VARCHAR(120) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  full_name VARCHAR(150) NOT NULL,
  role ENUM('admin', 'teacher') NOT NULL DEFAULT 'teacher',
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_users_role (role)
) ENGINE=InnoDB;

-- 2. Teacher Details Table
CREATE TABLE IF NOT EXISTS teacher_details (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL UNIQUE,
  course_title VARCHAR(255) NOT NULL DEFAULT '',
  course_code VARCHAR(80) NOT NULL DEFAULT '',
  head_quarters VARCHAR(150) NOT NULL DEFAULT '',
  name_capital VARCHAR(150) NOT NULL DEFAULT '',
  designation VARCHAR(150) NOT NULL DEFAULT '',
  address TEXT NOT NULL,
  basic_pay DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  allowance DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  ac_ifsc VARCHAR(120) NOT NULL DEFAULT '',
  bank_branch VARCHAR(150) NOT NULL DEFAULT '',
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_teacher_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 3. TA Bills Table
CREATE TABLE IF NOT EXISTS ta_bills (
  id INT AUTO_INCREMENT PRIMARY KEY,
  bill_number VARCHAR(40) NOT NULL UNIQUE,
  user_id INT NOT NULL,
  course_title VARCHAR(255) NOT NULL DEFAULT '',
  course_code VARCHAR(80) NOT NULL DEFAULT '',
  head_quarters VARCHAR(150) NOT NULL DEFAULT '',
  name_capital VARCHAR(150) NOT NULL DEFAULT '',
  designation VARCHAR(150) NOT NULL DEFAULT '',
  address TEXT NOT NULL,
  basic_pay DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  allowance DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  ac_ifsc VARCHAR(120) NOT NULL DEFAULT '',
  bank_branch VARCHAR(150) NOT NULL DEFAULT '',
  performed_from_1 VARCHAR(150) NOT NULL DEFAULT '',
  performed_to_1 VARCHAR(150) NOT NULL DEFAULT '',
  performed_by_1 VARCHAR(80) NOT NULL DEFAULT '',
  performed_from_2 VARCHAR(150) NOT NULL DEFAULT '',
  performed_to_2 VARCHAR(150) NOT NULL DEFAULT '',
  performed_by_2 VARCHAR(80) NOT NULL DEFAULT '',
  will_perform_from_1 VARCHAR(150) NOT NULL DEFAULT '',
  will_perform_to_1 VARCHAR(150) NOT NULL DEFAULT '',
  will_perform_by_1 VARCHAR(80) NOT NULL DEFAULT '',
  will_perform_from_2 VARCHAR(150) NOT NULL DEFAULT '',
  will_perform_to_2 VARCHAR(150) NOT NULL DEFAULT '',
  will_perform_by_2 VARCHAR(80) NOT NULL DEFAULT '',
  total_distance DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  total_fare DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  total_incidental DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  total_da DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  grand_total DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  amount_in_words VARCHAR(500) NOT NULL DEFAULT '',
  status ENUM('draft', 'submitted', 'approved', 'rejected') NOT NULL DEFAULT 'draft',
  admin_remarks TEXT NULL,
  submitted_at DATETIME NULL,
  reviewed_at DATETIME NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_bills_user (user_id),
  INDEX idx_bills_status (status),
  INDEX idx_bills_number (bill_number),
  CONSTRAINT fk_bill_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 4. Journey Details Table (14-Column Bill Rows)
CREATE TABLE IF NOT EXISTS journey_details (
  id INT AUTO_INCREMENT PRIMARY KEY,
  bill_id INT NOT NULL,
  row_order INT NOT NULL DEFAULT 1,
  departure_station VARCHAR(150) NOT NULL,
  departure_date DATE NOT NULL,
  departure_time TIME NOT NULL,
  arrival_station VARCHAR(150) NOT NULL,
  arrival_date DATE NOT NULL,
  arrival_time TIME NOT NULL,
  distance_km DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  mode_of_journey VARCHAR(80) NOT NULL,
  no_of_journeys DECIMAL(6, 2) NOT NULL DEFAULT 1.00,
  fare_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  fare_manual_override TINYINT(1) NOT NULL DEFAULT 0,
  incidental_expenses DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  da_for_halt DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  da_manual_override TINYINT(1) NOT NULL DEFAULT 0,
  total_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  purpose_of_journey VARCHAR(255) NOT NULL DEFAULT '',
  remarks VARCHAR(255) NOT NULL DEFAULT '',
  INDEX idx_journey_bill (bill_id, row_order),
  CONSTRAINT fk_journey_bill FOREIGN KEY (bill_id) REFERENCES ta_bills(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 5. TA/DA Configurable Rates Table (Admin Managed - No Invented Govt Rates)
CREATE TABLE IF NOT EXISTS ta_da_rates (
  id INT AUTO_INCREMENT PRIMARY KEY,
  rate_key VARCHAR(60) NOT NULL UNIQUE,
  mode_name VARCHAR(80) NOT NULL,
  category ENUM('fare_per_km', 'incidental_per_km', 'da_slab', 'general') NOT NULL,
  rate_value DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  min_basic_pay DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  max_basic_pay DECIMAL(12, 2) NOT NULL DEFAULT 9999999.99,
  min_hours DECIMAL(6, 2) NOT NULL DEFAULT 0.00,
  max_hours DECIMAL(6, 2) NOT NULL DEFAULT 9999.00,
  description VARCHAR(255) NOT NULL DEFAULT '',
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  updated_by INT NULL,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_rates_user FOREIGN KEY (updated_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- 6. Bill Approvals & Audit History Table
CREATE TABLE IF NOT EXISTS bill_approvals (
  id INT AUTO_INCREMENT PRIMARY KEY,
  bill_id INT NOT NULL,
  action ENUM('created', 'updated', 'submitted', 'approved', 'rejected') NOT NULL,
  acted_by INT NOT NULL,
  remarks TEXT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_approvals_bill (bill_id),
  CONSTRAINT fk_approval_bill FOREIGN KEY (bill_id) REFERENCES ta_bills(id) ON DELETE CASCADE,
  CONSTRAINT fk_approval_user FOREIGN KEY (acted_by) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- Configurable Rate Templates (Set to 0.00 by default; Admin configures official applicable rates)
INSERT IGNORE INTO ta_da_rates (rate_key, mode_name, category, rate_value, min_basic_pay, max_basic_pay, min_hours, max_hours, description, is_active) VALUES
('FARE_RAIL_ORDINARY', 'Rail', 'fare_per_km', 0.00, 0.00, 9999999.99, 0.00, 9999.00, 'Configurable Rail fare per KM (configure official rate in Admin Settings)', 1),
('FARE_ROAD_BUS', 'Road (Bus)', 'fare_per_km', 0.00, 0.00, 9999999.99, 0.00, 9999.00, 'Configurable Road/Bus fare per KM (configure official rate in Admin Settings)', 1),
('FARE_ROAD_OWN', 'Road (Own Vehicle)', 'fare_per_km', 0.00, 0.00, 9999999.99, 0.00, 9999.00, 'Configurable Road mileage allowance per KM (configure official rate in Admin Settings)', 1),
('FARE_ROAD_TAXI', 'Road (Taxi/Auto)', 'fare_per_km', 0.00, 0.00, 9999999.99, 0.00, 9999.00, 'Configurable Taxi/Auto fare per KM (configure official rate in Admin Settings)', 1),
('INCIDENTAL_DEFAULT', 'All Modes', 'incidental_per_km', 0.00, 0.00, 9999999.99, 0.00, 9999.00, 'Configurable incidental expenses per KM (configure official rate in Admin Settings)', 1),
('DA_HALF_DAY', 'DA Half Day (< 12 hrs)', 'da_slab', 0.00, 0.00, 9999999.99, 6.00, 12.00, 'Configurable DA for halt >= 6 hrs and < 12 hrs (configure official rate in Admin Settings)', 1),
('DA_FULL_DAY', 'DA Full Day (>= 12 hrs)', 'da_slab', 0.00, 0.00, 9999999.99, 12.00, 24.00, 'Configurable DA per 24-hr halt block >= 12 hrs (configure official rate in Admin Settings)', 1);

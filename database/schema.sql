-- Teacher TA Bill Management System - MySQL Schema
-- Government Polytechnic College, Kodumbu, Palakkad / SITTTR Kalamassery

CREATE DATABASE IF NOT EXISTS sitttr_ta_bill
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE sitttr_ta_bill;

-- 1. Users Table (Administrators & Portal Users)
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

-- 2. Teachers Table (Reusable Teacher Profiles)
CREATE TABLE IF NOT EXISTS teachers (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NULL,
  employee_id VARCHAR(60) NOT NULL UNIQUE,
  teacher_name VARCHAR(150) NOT NULL,
  name_capital VARCHAR(150) NOT NULL,
  designation VARCHAR(150) NOT NULL DEFAULT '',
  department VARCHAR(150) NOT NULL DEFAULT '',
  institution_name VARCHAR(255) NOT NULL DEFAULT 'Government Polytechnic College, Kodumbu, Palakkad, Kerala, India',
  course_title VARCHAR(255) NOT NULL DEFAULT '',
  course_code VARCHAR(80) NOT NULL DEFAULT '',
  head_quarters VARCHAR(150) NOT NULL DEFAULT 'Palakkad',
  address TEXT NOT NULL,
  basic_pay DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  allowance DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  ac_ifsc VARCHAR(120) NOT NULL DEFAULT '',
  bank_branch VARCHAR(150) NOT NULL DEFAULT '',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_teachers_name (teacher_name),
  INDEX idx_teachers_dept (department),
  CONSTRAINT fk_teacher_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- 3. TA Bills Table
CREATE TABLE IF NOT EXISTS ta_bills (
  id INT AUTO_INCREMENT PRIMARY KEY,
  bill_number VARCHAR(40) NOT NULL UNIQUE,
  user_id INT NOT NULL,
  teacher_id INT NULL,
  employee_id VARCHAR(60) NOT NULL DEFAULT '',
  department VARCHAR(150) NOT NULL DEFAULT '',
  institution_name VARCHAR(255) NOT NULL DEFAULT 'Government Polytechnic College, Kodumbu, Palakkad, Kerala, India',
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
  approved_rate_per_km DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  total_fare DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  total_incidental DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  total_da DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  other_allowances DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  deductions DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  grand_total DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  final_payable_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  amount_in_words VARCHAR(500) NOT NULL DEFAULT '',
  bill_date DATE NULL,
  status ENUM('draft', 'submitted', 'approved', 'rejected') NOT NULL DEFAULT 'draft',
  admin_remarks TEXT NULL,
  submitted_at DATETIME NULL,
  reviewed_at DATETIME NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_bills_user (user_id),
  INDEX idx_bills_teacher (teacher_id),
  INDEX idx_bills_status (status),
  INDEX idx_bills_date (bill_date),
  INDEX idx_bills_number (bill_number),
  CONSTRAINT fk_bill_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_bill_teacher FOREIGN KEY (teacher_id) REFERENCES teachers(id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- 4. Travel Details Table (14-Column Journey Entries + One-Way / Round-Trip Tracking)
CREATE TABLE IF NOT EXISTS travel_details (
  id INT AUTO_INCREMENT PRIMARY KEY,
  bill_id INT NOT NULL,
  row_order INT NOT NULL DEFAULT 1,
  departure_station VARCHAR(255) NOT NULL,
  departure_date DATE NOT NULL,
  departure_time TIME NOT NULL,
  arrival_station VARCHAR(255) NOT NULL,
  arrival_date DATE NOT NULL,
  arrival_time TIME NOT NULL,
  trip_type ENUM('one_way', 'round_trip') NOT NULL DEFAULT 'one_way',
  one_way_km DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  distance_km DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
  distance_source VARCHAR(40) NOT NULL DEFAULT 'manual',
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
  INDEX idx_travel_bill (bill_id, row_order),
  CONSTRAINT fk_travel_bill FOREIGN KEY (bill_id) REFERENCES ta_bills(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 5. Allowances & Deductions Table (Per-Bill Additional Allowances and Deductions)
CREATE TABLE IF NOT EXISTS allowances (
  id INT AUTO_INCREMENT PRIMARY KEY,
  bill_id INT NOT NULL,
  item_type ENUM('allowance', 'deduction') NOT NULL DEFAULT 'allowance',
  title VARCHAR(150) NOT NULL,
  amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  remarks VARCHAR(255) NOT NULL DEFAULT '',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_allowance_bill (bill_id),
  CONSTRAINT fk_allowance_bill FOREIGN KEY (bill_id) REFERENCES ta_bills(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- 6. TA/DA Configurable Rates Table (Admin Managed - No Invented Govt Rates)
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

-- 7. Approval History Table
CREATE TABLE IF NOT EXISTS approval_history (
  id INT AUTO_INCREMENT PRIMARY KEY,
  bill_id INT NOT NULL,
  action ENUM('created', 'updated', 'submitted', 'approved', 'rejected') NOT NULL,
  acted_by INT NOT NULL,
  remarks TEXT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_approval_bill (bill_id),
  CONSTRAINT fk_history_bill FOREIGN KEY (bill_id) REFERENCES ta_bills(id) ON DELETE CASCADE,
  CONSTRAINT fk_history_user FOREIGN KEY (acted_by) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- Configurable Rate Templates (Set to 0.00 by default; Admin configures official applicable rates)
INSERT IGNORE INTO ta_da_rates (rate_key, mode_name, category, rate_value, min_basic_pay, max_basic_pay, min_hours, max_hours, description, is_active) VALUES
('APPROVED_RATE_PER_KM', 'Approved Default Rate / KM', 'general', 0.00, 0.00, 9999999.99, 0.00, 9999.00, 'Approved TA Rate per KM used when mode-specific rate is not set (configure in Admin Settings)', 1),
('FARE_RAIL_ORDINARY', 'Rail', 'fare_per_km', 0.00, 0.00, 9999999.99, 0.00, 9999.00, 'Configurable Rail fare per KM (configure official rate in Admin Settings)', 1),
('FARE_ROAD_BUS', 'Road (Bus)', 'fare_per_km', 0.00, 0.00, 9999999.99, 0.00, 9999.00, 'Configurable Road/Bus fare per KM (configure official rate in Admin Settings)', 1),
('FARE_ROAD_OWN', 'Road (Own Vehicle)', 'fare_per_km', 0.00, 0.00, 9999999.99, 0.00, 9999.00, 'Configurable Road mileage allowance per KM (configure official rate in Admin Settings)', 1),
('FARE_ROAD_TAXI', 'Road (Taxi/Auto)', 'fare_per_km', 0.00, 0.00, 9999999.99, 0.00, 9999.00, 'Configurable Taxi/Auto fare per KM (configure official rate in Admin Settings)', 1),
('INCIDENTAL_DEFAULT', 'All Modes', 'incidental_per_km', 0.00, 0.00, 9999999.99, 0.00, 9999.00, 'Configurable incidental expenses per KM (configure official rate in Admin Settings)', 1),
('DA_HALF_DAY', 'DA Half Day (< 12 hrs)', 'da_slab', 0.00, 0.00, 9999999.99, 6.00, 12.00, 'Configurable DA for halt >= 6 hrs and < 12 hrs (configure official rate in Admin Settings)', 1),
('DA_FULL_DAY', 'DA Full Day (>= 12 hrs)', 'da_slab', 0.00, 0.00, 9999999.99, 12.00, 24.00, 'Configurable DA per 24-hr halt block >= 12 hrs (configure official rate in Admin Settings)', 1);

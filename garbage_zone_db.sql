-- =====================================================
-- Garbage Zone DB schema
-- =====================================================
CREATE DATABASE IF NOT EXISTS garbage_zone_db;
USE garbage_zone_db;

-- -----------------------------------------------------
-- 1. ZONES: the garbage zones in Newark
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS zones (
  zone_id     INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  zone_name   VARCHAR(50) NOT NULL UNIQUE,
  description VARCHAR(255) NULL
) ENGINE=InnoDB;

-- -----------------------------------------------------
-- 2. PICKUP_SCHEDULES: which day each zone gets which pickup
--    (the calendar export reads from this table)
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS pickup_schedules (
  schedule_id  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  zone_id      INT UNSIGNED NOT NULL,
  pickup_type  ENUM('garbage','recycling','bulk','yard_waste') NOT NULL,
  day_of_week  TINYINT UNSIGNED NOT NULL,
  notes        VARCHAR(255) NULL,
  FOREIGN KEY (zone_id) REFERENCES zones(zone_id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- -----------------------------------------------------
-- 3. USERS: account info (email is the username)
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
  user_id        INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  first_name     VARCHAR(50)  NOT NULL,
  last_name      VARCHAR(50)  NOT NULL,
  email          VARCHAR(255) NOT NULL UNIQUE,
  password_hash  VARCHAR(255) NOT NULL,      -- hashed by the backend, never the real password
  email_verified TINYINT(1)   NOT NULL DEFAULT 0,
  is_verified    BOOLEAN      NOT NULL DEFAULT FALSE,
  created_at     TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- -----------------------------------------------------
-- 4. EMAIL_VERIFICATION_TOKENS: for the "verify your email" link
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS email_verification_tokens (
  token_id    INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id     INT UNSIGNED NOT NULL,
  token_hash  CHAR(64) NOT NULL UNIQUE,      -- hash of the token emailed to the user
  expires_at  DATETIME NOT NULL,
  used_at     DATETIME NULL,
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- -----------------------------------------------------
-- 5. SAVED_ADDRESSES: addresses a user saves + their zone
-- -----------------------------------------------------
CREATE TABLE IF NOT EXISTS saved_addresses (
  address_id     INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id        INT UNSIGNED NOT NULL,
  zone_id        INT UNSIGNED NULL,          -- NULL if no zone was found
  label          VARCHAR(50) NULL,           -- e.g. "Home"
  street_address VARCHAR(255) NOT NULL,
  city           VARCHAR(100) NOT NULL DEFAULT 'Newark',
  state          CHAR(2)      NOT NULL DEFAULT 'NJ',
  zip_code       VARCHAR(10)  NOT NULL,
  latitude       DECIMAL(9,6) NULL,
  longitude      DECIMAL(9,6) NULL,
  created_at     TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
  FOREIGN KEY (zone_id) REFERENCES zones(zone_id) ON DELETE SET NULL,
  INDEX idx_user (user_id)
) ENGINE=InnoDB;

-- -----------------------------------------------------
-- 6. BACKEND USER: limited account the BE VM will connect with
-- -----------------------------------------------------
CREATE USER IF NOT EXISTS 'gz_backend'@'100.68.100.20' IDENTIFIED BY 'Password123!';

GRANT SELECT, INSERT, UPDATE, DELETE
  ON garbage_zone_db.* TO 'gz_backend'@'100.68.100.20';

CREATE USER IF NOT EXISTS 'backend_node'@'100.68.100.10' IDENTIFIED BY 'Password123!';

GRANT SELECT, INSERT, UPDATE, DELETE
  ON garbage_zone_db.* TO 'backend_node'@'100.68.100.10';

FLUSH PRIVILEGES;

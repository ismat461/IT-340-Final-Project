USE garbage_zone_db;

CREATE TABLE auth_audit_log (
  log_id     BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  event_type VARCHAR(40)  NOT NULL,
  user_id    INT UNSIGNED NULL,
  email      VARCHAR(255) NULL,
  hash_algo  VARCHAR(20)  NULL,
  source_ip  VARCHAR(45)  NULL,
  details    VARCHAR(255) NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_event (event_type),
  INDEX idx_user (user_id)
) ENGINE=InnoDB;

CREATE FUNCTION fn_hash_algo(h VARCHAR(255)) RETURNS VARCHAR(20) DETERMINISTIC
RETURN CASE
  WHEN h LIKE 'scrypt:%' THEN 'scrypt'
  ELSE 'UNKNOWN'
END;

ALTER TABLE users ADD CONSTRAINT chk_password_is_hash
  CHECK (password_hash REGEXP '^scrypt:[0-9]+:[0-9]+:[0-9]+\\$');

CREATE TRIGGER trg_users_ai AFTER INSERT ON users FOR EACH ROW
  INSERT INTO auth_audit_log (event_type, user_id, email, hash_algo, details)
  VALUES ('USER_REGISTERED', NEW.user_id, NEW.email, fn_hash_algo(NEW.password_hash), 'account created');

CREATE TRIGGER trg_users_ad AFTER DELETE ON users FOR EACH ROW
  INSERT INTO auth_audit_log (event_type, user_id, email, details)
  VALUES ('USER_DELETED', OLD.user_id, OLD.email, 'account removed');

DELIMITER //
CREATE TRIGGER trg_users_au AFTER UPDATE ON users FOR EACH ROW
BEGIN
  IF NOT (OLD.password_hash <=> NEW.password_hash) THEN
    INSERT INTO auth_audit_log (event_type, user_id, email, hash_algo, details)
    VALUES ('PASSWORD_HASH_CHANGED', NEW.user_id, NEW.email, fn_hash_algo(NEW.password_hash), 'new hash stored');
  END IF;
  IF OLD.email_verified = 0 AND NEW.email_verified = 1 THEN
    INSERT INTO auth_audit_log (event_type, user_id, email, details)
    VALUES ('EMAIL_VERIFIED', NEW.user_id, NEW.email, 'verification completed');
  END IF;
END//
DELIMITER ;

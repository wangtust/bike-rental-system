-- OceanBase MySQL tenant; mirrors backend/app/models.py
-- For manual use: mysql -h127.0.0.1 -P2881 -uroot@test -p < database/schema.sql
CREATE DATABASE IF NOT EXISTS bike_rental DEFAULT CHARACTER SET utf8mb4;
USE bike_rental;

CREATE TABLE IF NOT EXISTS users (
  id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(40) NOT NULL UNIQUE,
  full_name VARCHAR(60) NOT NULL,
  phone VARCHAR(24) NOT NULL UNIQUE,
  password_hash VARCHAR(180) NOT NULL,
  role VARCHAR(16) NOT NULL DEFAULT 'customer',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS rfid_cards (
  id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  card_no VARCHAR(32) NOT NULL UNIQUE,
  user_id INT NOT NULL,
  balance DECIMAL(12,2) NOT NULL DEFAULT 0,
  status VARCHAR(16) NOT NULL DEFAULT 'active',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_rfid_cards_user_id (user_id),
  CONSTRAINT fk_card_user FOREIGN KEY (user_id) REFERENCES users(id),
  CONSTRAINT ck_card_nonnegative CHECK (balance >= 0)
);
CREATE TABLE IF NOT EXISTS bicycles (
  id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  bike_no VARCHAR(32) NOT NULL UNIQUE,
  model VARCHAR(80) NOT NULL DEFAULT '城市通勤车',
  location VARCHAR(120) NOT NULL DEFAULT '中心站',
  status VARCHAR(16) NOT NULL DEFAULT 'available',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS rental_records (
  id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  card_id INT NOT NULL,
  bicycle_id INT NOT NULL,
  rented_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  returned_at DATETIME NULL,
  amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  status VARCHAR(16) NOT NULL DEFAULT 'renting',
  INDEX ix_rental_card_started (card_id,rented_at),
  INDEX ix_rental_bike_status (bicycle_id,status),
  CONSTRAINT fk_rental_card FOREIGN KEY(card_id) REFERENCES rfid_cards(id),
  CONSTRAINT fk_rental_bike FOREIGN KEY(bicycle_id) REFERENCES bicycles(id)
);
CREATE TABLE IF NOT EXISTS recharge_terminals (
  id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  terminal_no VARCHAR(32) NOT NULL UNIQUE,
  name VARCHAR(80) NOT NULL,
  location VARCHAR(120) NOT NULL,
  status VARCHAR(16) NOT NULL DEFAULT 'active'
);
CREATE TABLE IF NOT EXISTS recharge_records (
  id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  card_id INT NOT NULL,
  terminal_id INT NOT NULL,
  amount DECIMAL(12,2) NOT NULL,
  balance_before DECIMAL(12,2) NOT NULL,
  balance_after DECIMAL(12,2) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_recharge_card_created (card_id,created_at),
  CONSTRAINT fk_recharge_card FOREIGN KEY(card_id) REFERENCES rfid_cards(id),
  CONSTRAINT fk_recharge_terminal FOREIGN KEY(terminal_id) REFERENCES recharge_terminals(id)
);

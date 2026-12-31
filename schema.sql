CREATE DATABASE IF NOT EXISTS banking_fraud_db
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE banking_fraud_db;

CREATE TABLE IF NOT EXISTS customers (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    phone VARCHAR(20) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS admins (
    admin_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS accounts (
    account_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    account_number VARCHAR(20) NOT NULL UNIQUE,
    balance DECIMAL(14,2) NOT NULL DEFAULT 0.00,
    account_status ENUM('ACTIVE','FROZEN','CLOSED') NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_accounts_customer FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    INDEX idx_accounts_customer (customer_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS transactions (
    transaction_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    sender_account VARCHAR(20) NULL,
    receiver_account VARCHAR(20) NULL,
    amount DECIMAL(14,2) NOT NULL,
    transaction_type ENUM('TRANSFER','DEPOSIT','WITHDRAWAL') NOT NULL,
    risk_score TINYINT UNSIGNED NOT NULL DEFAULT 0,
    transaction_status ENUM('SUCCESS','FAILED','PENDING_VERIFICATION','ON_HOLD','REJECTED') NOT NULL,
    request_key CHAR(36) NOT NULL UNIQUE,
    transaction_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_tx_sender FOREIGN KEY (sender_account)
        REFERENCES accounts(account_number) ON DELETE RESTRICT,
    CONSTRAINT fk_tx_receiver FOREIGN KEY (receiver_account)
        REFERENCES accounts(account_number) ON DELETE RESTRICT,
    CONSTRAINT chk_tx_amount CHECK (amount > 0),
    INDEX idx_tx_sender_date (sender_account, transaction_date),
    INDEX idx_tx_receiver_date (receiver_account, transaction_date),
    INDEX idx_tx_status_date (transaction_status, transaction_date)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS fraud_alerts (
    alert_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    transaction_id BIGINT NOT NULL UNIQUE,
    risk_level ENUM('LOW','MEDIUM','HIGH') NOT NULL,
    fraud_reason TEXT NOT NULL,
    review_status ENUM('OPEN','APPROVED','REJECTED','RESOLVED') NOT NULL DEFAULT 'OPEN',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_alert_transaction FOREIGN KEY (transaction_id)
        REFERENCES transactions(transaction_id) ON DELETE CASCADE,
    INDEX idx_alert_review (review_status, risk_level)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS notifications (
    notification_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    message VARCHAR(255) NOT NULL,
    notification_type ENUM('SUCCESS','WARNING','INFO') NOT NULL DEFAULT 'INFO',
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_notification_customer FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id) ON DELETE CASCADE,
    INDEX idx_notification_customer (customer_id, is_read)
) ENGINE=InnoDB;

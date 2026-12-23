-- Hostel Complaint Management System Database Schema (MySQL 8+)

CREATE DATABASE IF NOT EXISTS hostel_complaints_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE hostel_complaints_db;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('student', 'warden', 'staff') NOT NULL DEFAULT 'student',
    department VARCHAR(100) NULL,
    hostel_block VARCHAR(50) NULL,
    room_number VARCHAR(20) NULL,
    phone VARCHAR(30) NULL,
    telegram_chat_id VARCHAR(64) NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS complaints (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    title VARCHAR(200) NULL,
    description TEXT NOT NULL,
    source VARCHAR(50) NOT NULL DEFAULT 'web',
    category VARCHAR(50) NULL,
    priority ENUM('Low', 'Medium', 'High') NULL,
    summary TEXT NULL,
    is_sensitive BOOLEAN NOT NULL DEFAULT FALSE,
    human_approved BOOLEAN NOT NULL DEFAULT FALSE,
    approved_by INT NULL,
    assigned_department VARCHAR(100) NULL,
    assigned_worker_id INT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'Submitted',
    escalated_to_warden BOOLEAN NOT NULL DEFAULT FALSE,
    deadline_at DATETIME NULL,
    langgraph_thread_id VARCHAR(100) NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_complaints_student FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_complaints_approver FOREIGN KEY (approved_by) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT fk_complaints_worker FOREIGN KEY (assigned_worker_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_complaints_student (student_id),
    INDEX idx_complaints_worker (assigned_worker_id),
    INDEX idx_complaints_status (status),
    INDEX idx_complaints_deadline (deadline_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS complaint_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    complaint_id INT NOT NULL,
    actor VARCHAR(100) NOT NULL,
    action VARCHAR(100) NOT NULL,
    details TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_logs_complaint FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE,
    INDEX idx_logs_complaint (complaint_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    complaint_id INT NULL,
    channel VARCHAR(30) NOT NULL DEFAULT 'console',
    recipient VARCHAR(150) NOT NULL,
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    delivered BOOLEAN NOT NULL DEFAULT TRUE,
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_notif_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT fk_notif_complaint FOREIGN KEY (complaint_id) REFERENCES complaints(id) ON DELETE CASCADE,
    INDEX idx_notif_user (user_id),
    INDEX idx_notif_complaint (complaint_id),
    INDEX idx_notif_read (is_read)
) ENGINE=InnoDB;

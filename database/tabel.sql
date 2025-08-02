-- Velodrome Database Schema for MySQL

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    role VARCHAR(20) DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS vehicle_detections (
    id INT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    camera_id VARCHAR(20) NOT NULL,
    vehicle_type VARCHAR(20) NOT NULL,
    license_plate VARCHAR(20),
    confidence FLOAT,
    image_path VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS person_detections (
    id INT AUTO_INCREMENT PRIMARY KEY,
    timestamp DATETIME NOT NULL,
    camera_id VARCHAR(20) NOT NULL,
    track_id INT NOT NULL,
    gender VARCHAR(10),
    age_group VARCHAR(10),
    direction VARCHAR(10),
    confidence FLOAT,
    image_path VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS daily_stats (
    id INT AUTO_INCREMENT PRIMARY KEY,
    date DATE NOT NULL,
    camera_id VARCHAR(20) NOT NULL,
    total_vehicles INT DEFAULT 0,
    cars INT DEFAULT 0,
    motorcycles INT DEFAULT 0,
    other_vehicles INT DEFAULT 0,
    total_persons INT DEFAULT 0,
    persons_in INT DEFAULT 0,
    persons_out INT DEFAULT 0,
    males INT DEFAULT 0,
    females INT DEFAULT 0,
    unknown_gender INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY date_camera (date, camera_id)
);

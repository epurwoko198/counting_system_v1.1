
"""
Database connection and operations for Velodrome system.
Supports both MySQL and SQLite as fallback.
"""
import os
import logging
import sqlite3
from datetime import datetime
import mysql.connector
from mysql.connector import Error
import pandas as pd
import sys

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

# Ensure database directory exists
os.makedirs(os.path.dirname(config.SQLITE_DB_PATH), exist_ok=True)

# Set up logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=config.LOG_FORMAT,
    datefmt=config.LOG_DATE_FORMAT
)
logger = logging.getLogger("database")

class Database:
    """Database connection and operations handler."""
    
    def __init__(self):
        """Initialize database connection."""
        self.connection = None
        self.cursor = None
        self.db_type = None
        self.connect()
        self.setup_tables()
    
    def connect(self):
        """Establish database connection, falling back to SQLite if MySQL fails."""
        try:
            # Try MySQL connection first
            self.connection = mysql.connector.connect(**config.DB_CONFIG)
            if self.connection.is_connected():
                self.cursor = self.connection.cursor()
                self.db_type = "mysql"
                logger.info("Connected to MySQL database")
                return
        except Error as e:
            logger.warning(f"MySQL connection failed: {e}")
        
        # Fallback to SQLite
        try:
            self.connection = sqlite3.connect(config.SQLITE_DB_PATH, check_same_thread=False)
            self.cursor = self.connection.cursor()
            self.db_type = "sqlite"
            logger.info(f"Connected to SQLite database at {config.SQLITE_DB_PATH}")
        except sqlite3.Error as e:
            logger.error(f"SQLite connection failed: {e}")
            raise
    
    def setup_tables(self):
        """Create necessary tables if they don't exist."""
        if self.db_type == "mysql":
            # MySQL table creation
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    password VARCHAR(255) NOT NULL,
                    email VARCHAR(100) UNIQUE NOT NULL,
                    role VARCHAR(20) DEFAULT 'user',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS vehicle_detections (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    timestamp DATETIME NOT NULL,
                    camera_id VARCHAR(20) NOT NULL,
                    vehicle_type VARCHAR(20) NOT NULL,
                    license_plate VARCHAR(20),
                    confidence FLOAT,
                    image_path VARCHAR(255),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            self.cursor.execute("""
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
                )
            """)
            
            self.cursor.execute("""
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
                )
            """)
            
            # Create default admin user if not exists
            self.cursor.execute("""
                INSERT IGNORE INTO users (username, password, email, role)
                VALUES (%s, %s, %s, 'admin')
            """, (
                config.DEFAULT_ADMIN["username"],
                config.DEFAULT_ADMIN["password"],  # In production, use password hashing
                config.DEFAULT_ADMIN["email"]
            ))
            
            self.connection.commit()
            
        else:
            # SQLite table creation
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    role TEXT DEFAULT 'user',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS vehicle_detections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    camera_id TEXT NOT NULL,
                    vehicle_type TEXT NOT NULL,
                    license_plate TEXT,
                    confidence REAL,
                    image_path TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS person_detections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME NOT NULL,
                    camera_id TEXT NOT NULL,
                    track_id INTEGER NOT NULL,
                    gender TEXT,
                    age_group TEXT,
                    direction TEXT,
                    confidence REAL,
                    image_path TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            self.cursor.execute("""
                CREATE TABLE IF NOT EXISTS daily_stats (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date DATE NOT NULL,
                    camera_id TEXT NOT NULL,
                    total_vehicles INTEGER DEFAULT 0,
                    cars INTEGER DEFAULT 0,
                    motorcycles INTEGER DEFAULT 0,
                    other_vehicles INTEGER DEFAULT 0,
                    total_persons INTEGER DEFAULT 0,
                    persons_in INTEGER DEFAULT 0,
                    persons_out INTEGER DEFAULT 0,
                    males INTEGER DEFAULT 0,
                    females INTEGER DEFAULT 0,
                    unknown_gender INTEGER DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(date, camera_id)
                )
            """)
            
            # Check if admin user exists
            self.cursor.execute("SELECT COUNT(*) FROM users WHERE username = ?", (config.DEFAULT_ADMIN["username"],))
            if self.cursor.fetchone()[0] == 0:
                # Create default admin user
                self.cursor.execute("""
                    INSERT INTO users (username, password, email, role)
                    VALUES (?, ?, ?, 'admin')
                """, (
                    config.DEFAULT_ADMIN["username"],
                    config.DEFAULT_ADMIN["password"],  # In production, use password hashing
                    config.DEFAULT_ADMIN["email"]
                ))
            
            self.connection.commit()
    
    def insert_vehicle_detection(self, timestamp, camera_id, vehicle_type, license_plate=None, confidence=None, image_path=None):
        """Insert vehicle detection record."""
        try:
            if self.db_type == "mysql":
                query = """
                    INSERT INTO vehicle_detections 
                    (timestamp, camera_id, vehicle_type, license_plate, confidence, image_path)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """
            else:
                query = """
                    INSERT INTO vehicle_detections 
                    (timestamp, camera_id, vehicle_type, license_plate, confidence, image_path)
                    VALUES (?, ?, ?, ?, ?, ?)
                """
            
            self.cursor.execute(query, (
                timestamp,
                camera_id,
                vehicle_type,
                license_plate,
                confidence,
                image_path
            ))
            self.connection.commit()
            return True
        except Exception as e:
            logger.error(f"Error inserting vehicle detection: {e}")
            return False
    
    def insert_person_detection(self, timestamp, camera_id, track_id, gender=None, age_group=None, 
                               direction=None, confidence=None, image_path=None):
        """Insert person detection record."""
        try:
            if self.db_type == "mysql":
                query = """
                    INSERT INTO person_detections 
                    (timestamp, camera_id, track_id, gender, age_group, direction, confidence, image_path)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """
            else:
                query = """
                    INSERT INTO person_detections 
                    (timestamp, camera_id, track_id, gender, age_group, direction, confidence, image_path)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """
            
            self.cursor.execute(query, (
                timestamp,
                camera_id,
                track_id,
                gender,
                age_group,
                direction,
                confidence,
                image_path
            ))
            self.connection.commit()
            return True
        except Exception as e:
            logger.error(f"Error inserting person detection: {e}")
            return False
    
    def update_daily_stats(self, date, camera_id, stats):
        """Update daily statistics."""
        try:
            # Check if record exists
            if self.db_type == "mysql":
                self.cursor.execute(
                    "SELECT id FROM daily_stats WHERE date = %s AND camera_id = %s",
                    (date, camera_id)
                )
            else:
                self.cursor.execute(
                    "SELECT id FROM daily_stats WHERE date = ? AND camera_id = ?",
                    (date, camera_id)
                )
            
            result = self.cursor.fetchone()
            
            if result:
                # Update existing record
                if self.db_type == "mysql":
                    query = """
                        UPDATE daily_stats SET
                        total_vehicles = %s,
                        cars = %s,
                        motorcycles = %s,
                        other_vehicles = %s,
                        total_persons = %s,
                        persons_in = %s,
                        persons_out = %s,
                        males = %s,
                        females = %s,
                        unknown_gender = %s
                        WHERE date = %s AND camera_id = %s
                    """
                else:
                    query = """
                        UPDATE daily_stats SET
                        total_vehicles = ?,
                        cars = ?,
                        motorcycles = ?,
                        other_vehicles = ?,
                        total_persons = ?,
                        persons_in = ?,
                        persons_out = ?,
                        males = ?,
                        females = ?,
                        unknown_gender = ?
                        WHERE date = ? AND camera_id = ?
                    """
                
                self.cursor.execute(query, (
                    stats.get('total_vehicles', 0),
                    stats.get('cars', 0),
                    stats.get('motorcycles', 0),
                    stats.get('other_vehicles', 0),
                    stats.get('total_persons', 0),
                    stats.get('persons_in', 0),
                    stats.get('persons_out', 0),
                    stats.get('males', 0),
                    stats.get('females', 0),
                    stats.get('unknown_gender', 0),
                    date,
                    camera_id
                ))
            else:
                # Insert new record
                if self.db_type == "mysql":
                    query = """
                        INSERT INTO daily_stats
                        (date, camera_id, total_vehicles, cars, motorcycles, other_vehicles,
                        total_persons, persons_in, persons_out, males, females, unknown_gender)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """
                else:
                    query = """
                        INSERT INTO daily_stats
                        (date, camera_id, total_vehicles, cars, motorcycles, other_vehicles,
                        total_persons, persons_in, persons_out, males, females, unknown_gender)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                
                self.cursor.execute(query, (
                    date,
                    camera_id,
                    stats.get('total_vehicles', 0),
                    stats.get('cars', 0),
                    stats.get('motorcycles', 0),
                    stats.get('other_vehicles', 0),
                    stats.get('total_persons', 0),
                    stats.get('persons_in', 0),
                    stats.get('persons_out', 0),
                    stats.get('males', 0),
                    stats.get('females', 0),
                    stats.get('unknown_gender', 0)
                ))
            
            self.connection.commit()
            return True
        except Exception as e:
            logger.error(f"Error updating daily stats: {e}")
            return False
    
    def get_daily_stats(self, date=None, camera_id=None):
        """Get daily statistics for reporting."""
        try:
            conditions = []
            params = []
            
            if date:
                conditions.append("date = ?")
                params.append(date)
            
            if camera_id:
                conditions.append("camera_id = ?")
                params.append(camera_id)
            
            where_clause = " AND ".join(conditions) if conditions else "1=1"
            
            query = f"SELECT * FROM daily_stats WHERE {where_clause} ORDER BY date DESC, camera_id"
            
            self.cursor.execute(query, params)
            columns = [desc[0] for desc in self.cursor.description]
            results = [dict(zip(columns, row)) for row in self.cursor.fetchall()]
            
            return results
        except Exception as e:
            logger.error(f"Error getting daily stats: {e}")
            return []
    
    def get_vehicle_detections(self, start_date=None, end_date=None, camera_id=None, vehicle_type=None):
        """Get vehicle detections for reporting."""
        try:
            conditions = []
            params = []
            
            if start_date:
                conditions.append("DATE(timestamp) >= ?")
                params.append(start_date)
            
            if end_date:
                conditions.append("DATE(timestamp) <= ?")
                params.append(end_date)
            
            if camera_id:
                conditions.append("camera_id = ?")
                params.append(camera_id)
            
            if vehicle_type:
                conditions.append("vehicle_type = ?")
                params.append(vehicle_type)
            
            where_clause = " AND ".join(conditions) if conditions else "1=1"
            
            query = f"SELECT * FROM vehicle_detections WHERE {where_clause} ORDER BY timestamp DESC"
            
            self.cursor.execute(query, params)
            columns = [desc[0] for desc in self.cursor.description]
            results = [dict(zip(columns, row)) for row in self.cursor.fetchall()]
            
            return results
        except Exception as e:
            logger.error(f"Error getting vehicle detections: {e}")
            return []
    
    def get_person_detections(self, start_date=None, end_date=None, camera_id=None, gender=None, direction=None):
        """Get person detections for reporting."""
        try:
            conditions = []
            params = []
            
            if start_date:
                conditions.append("DATE(timestamp) >= ?")
                params.append(start_date)
            
            if end_date:
                conditions.append("DATE(timestamp) <= ?")
                params.append(end_date)
            
            if camera_id:
                conditions.append("camera_id = ?")
                params.append(camera_id)
            
            if gender:
                conditions.append("gender = ?")
                params.append(gender)
            
            if direction:
                conditions.append("direction = ?")
                params.append(direction)
            
            where_clause = " AND ".join(conditions) if conditions else "1=1"
            
            query = f"SELECT * FROM person_detections WHERE {where_clause} ORDER BY timestamp DESC"
            
            self.cursor.execute(query, params)
            columns = [desc[0] for desc in self.cursor.description]
            results = [dict(zip(columns, row)) for row in self.cursor.fetchall()]
            
            return results
        except Exception as e:
            logger.error(f"Error getting person detections: {e}")
            return []
    
    def export_to_dataframe(self, query, params=None):
        """Execute query and return results as pandas DataFrame."""
        try:
            if params:
                self.cursor.execute(query, params)
            else:
                self.cursor.execute(query)
            
            columns = [desc[0] for desc in self.cursor.description]
            data = self.cursor.fetchall()
            
            return pd.DataFrame(data, columns=columns)
        except Exception as e:
            logger.error(f"Error exporting to DataFrame: {e}")
            return pd.DataFrame()
    
    def close(self):
        """Close database connection."""
        if self.connection:
            if self.cursor:
                self.cursor.close()
            self.connection.close()
            logger.info("Database connection closed")

# Singleton instance
db_instance = None

def get_db():
    """Get or create database instance."""
    global db_instance
    if db_instance is None:
        db_instance = Database()
    return db_instance

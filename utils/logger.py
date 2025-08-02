
"""
Logger utility for Velodrome system.
Handles logging to CSV files and database.
"""
import os
import csv
import logging
import pandas as pd
from datetime import datetime
import sys

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from database.db import get_db

# Set up logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=config.LOG_FORMAT,
    datefmt=config.LOG_DATE_FORMAT
)
logger = logging.getLogger("velodrome_logger")

class DataLogger:
    """Data logger for vehicle and person detections."""
    
    def __init__(self):
        """Initialize the data logger."""
        self.db = get_db()
        self.today = datetime.now().strftime("%Y-%m-%d")
        self.log_file = os.path.join(
            config.LOGS_DIR, 
            f"{config.LOG_FILE_PREFIX}{self.today}{config.LOG_FILE_EXT}"
        )
        self.ensure_log_file()
        
        # Statistics counters
        self.stats = {}
        self.initialize_stats()
    
    def initialize_stats(self):
        """Initialize statistics counters for each camera."""
        for camera_id in config.CAMERA_SOURCES:
            if camera_id not in self.stats:
                self.stats[camera_id] = {
                    'total_vehicles': 0,
                    'cars': 0,
                    'motorcycles': 0,
                    'other_vehicles': 0,
                    'total_persons': 0,
                    'persons_in': 0,
                    'persons_out': 0,
                    'males': 0,
                    'females': 0,
                    'unknown_gender': 0,
                    'unique_ids': set()  # For tracking unique person IDs
                }
    
    def ensure_log_file(self):
        """Ensure log file exists with headers."""
        if not os.path.exists(self.log_file):
            os.makedirs(os.path.dirname(self.log_file), exist_ok=True)
            with open(self.log_file, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'timestamp', 'camera_id', 'detection_type', 'object_id',
                    'object_type', 'gender', 'age_group', 'direction',
                    'license_plate', 'confidence', 'image_path'
                ])
    
    def log_vehicle(self, timestamp, camera_id, vehicle_type, license_plate=None, 
                   confidence=None, image_path=None):
        """Log vehicle detection to CSV and database."""
        try:
            # Update statistics
            if camera_id not in self.stats:
                self.initialize_stats()
            
            self.stats[camera_id]['total_vehicles'] += 1
            if vehicle_type.lower() == 'car':
                self.stats[camera_id]['cars'] += 1
            elif vehicle_type.lower() == 'motorcycle':
                self.stats[camera_id]['motorcycles'] += 1
            else:
                self.stats[camera_id]['other_vehicles'] += 1
            
            # Log to CSV
            with open(self.log_file, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                    camera_id,
                    'vehicle',
                    '',  # No object ID for vehicles
                    vehicle_type,
                    '',  # No gender for vehicles
                    '',  # No age group for vehicles
                    '',  # No direction for vehicles
                    license_plate if license_plate else '',
                    f"{confidence:.2f}" if confidence else '',
                    image_path if image_path else ''
                ])
            
            # Log to database
            self.db.insert_vehicle_detection(
                timestamp, camera_id, vehicle_type, license_plate, confidence, image_path
            )
            
            # Update daily stats in database
            self.update_daily_stats(camera_id)
            
            logger.debug(f"Logged {vehicle_type} detection from {camera_id}")
            return True
        except Exception as e:
            logger.error(f"Error logging vehicle detection: {e}")
            return False
    
    def log_person(self, timestamp, camera_id, track_id, gender=None, age_group=None, 
                  direction=None, confidence=None, image_path=None):
        """Log person detection to CSV and database."""
        try:
            # Update statistics
            if camera_id not in self.stats:
                self.initialize_stats()
            
            # Check if this is a new unique ID
            if track_id not in self.stats[camera_id]['unique_ids']:
                self.stats[camera_id]['unique_ids'].add(track_id)
                self.stats[camera_id]['total_persons'] += 1
            
            if direction:
                if direction.lower() == 'in':
                    self.stats[camera_id]['persons_in'] += 1
                elif direction.lower() == 'out':
                    self.stats[camera_id]['persons_out'] += 1
            
            if gender:
                if gender.lower() == 'male':
                    self.stats[camera_id]['males'] += 1
                elif gender.lower() == 'female':
                    self.stats[camera_id]['females'] += 1
                else:
                    self.stats[camera_id]['unknown_gender'] += 1
            else:
                self.stats[camera_id]['unknown_gender'] += 1
            
            # Log to CSV
            with open(self.log_file, 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                    camera_id,
                    'person',
                    track_id,
                    'person',
                    gender if gender else 'unknown',
                    age_group if age_group else '',
                    direction if direction else '',
                    '',  # No license plate for persons
                    f"{confidence:.2f}" if confidence else '',
                    image_path if image_path else ''
                ])
            
            # Log to database
            self.db.insert_person_detection(
                timestamp, camera_id, track_id, gender, age_group, direction, confidence, image_path
            )
            
            # Update daily stats in database
            self.update_daily_stats(camera_id)
            
            logger.debug(f"Logged person detection (ID: {track_id}) from {camera_id}")
            return True
        except Exception as e:
            logger.error(f"Error logging person detection: {e}")
            return False
    
    def update_daily_stats(self, camera_id):
        """Update daily statistics in database."""
        try:
            # Create a copy of stats without the set of unique IDs
            stats_copy = self.stats[camera_id].copy()
            stats_copy.pop('unique_ids', None)
            
            # Update database
            self.db.update_daily_stats(self.today, camera_id, stats_copy)
            return True
        except Exception as e:
            logger.error(f"Error updating daily stats: {e}")
            return False
    
    def export_to_excel(self, output_path=None):
        """Export today's log to Excel file."""
        try:
            if not output_path:
                output_path = os.path.join(
                    config.LOGS_DIR, 
                    f"{config.LOG_FILE_PREFIX}{self.today}.xlsx"
                )
            
            # Read CSV file
            df = pd.read_csv(self.log_file)
            
            # Write to Excel
            df.to_excel(output_path, index=False)
            logger.info(f"Exported log to Excel: {output_path}")
            return output_path
        except Exception as e:
            logger.error(f"Error exporting to Excel: {e}")
            return None
    
    def export_to_pdf(self, output_path=None):
        """Export today's log to PDF file."""
        try:
            from fpdf import FPDF
            
            if not output_path:
                output_path = os.path.join(
                    config.LOGS_DIR, 
                    f"{config.LOG_FILE_PREFIX}{self.today}.pdf"
                )
            
            # Read CSV file
            df = pd.read_csv(self.log_file)
            
            # Create PDF
            pdf = FPDF()
            pdf.add_page()
            
            # Add title
            pdf.set_font("Arial", "B", 16)
            pdf.cell(0, 10, f"Velodrome Detection Log - {self.today}", 0, 1, "C")
            pdf.ln(10)
            
            # Add statistics table
            pdf.set_font("Arial", "B", 12)
            pdf.cell(0, 10, "Statistics Summary", 0, 1, "L")
            pdf.set_font("Arial", "", 10)
            
            for camera_id, stats in self.stats.items():
                pdf.cell(0, 10, f"Camera: {camera_id}", 0, 1, "L")
                pdf.cell(60, 8, "Total Vehicles:", 1)
                pdf.cell(30, 8, str(stats['total_vehicles']), 1, 1)
                pdf.cell(60, 8, "Cars:", 1)
                pdf.cell(30, 8, str(stats['cars']), 1, 1)
                pdf.cell(60, 8, "Motorcycles:", 1)
                pdf.cell(30, 8, str(stats['motorcycles']), 1, 1)
                pdf.cell(60, 8, "Other Vehicles:", 1)
                pdf.cell(30, 8, str(stats['other_vehicles']), 1, 1)
                pdf.cell(60, 8, "Total Persons:", 1)
                pdf.cell(30, 8, str(stats['total_persons']), 1, 1)
                pdf.cell(60, 8, "Persons In:", 1)
                pdf.cell(30, 8, str(stats['persons_in']), 1, 1)
                pdf.cell(60, 8, "Persons Out:", 1)
                pdf.cell(30, 8, str(stats['persons_out']), 1, 1)
                pdf.cell(60, 8, "Males:", 1)
                pdf.cell(30, 8, str(stats['males']), 1, 1)
                pdf.cell(60, 8, "Females:", 1)
                pdf.cell(30, 8, str(stats['females']), 1, 1)
                pdf.cell(60, 8, "Unknown Gender:", 1)
                pdf.cell(30, 8, str(stats['unknown_gender']), 1, 1)
                pdf.ln(10)
            
            # Add detection log table (first 100 rows to keep PDF manageable)
            pdf.add_page()
            pdf.set_font("Arial", "B", 12)
            pdf.cell(0, 10, "Detection Log (First 100 entries)", 0, 1, "L")
            pdf.set_font("Arial", "B", 8)
            
            # Table header
            col_widths = [30, 20, 20, 15, 20, 20, 20, 20, 25]
            headers = ['Timestamp', 'Camera', 'Type', 'ID', 'Object', 'Gender', 'Direction', 'Plate', 'Conf.']
            
            for i, header in enumerate(headers):
                pdf.cell(col_widths[i], 10, header, 1)
            pdf.ln()
            
            # Table data
            pdf.set_font("Arial", "", 8)
            for i, row in df.head(100).iterrows():
                pdf.cell(col_widths[0], 10, str(row['timestamp']), 1)
                pdf.cell(col_widths[1], 10, str(row['camera_id']), 1)
                pdf.cell(col_widths[2], 10, str(row['detection_type']), 1)
                pdf.cell(col_widths[3], 10, str(row['object_id']), 1)
                pdf.cell(col_widths[4], 10, str(row['object_type']), 1)
                pdf.cell(col_widths[5], 10, str(row['gender']), 1)
                pdf.cell(col_widths[6], 10, str(row['direction']), 1)
                pdf.cell(col_widths[7], 10, str(row['license_plate']), 1)
                pdf.cell(col_widths[8], 10, str(row['confidence']), 1)
                pdf.ln()
            
            # Output PDF
            pdf.output(output_path)
            logger.info(f"Exported log to PDF: {output_path}")
            return output_path
        except Exception as e:
            logger.error(f"Error exporting to PDF: {e}")
            return None
    
    def get_daily_summary(self):
        """Get summary of today's statistics."""
        summary = {
            'date': self.today,
            'cameras': {}
        }
        
        for camera_id, stats in self.stats.items():
            # Create a copy of stats without the set of unique IDs
            camera_stats = stats.copy()
            camera_stats.pop('unique_ids', None)
            summary['cameras'][camera_id] = camera_stats
        
        return summary

# Singleton instance
data_logger_instance = None

def get_logger():
    """Get or create data logger instance."""
    global data_logger_instance
    if data_logger_instance is None:
        data_logger_instance = DataLogger()
    return data_logger_instance


"""
Configuration settings for the Velodrome Vehicle and Person Detection System.
"""
import os
from datetime import datetime
from dotenv import load_dotenv

# System paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(BASE_DIR, "models")
LOGS_DIR = os.path.join(BASE_DIR, "logs")
SNAPSHOTS_DIR = os.path.join(BASE_DIR, "snapshots")

# Ensure directories exist
for directory in [MODELS_DIR, LOGS_DIR, SNAPSHOTS_DIR]:
    os.makedirs(directory, exist_ok=True)

# Camera settings
CAMERA_SOURCES = {
    "cam01": 0,  # Default webcam (can be replaced with RTSP URL)
    # Add more cameras as needed
    # "cam02": "rtsp://username:password@ip_address:port/stream",
}

# Detection settings
DETECTION_CONFIDENCE = 0.5
DETECTION_INTERVAL = 1  # Process every Nth frame
DETECTION_CLASSES = {
    "person": 0,
    "bicycle": 1,
    "car": 2,
    "motorcycle": 3,
    "bus": 5,
    "truck": 7,
}

# YOLO model settings
YOLO_MODEL_PATH = os.path.join(MODELS_DIR, "yolov8n.pt")
YOLO_IMG_SIZE = 640

# Gender and Age detection settings
GENDER_MODEL_PATH = os.path.join(MODELS_DIR, "gender_net.caffemodel")
GENDER_PROTO_PATH = os.path.join(MODELS_DIR, "gender_deploy.prototxt")
AGE_MODEL_PATH = os.path.join(MODELS_DIR, "age_net.caffemodel")
AGE_PROTO_PATH = os.path.join(MODELS_DIR, "age_deploy.prototxt")

# Gender labels
GENDER_LIST = ['Male', 'Female']
AGE_LIST = ['0-2', '4-6', '8-12', '15-20', '25-32', '38-43', '48-53', '60+']

# Tracking settings
TRACKER_MAX_AGE = 30  # Maximum frames to keep track of disappeared objects
TRACKER_MIN_HITS = 3  # Minimum detection hits to start tracking
TRACKER_IOU_THRESHOLD = 0.3  # IOU threshold for tracking

# Load file .env
load_dotenv()

# Database settings
DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "database": os.getenv("DB_NAME"),
    "port": int(os.getenv("DB_PORT", 3306))
}

# Use SQLite as fallback if MySQL is not available
SQLITE_DB_PATH = os.path.join(BASE_DIR, "database", "velodrome.db")

# Logging settings
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
LOG_FILE_PREFIX = "counting_data_"
LOG_FILE_EXT = ".csv"

# Email settings
EMAIL_CONFIG = {
    "smtp_server": os.getenv("SMTP_SERVER"),
    "smtp_port": int(os.getenv("SMTP_PORT")),
    "sender_email": os.getenv("SENDER_EMAIL"),
    "sender_password": os.getenv("SENDER_PASSWORD"),
    "recipient_emails": os.getenv("RECIPIENT_EMAILS").split(","),  # Convert comma-separated to list
    "subject_prefix": os.getenv("EMAIL_SUBJECT_PREFIX"),
}

# Report scheduling
DAILY_REPORT_TIME = "23:59"  # Time to send daily report (24-hour format)

# Web dashboard settings
FLASK_SECRET_KEY = os.getenv("FLASK_SECRET_KEY")
#FLASK_SECRET_KEY = "velodrome_secret_key_change_this_in_production"
FLASK_DEBUG = False
FLASK_HOST = "0.0.0.0"
FLASK_PORT = 5000

# Default admin user
DEFAULT_ADMIN = {
    "username": os.getenv("ADMIN_USERNAME"),
    "password": os.getenv("ADMIN_PASSWORD"),
    "email": os.getenv("ADMIN_EMAIL"),
}

# Platform detection
import platform
PLATFORM = platform.system()  # 'Windows', 'Linux', etc.
IS_RASPBERRY_PI = os.path.exists('/sys/firmware/devicetree/base/model') and 'Raspberry Pi' in open('/sys/firmware/devicetree/base/model').read()

# Current date for file naming
CURRENT_DATE = datetime.now().strftime("%Y-%m-%d")

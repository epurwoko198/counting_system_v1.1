
"""
Main entry point for Velodrome Vehicle and Person Detection System.
"""
import os
import sys
import time
import logging
import threading
import argparse
from datetime import datetime

# Import project modules
import config
from camera_stream import get_camera_manager
from database.db import get_db
from utils.logger import get_logger
from utils.mailer import get_email_sender
from utils.scheduler import get_scheduler

# Set up logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=config.LOG_FORMAT,
    datefmt=config.LOG_DATE_FORMAT
)
logger = logging.getLogger("velodrome_main")

def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(description='Velodrome Vehicle and Person Detection System')
    
    parser.add_argument('--no-web', action='store_true', help='Run without web interface')
    parser.add_argument('--no-cameras', action='store_true', help='Run without starting cameras')
    parser.add_argument('--config', type=str, help='Path to custom config file')
    parser.add_argument('--camera', type=str, help='Specify a single camera to run (camera_id)')
    parser.add_argument('--debug', action='store_true', help='Enable debug mode')
    
    return parser.parse_args()

def start_cameras(camera_id=None):
    """Start cameras."""
    camera_manager = get_camera_manager()
    
    if camera_id:
        # Start specific camera
        camera = camera_manager.get_camera(camera_id)
        if camera:
            camera.start()
            logger.info(f"Camera {camera_id} started")
        else:
            logger.error(f"Camera {camera_id} not found")
    else:
        # Start all cameras
        camera_manager.start_all()
        logger.info("All cameras started")

def start_scheduler():
    """Start scheduler for automated tasks."""
    scheduler = get_scheduler()
    
    # Schedule daily report
    scheduler.schedule_daily_report()
    
    # Start scheduler
    scheduler.run_scheduler()
    logger.info("Scheduler started")

def start_web_interface():
    """Start web interface."""
    try:
        # Import Flask app
        from app import app
        
        # Run Flask app
        app.run(
            host=config.FLASK_HOST,
            port=config.FLASK_PORT,
            debug=config.FLASK_DEBUG
        )
    except Exception as e:
        logger.error(f"Error starting web interface: {e}")

def main():
    """Main entry point."""
    # Parse command line arguments
    args = parse_arguments()
    
    # Set debug mode if requested
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        config.FLASK_DEBUG = True
        logger.debug("Debug mode enabled")
    
    # Load custom config if provided
    if args.config:
        try:
            import importlib.util
            spec = importlib.util.spec_from_file_location("custom_config", args.config)
            custom_config = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(custom_config)
            
            # Update config with custom values
            for key, value in vars(custom_config).items():
                if key.isupper():  # Only update uppercase variables (constants)
                    setattr(config, key, value)
            
            logger.info(f"Loaded custom config from {args.config}")
        except Exception as e:
            logger.error(f"Error loading custom config: {e}")
    
    # Initialize database
    db = get_db()
    logger.info("Database initialized")
    
    # Initialize logger
    data_logger = get_logger()
    logger.info("Data logger initialized")
    
    # Initialize email sender
    email_sender = get_email_sender()
    logger.info("Email sender initialized")
    
    # Start scheduler
    scheduler_thread = threading.Thread(target=start_scheduler)
    scheduler_thread.daemon = True
    scheduler_thread.start()
    
    # Start cameras if not disabled
    if not args.no_cameras:
        cameras_thread = threading.Thread(target=start_cameras, args=(args.camera,))
        cameras_thread.daemon = True
        cameras_thread.start()
    
    # Start web interface if not disabled
    if not args.no_web:
        web_thread = threading.Thread(target=start_web_interface)
        web_thread.daemon = True
        web_thread.start()
    
    try:
        # Keep main thread alive
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, shutting down...")
        
        # Stop cameras
        camera_manager = get_camera_manager()
        camera_manager.stop_all()
        
        # Stop scheduler
        scheduler = get_scheduler()
        scheduler.stop_scheduler()
        
        # Close database connection
        db.close()
        
        logger.info("Shutdown complete")
        sys.exit(0)

if __name__ == "__main__":
    main()

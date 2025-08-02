
"""
Scheduler utility for Velodrome system.
Handles scheduling of automated tasks like daily reports.
"""
import os
import time
import logging
import threading
import schedule
from datetime import datetime, timedelta
import sys

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from utils.mailer import get_email_sender

# Set up logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=config.LOG_FORMAT,
    datefmt=config.LOG_DATE_FORMAT
)
logger = logging.getLogger("velodrome_scheduler")

class TaskScheduler:
    """Task scheduler for automated tasks."""
    
    def __init__(self):
        """Initialize the task scheduler."""
        self.email_sender = get_email_sender()
        self.stop_event = threading.Event()
        self.scheduler_thread = None
    
    def schedule_daily_report(self, time=config.DAILY_REPORT_TIME):
        """Schedule daily report email."""
        schedule.every().day.at(time).do(self.send_daily_report)
        logger.info(f"Scheduled daily report at {time}")
    
    def send_daily_report(self):
        """Send daily report email."""
        logger.info("Sending daily report...")
        success = self.email_sender.send_daily_report()
        if success:
            logger.info("Daily report sent successfully")
        else:
            logger.error("Failed to send daily report")
        return success
    
    def schedule_custom_task(self, task_func, interval=None, time=None, day=None):
        """Schedule a custom task."""
        if interval:
            # Schedule task to run at fixed intervals
            schedule.every(interval).seconds.do(task_func)
            logger.info(f"Scheduled task to run every {interval} seconds")
        elif time:
            # Schedule task to run at specific time
            if day:
                # Run on specific day at specific time
                if day.lower() == 'monday':
                    schedule.every().monday.at(time).do(task_func)
                elif day.lower() == 'tuesday':
                    schedule.every().tuesday.at(time).do(task_func)
                elif day.lower() == 'wednesday':
                    schedule.every().wednesday.at(time).do(task_func)
                elif day.lower() == 'thursday':
                    schedule.every().thursday.at(time).do(task_func)
                elif day.lower() == 'friday':
                    schedule.every().friday.at(time).do(task_func)
                elif day.lower() == 'saturday':
                    schedule.every().saturday.at(time).do(task_func)
                elif day.lower() == 'sunday':
                    schedule.every().sunday.at(time).do(task_func)
                logger.info(f"Scheduled task to run every {day} at {time}")
            else:
                # Run every day at specific time
                schedule.every().day.at(time).do(task_func)
                logger.info(f"Scheduled task to run daily at {time}")
        else:
            logger.error("No scheduling parameters provided")
            return False
        
        return True
    
    def run_scheduler(self):
        """Run the scheduler in a separate thread."""
        logger.info("Starting scheduler thread")
        
        def scheduler_loop():
            while not self.stop_event.is_set():
                schedule.run_pending()
                time.sleep(1)
        
        self.scheduler_thread = threading.Thread(target=scheduler_loop)
        self.scheduler_thread.daemon = True
        self.scheduler_thread.start()
    
    def stop_scheduler(self):
        """Stop the scheduler thread."""
        if self.scheduler_thread:
            logger.info("Stopping scheduler thread")
            self.stop_event.set()
            self.scheduler_thread.join(timeout=5)
            logger.info("Scheduler thread stopped")
    
    def clear_all_jobs(self):
        """Clear all scheduled jobs."""
        schedule.clear()
        logger.info("All scheduled jobs cleared")

# Singleton instance
scheduler_instance = None

def get_scheduler():
    """Get or create scheduler instance."""
    global scheduler_instance
    if scheduler_instance is None:
        scheduler_instance = TaskScheduler()
    return scheduler_instance

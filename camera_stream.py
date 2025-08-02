
"""
Camera stream module for Velodrome system.
Handles video capture, processing, detection, tracking, and logging.
"""
import os
import cv2
import time
import threading
import queue
import logging
import numpy as np
from datetime import datetime
import sys

# Import project modules
import config
from detectors.yolo_detector import YOLODetector
from detectors.gender_age import GenderAgeDetector
from detectors.anpr import ANPRDetector
from trackers.deep_sort_tracker import DeepSORTTracker
from utils.logger import get_logger
from utils.mailer import get_email_sender

# Set up logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=config.LOG_FORMAT,
    datefmt=config.LOG_DATE_FORMAT
)
logger = logging.getLogger("camera_stream")

class CameraStream:
    """Camera stream processor for detection and tracking."""
    
    def __init__(self, camera_id, source):
        """
        Initialize camera stream.
        
        Args:
            camera_id: Camera identifier
            source: Camera source (index or URL)
        """
        self.camera_id = camera_id
        self.source = source
        self.cap = None
        self.frame_width = 0
        self.frame_height = 0
        self.fps = 0
        
        # Processing flags
        self.running = False
        self.paused = False
        self.frame_count = 0
        self.last_log_time = time.time()
        
        # Initialize detectors and tracker
        self.yolo_detector = YOLODetector()
        self.gender_age_detector = GenderAgeDetector()
        self.anpr_detector = ANPRDetector()
        self.tracker = DeepSORTTracker()
        
        # Initialize logger
        self.data_logger = get_logger()
        self.email_sender = get_email_sender()
        
        # Frame queues for multi-threading
        self.input_queue = queue.Queue(maxsize=30)
        self.output_queue = queue.Queue(maxsize=30)
        
        # Processing threads
        self.capture_thread = None
        self.process_thread = None
        
        # Create snapshot directory for this camera
        self.snapshot_dir = os.path.join(config.SNAPSHOTS_DIR, camera_id)
        os.makedirs(self.snapshot_dir, exist_ok=True)
        
        logger.info(f"Initialized camera stream for {camera_id}")
    
    def start(self):
        """Start camera stream processing."""
        if self.running:
            logger.warning(f"Camera {self.camera_id} is already running")
            return False
        
        try:
            # Open video capture
            self.cap = cv2.VideoCapture(self.source)
            if not self.cap.isOpened():
                logger.error(f"Failed to open camera source: {self.source}")
                return False
            
            # Get video properties
            self.frame_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            self.frame_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            self.fps = int(self.cap.get(cv2.CAP_PROP_FPS))
            
            logger.info(f"Camera {self.camera_id} opened: {self.frame_width}x{self.frame_height} @ {self.fps}fps")
            
            # Set running flag
            self.running = True
            
            # Start processing threads
            self.capture_thread = threading.Thread(target=self._capture_loop)
            self.process_thread = threading.Thread(target=self._process_loop)
            
            self.capture_thread.daemon = True
            self.process_thread.daemon = True
            
            self.capture_thread.start()
            self.process_thread.start()
            
            logger.info(f"Camera {self.camera_id} processing started")
            return True
        except Exception as e:
            logger.error(f"Error starting camera {self.camera_id}: {e}")
            self.stop()
            return False
    
    def stop(self):
        """Stop camera stream processing."""
        self.running = False
        
        # Wait for threads to finish
        if self.capture_thread and self.capture_thread.is_alive():
            self.capture_thread.join(timeout=5)
        
        if self.process_thread and self.process_thread.is_alive():
            self.process_thread.join(timeout=5)
        
        # Release video capture
        if self.cap and self.cap.isOpened():
            self.cap.release()
        
        logger.info(f"Camera {self.camera_id} stopped")
    
    def pause(self):
        """Pause processing."""
        self.paused = True
        logger.info(f"Camera {self.camera_id} paused")
    
    def resume(self):
        """Resume processing."""
        self.paused = False
        logger.info(f"Camera {self.camera_id} resumed")
    
    def _capture_loop(self):
        """Capture frames from camera and put them in the input queue."""
        while self.running:
            if self.paused:
                time.sleep(0.1)
                continue
            
            ret, frame = self.cap.read()
            
            if not ret:
                logger.warning(f"Failed to read frame from camera {self.camera_id}")
                # Try to reconnect
                time.sleep(1)
                self.cap.release()
                self.cap = cv2.VideoCapture(self.source)
                continue
            
            # Put frame in input queue, drop if queue is full
            try:
                self.input_queue.put(frame, block=False)
            except queue.Full:
                pass
    
    def _process_loop(self):
        """Process frames from input queue."""
        while self.running:
            if self.paused:
                time.sleep(0.1)
                continue
            
            try:
                # Get frame from input queue
                frame = self.input_queue.get(timeout=1)
                self.frame_count += 1
                
                # Skip frames based on detection interval
                if self.frame_count % config.DETECTION_INTERVAL != 0:
                    # Put original frame in output queue
                    try:
                        self.output_queue.put(frame, block=False)
                    except queue.Full:
                        pass
                    continue
                
                # Process frame
                processed_frame = self._process_frame(frame)
                
                # Put processed frame in output queue
                try:
                    self.output_queue.put(processed_frame, block=False)
                except queue.Full:
                    pass
                
                # Log performance every 10 seconds
                current_time = time.time()
                if current_time - self.last_log_time > 10:
                    logger.debug(f"Camera {self.camera_id} processing at {self.frame_count / (current_time - self.last_log_time):.2f} FPS")
                    self.frame_count = 0
                    self.last_log_time = current_time
            
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"Error processing frame from camera {self.camera_id}: {e}")
    
    def _process_frame(self, frame):
        """
        Process a single frame.
        
        Args:
            frame: Input frame
            
        Returns:
            Processed frame with detections and tracking
        """
        try:
            # Create a copy of the frame for processing
            processed_frame = frame.copy()
            timestamp = datetime.now()
            
            # Detect objects using YOLO
            detections = self.yolo_detector.detect(frame)
            
            # Update tracker with detections
            tracks = self.tracker.update(detections, self.frame_height)
            
            # Process each track
            for track in tracks:
                if track.class_name.lower() == 'person':
                    # Process person track
                    self._process_person_track(frame, track, timestamp)
                
                elif track.class_name.lower() in ['car', 'truck', 'bus', 'motorcycle', 'bicycle']:
                    # Process vehicle track
                    self._process_vehicle_track(frame, track, timestamp)
            
            # Draw tracks on frame
            processed_frame = self.tracker.draw_tracks(processed_frame)
            
            # Add timestamp and camera ID
            cv2.putText(
                processed_frame,
                f"{self.camera_id} - {timestamp.strftime('%Y-%m-%d %H:%M:%S')}",
                (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                1,
                (255, 255, 255),
                2
            )
            
            return processed_frame
        except Exception as e:
            logger.error(f"Error in frame processing: {e}")
            return frame
    
    def _process_person_track(self, frame, track, timestamp):
        """
        Process a person track.
        
        Args:
            frame: Input frame
            track: Person track
            timestamp: Current timestamp
        """
        try:
            # Extract person image from frame
            x1, y1, x2, y2 = track.bbox
            person_img = frame[y1:y2, x1:x2]
            
            # Skip if image is too small
            if person_img.size == 0 or person_img.shape[0] < 20 or person_img.shape[1] < 20:
                return
            
            # Detect gender and age if not already detected
            if track.gender is None or track.age_group is None:
                gender, age_group, gender_conf, age_conf = self.gender_age_detector.predict_gender_age(person_img)
                
                if gender and gender_conf > 0.6:
                    track.gender = gender
                
                if age_group and age_conf > 0.6:
                    track.age_group = age_group
            
            # Save snapshot for new detections or significant updates
            if track.hits <= 3 or (track.gender and track.age_group and track.direction):
                snapshot_path = self._save_snapshot(frame, track, 'person')
                
                # Log to database and CSV
                self.data_logger.log_person(
                    timestamp,
                    self.camera_id,
                    track.id,
                    track.gender,
                    track.age_group,
                    track.direction,
                    track.confidence,
                    snapshot_path
                )
        except Exception as e:
            logger.error(f"Error processing person track: {e}")
    
    def _process_vehicle_track(self, frame, track, timestamp):
        """
        Process a vehicle track.
        
        Args:
            frame: Input frame
            track: Vehicle track
            timestamp: Current timestamp
        """
        try:
            # Extract vehicle image from frame
            x1, y1, x2, y2 = track.bbox
            vehicle_img = frame[y1:y2, x1:x2]
            
            # Skip if image is too small
            if vehicle_img.size == 0 or vehicle_img.shape[0] < 30 or vehicle_img.shape[1] < 30:
                return
            
            # Detect license plate if not already detected or confidence is low
            if track.license_plate is None or track.license_confidence < 0.7:
                plate_text, confidence, plate_bbox, plate_img = self.anpr_detector.process_vehicle(vehicle_img)
                
                if plate_text and confidence > track.license_confidence:
                    track.license_plate = plate_text
                    track.license_confidence = confidence
            
            # Save snapshot for new detections or when license plate is detected
            if track.hits <= 3 or (track.license_plate and track.hits % 10 == 0):
                snapshot_path = self._save_snapshot(frame, track, 'vehicle')
                
                # Log to database and CSV
                self.data_logger.log_vehicle(
                    timestamp,
                    self.camera_id,
                    track.class_name,
                    track.license_plate,
                    track.confidence,
                    snapshot_path
                )
        except Exception as e:
            logger.error(f"Error processing vehicle track: {e}")
    
    def _save_snapshot(self, frame, track, detection_type):
        """
        Save a snapshot of the detection.
        
        Args:
            frame: Input frame
            track: Track object
            detection_type: Type of detection ('person' or 'vehicle')
            
        Returns:
            Path to saved snapshot
        """
        try:
            # Create snapshot filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{detection_type}_{track.id}_{timestamp}.jpg"
            filepath = os.path.join(self.snapshot_dir, filename)
            
            # Extract region of interest
            x1, y1, x2, y2 = track.bbox
            # Add some margin
            margin_x = int((x2 - x1) * 0.1)
            margin_y = int((y2 - y1) * 0.1)
            x1 = max(0, x1 - margin_x)
            y1 = max(0, y1 - margin_y)
            x2 = min(frame.shape[1], x2 + margin_x)
            y2 = min(frame.shape[0], y2 + margin_y)
            
            roi = frame[y1:y2, x1:x2]
            
            # Save snapshot
            cv2.imwrite(filepath, roi)
            
            return filepath
        except Exception as e:
            logger.error(f"Error saving snapshot: {e}")
            return None
    
    def get_latest_frame(self):
        """Get the latest processed frame."""
        try:
            return self.output_queue.get(block=False)
        except queue.Empty:
            return None

class CameraManager:
    """Manager for multiple camera streams."""
    
    def __init__(self):
        """Initialize camera manager."""
        self.cameras = {}
        self.running = False
        self.monitor_thread = None
    
    def add_camera(self, camera_id, source):
        """
        Add a camera to the manager.
        
        Args:
            camera_id: Camera identifier
            source: Camera source (index or URL)
            
        Returns:
            True if camera was added successfully, False otherwise
        """
        if camera_id in self.cameras:
            logger.warning(f"Camera {camera_id} already exists")
            return False
        
        try:
            camera = CameraStream(camera_id, source)
            self.cameras[camera_id] = camera
            logger.info(f"Added camera {camera_id}")
            return True
        except Exception as e:
            logger.error(f"Error adding camera {camera_id}: {e}")
            return False
    
    def remove_camera(self, camera_id):
        """
        Remove a camera from the manager.
        
        Args:
            camera_id: Camera identifier
            
        Returns:
            True if camera was removed successfully, False otherwise
        """
        if camera_id not in self.cameras:
            logger.warning(f"Camera {camera_id} does not exist")
            return False
        
        try:
            camera = self.cameras[camera_id]
            camera.stop()
            del self.cameras[camera_id]
            logger.info(f"Removed camera {camera_id}")
            return True
        except Exception as e:
            logger.error(f"Error removing camera {camera_id}: {e}")
            return False
    
    def start_all(self):
        """Start all cameras."""
        if self.running:
            logger.warning("Camera manager is already running")
            return False
        
        try:
            for camera_id, camera in self.cameras.items():
                camera.start()
            
            self.running = True
            
            # Start monitor thread
            self.monitor_thread = threading.Thread(target=self._monitor_loop)
            self.monitor_thread.daemon = True
            self.monitor_thread.start()
            
            logger.info("All cameras started")
            return True
        except Exception as e:
            logger.error(f"Error starting cameras: {e}")
            self.stop_all()
            return False
    
    def stop_all(self):
        """Stop all cameras."""
        self.running = False
        
        try:
            for camera_id, camera in self.cameras.items():
                camera.stop()
            
            # Wait for monitor thread to finish
            if self.monitor_thread and self.monitor_thread.is_alive():
                self.monitor_thread.join(timeout=5)
            
            logger.info("All cameras stopped")
            return True
        except Exception as e:
            logger.error(f"Error stopping cameras: {e}")
            return False
    
    def get_camera(self, camera_id):
        """Get camera by ID."""
        return self.cameras.get(camera_id)
    
    def get_all_cameras(self):
        """Get all cameras."""
        return self.cameras
    
    def _monitor_loop(self):
        """Monitor cameras and restart if needed."""
        while self.running:
            try:
                for camera_id, camera in self.cameras.items():
                    if not camera.running:
                        logger.warning(f"Camera {camera_id} is not running, attempting to restart")
                        camera.start()
                
                # Sleep for 30 seconds
                time.sleep(30)
            except Exception as e:
                logger.error(f"Error in camera monitor: {e}")
                time.sleep(5)

# Create singleton instance
camera_manager_instance = None

def get_camera_manager():
    """Get or create camera manager instance."""
    global camera_manager_instance
    if camera_manager_instance is None:
        camera_manager_instance = CameraManager()
    return camera_manager_instance

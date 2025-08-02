
"""
DeepSORT tracker for stable object tracking.
"""
import os
import cv2
import numpy as np
import logging
import sys
from collections import defaultdict

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

# Set up logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=config.LOG_FORMAT,
    datefmt=config.LOG_DATE_FORMAT
)
logger = logging.getLogger("deepsort_tracker")

class KalmanFilter:
    """Simple Kalman filter implementation for tracking."""
    
    def __init__(self, dt=1.0, u_x=0, u_y=0, std_acc=1, x_std_meas=0.1, y_std_meas=0.1):
        """Initialize Kalman filter."""
        # Define the state transition matrix
        self.A = np.array([
            [1, 0, dt, 0],
            [0, 1, 0, dt],
            [0, 0, 1, 0],
            [0, 0, 0, 1]
        ])
        
        # Define the control input matrix
        self.B = np.array([
            [0.5 * dt**2, 0],
            [0, 0.5 * dt**2],
            [dt, 0],
            [0, dt]
        ])
        
        # Define the measurement matrix
        self.H = np.array([
            [1, 0, 0, 0],
            [0, 1, 0, 0]
        ])
        
        # Define the process noise covariance matrix
        self.Q = np.array([
            [0.25 * dt**4, 0, 0.5 * dt**3, 0],
            [0, 0.25 * dt**4, 0, 0.5 * dt**3],
            [0.5 * dt**3, 0, dt**2, 0],
            [0, 0.5 * dt**3, 0, dt**2]
        ]) * std_acc**2
        
        # Define the measurement noise covariance matrix
        self.R = np.array([
            [x_std_meas**2, 0],
            [0, y_std_meas**2]
        ])
        
        # Define the control input
        self.u = np.array([[u_x], [u_y]])
        
        # Initialize state and covariance
        self.x = np.zeros((4, 1))
        self.P = np.eye(4)
    
    def predict(self):
        """Predict the next state."""
        # Predict the next state
        self.x = np.dot(self.A, self.x) + np.dot(self.B, self.u)
        
        # Update the covariance
        self.P = np.dot(np.dot(self.A, self.P), self.A.T) + self.Q
        
        return self.x[:2].flatten()
    
    def update(self, z):
        """Update the state with a measurement."""
        # Calculate the Kalman gain
        S = np.dot(np.dot(self.H, self.P), self.H.T) + self.R
        K = np.dot(np.dot(self.P, self.H.T), np.linalg.inv(S))
        
        # Update the state
        y = z - np.dot(self.H, self.x)
        self.x = self.x + np.dot(K, y)
        
        # Update the covariance
        I = np.eye(self.x.shape[0])
        self.P = np.dot(np.dot(I - np.dot(K, self.H), self.P), (I - np.dot(K, self.H)).T) + np.dot(np.dot(K, self.R), K.T)
        
        return self.x[:2].flatten()
    
    def get_state(self):
        """Get the current state."""
        return self.x.flatten()

class Track:
    """Track class for DeepSORT."""
    
    count = 0
    
    def __init__(self, bbox, confidence, class_id, class_name):
        """Initialize track."""
        self.id = Track.count
        Track.count += 1
        
        self.bbox = bbox
        self.confidence = confidence
        self.class_id = class_id
        self.class_name = class_name
        
        self.hits = 1
        self.age = 0
        self.time_since_update = 0
        
        # Initialize Kalman filter
        x, y, w, h = self.bbox_to_xywh(bbox)
        self.kf = KalmanFilter()
        self.kf.x = np.array([[x], [y], [0], [0]])
        
        # Track history
        self.history = [(x, y)]
        
        # Additional attributes for person tracking
        self.gender = None
        self.age_group = None
        self.direction = None
        
        # For license plate tracking
        self.license_plate = None
        self.license_confidence = 0
    
    def update(self, bbox, confidence):
        """Update track with new detection."""
        self.bbox = bbox
        self.confidence = max(self.confidence, confidence)
        self.hits += 1
        self.time_since_update = 0
        
        # Update Kalman filter
        x, y, w, h = self.bbox_to_xywh(bbox)
        self.kf.update(np.array([x, y]))
        
        # Update history
        self.history.append((x, y))
        if len(self.history) > 20:  # Keep only last 20 positions
            self.history.pop(0)
    
    def predict(self):
        """Predict next position using Kalman filter."""
        x, y = self.kf.predict()
        w = self.bbox[2] - self.bbox[0]
        h = self.bbox[3] - self.bbox[1]
        
        # Update bbox with predicted position
        self.bbox = [int(x - w/2), int(y - h/2), int(x + w/2), int(y + h/2)]
        self.age += 1
        self.time_since_update += 1
        
        return self.bbox
    
    def get_direction(self):
        """Determine movement direction based on history."""
        if len(self.history) < 5:
            return None
        
        # Get first and last positions
        first_x, first_y = self.history[0]
        last_x, last_y = self.history[-1]
        
        # Calculate displacement
        dx = last_x - first_x
        dy = last_y - first_y
        
        # Determine primary direction
        if abs(dx) > abs(dy):
            if dx > 10:
                return "right"
            elif dx < -10:
                return "left"
        else:
            if dy > 10:
                return "down"
            elif dy < -10:
                return "up"
        
        return None
    
    def get_in_out(self, frame_height):
        """Determine if person is moving in or out based on vertical position."""
        if len(self.history) < 5:
            return None
        
        # Get first and last positions
        _, first_y = self.history[0]
        _, last_y = self.history[-1]
        
        # Calculate vertical displacement
        dy = last_y - first_y
        
        # Determine in/out based on movement direction and position in frame
        middle_y = frame_height / 2
        
        if abs(dy) < 10:
            return None
        
        if last_y < middle_y:
            # Upper half of frame
            return "in" if dy < 0 else "out"
        else:
            # Lower half of frame
            return "out" if dy > 0 else "in"
    
    @staticmethod
    def bbox_to_xywh(bbox):
        """Convert [x1, y1, x2, y2] to [x, y, w, h] format."""
        x1, y1, x2, y2 = bbox
        x = (x1 + x2) / 2
        y = (y1 + y2) / 2
        w = x2 - x1
        h = y2 - y1
        return x, y, w, h
    
    @staticmethod
    def xywh_to_bbox(x, y, w, h):
        """Convert [x, y, w, h] to [x1, y1, x2, y2] format."""
        x1 = int(x - w/2)
        y1 = int(y - h/2)
        x2 = int(x + w/2)
        y2 = int(y + h/2)
        return [x1, y1, x2, y2]

class DeepSORTTracker:
    """DeepSORT tracker implementation."""
    
    def __init__(self, max_age=None, min_hits=None, iou_threshold=None):
        """Initialize DeepSORT tracker."""
        self.max_age = max_age or config.TRACKER_MAX_AGE
        self.min_hits = min_hits or config.TRACKER_MIN_HITS
        self.iou_threshold = iou_threshold or config.TRACKER_IOU_THRESHOLD
        
        self.tracks = []
        self.frame_count = 0
        
        logger.info(f"DeepSORT tracker initialized with max_age={self.max_age}, min_hits={self.min_hits}, iou_threshold={self.iou_threshold}")
    
    def update(self, detections, frame_height=None):
        """
        Update tracks with new detections.
        
        Args:
            detections: List of detections from detector
            frame_height: Height of the frame (for in/out determination)
            
        Returns:
            List of active tracks
        """
        self.frame_count += 1
        
        # Predict new locations of existing tracks
        for track in self.tracks:
            track.predict()
        
        # Associate detections with tracks
        if detections:
            # Calculate IoU between tracks and detections
            iou_matrix = np.zeros((len(self.tracks), len(detections)))
            
            for i, track in enumerate(self.tracks):
                for j, detection in enumerate(detections):
                    iou_matrix[i, j] = self.calculate_iou(track.bbox, detection['bbox'])
            
            # Match tracks and detections
            track_indices = list(range(len(self.tracks)))
            detection_indices = list(range(len(detections)))
            
            matches = []
            unmatched_tracks = []
            unmatched_detections = []
            
            # Greedy matching based on IoU
            while track_indices and detection_indices:
                # Find highest IoU
                max_iou = -1
                max_i = -1
                max_j = -1
                
                for i in track_indices:
                    for j in detection_indices:
                        if iou_matrix[i, j] > max_iou:
                            max_iou = iou_matrix[i, j]
                            max_i = i
                            max_j = j
                
                # If IoU is high enough, match track and detection
                if max_iou >= self.iou_threshold:
                    matches.append((max_i, max_j))
                    track_indices.remove(max_i)
                    detection_indices.remove(max_j)
                else:
                    break
            
            # Remaining tracks and detections are unmatched
            unmatched_tracks = track_indices
            unmatched_detections = detection_indices
            
            # Update matched tracks
            for track_idx, det_idx in matches:
                self.tracks[track_idx].update(
                    detections[det_idx]['bbox'],
                    detections[det_idx]['confidence']
                )
            
            # Mark unmatched tracks
            for track_idx in unmatched_tracks:
                self.tracks[track_idx].time_since_update += 1
            
            # Create new tracks for unmatched detections
            for det_idx in unmatched_detections:
                self.create_new_track(detections[det_idx])
        
        # Update track directions for person tracks
        if frame_height:
            for track in self.tracks:
                if track.class_name.lower() == 'person':
                    track.direction = track.get_in_out(frame_height)
        
        # Remove dead tracks
        self.tracks = [t for t in self.tracks if t.time_since_update <= self.max_age]
        
        # Return active tracks (confirmed by min_hits)
        return [t for t in self.tracks if t.hits >= self.min_hits]
    
    def create_new_track(self, detection):
        """Create a new track from detection."""
        new_track = Track(
            detection['bbox'],
            detection['confidence'],
            detection['class_id'],
            detection['class_name']
        )
        self.tracks.append(new_track)
    
    @staticmethod
    def calculate_iou(bbox1, bbox2):
        """Calculate IoU between two bounding boxes."""
        # Convert to [x1, y1, x2, y2] format
        x1_1, y1_1, x2_1, y2_1 = bbox1
        x1_2, y1_2, x2_2, y2_2 = bbox2
        
        # Calculate intersection area
        x1_i = max(x1_1, x1_2)
        y1_i = max(y1_1, y1_2)
        x2_i = min(x2_1, x2_2)
        y2_i = min(y2_1, y2_2)
        
        if x2_i < x1_i or y2_i < y1_i:
            return 0.0
        
        intersection_area = (x2_i - x1_i) * (y2_i - y1_i)
        
        # Calculate union area
        bbox1_area = (x2_1 - x1_1) * (y2_1 - y1_1)
        bbox2_area = (x2_2 - x1_2) * (y2_2 - y1_2)
        union_area = bbox1_area + bbox2_area - intersection_area
        
        # Calculate IoU
        iou = intersection_area / union_area if union_area > 0 else 0.0
        
        return iou
    
    def draw_tracks(self, frame):
        """Draw tracks on frame."""
        for track in self.tracks:
            if track.hits >= self.min_hits:
                x1, y1, x2, y2 = track.bbox
                
                # Determine color based on class
                if track.class_name.lower() == 'person':
                    color = (0, 255, 0)  # Green for persons
                elif track.class_name.lower() in ['car', 'truck', 'bus']:
                    color = (0, 0, 255)  # Red for vehicles
                elif track.class_name.lower() in ['motorcycle', 'bicycle']:
                    color = (255, 0, 0)  # Blue for two-wheelers
                else:
                    color = (255, 255, 0)  # Yellow for others
                
                # Draw bounding box
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                
                # Draw ID
                cv2.putText(
                    frame,
                    f"ID: {track.id}",
                    (x1, y1 - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    color,
                    2
                )
                
                # Draw additional information for persons
                if track.class_name.lower() == 'person':
                    y_offset = 30
                    
                    if track.gender:
                        cv2.putText(
                            frame,
                            f"Gender: {track.gender}",
                            (x1, y1 - y_offset),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.5,
                            color,
                            2
                        )
                        y_offset += 20
                    
                    if track.age_group:
                        cv2.putText(
                            frame,
                            f"Age: {track.age_group}",
                            (x1, y1 - y_offset),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.5,
                            color,
                            2
                        )
                        y_offset += 20
                    
                    if track.direction:
                        cv2.putText(
                            frame,
                            f"Dir: {track.direction}",
                            (x1, y1 - y_offset),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.5,
                            color,
                            2
                        )
                
                # Draw license plate for vehicles
                if track.license_plate:
                    cv2.putText(
                        frame,
                        f"Plate: {track.license_plate}",
                        (x1, y2 + 20),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.5,
                        color,
                        2
                    )
                
                # Draw track history
                points = [(int(x), int(y)) for x, y in track.history]
                for i in range(1, len(points)):
                    cv2.line(frame, points[i-1], points[i], color, 2)
        
        return frame

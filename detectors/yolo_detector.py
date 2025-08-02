
"""
YOLOv8 detector for Velodrome system.
Handles detection of vehicles and persons.
"""
import os
import cv2
import numpy as np
import torch
import logging
import sys
from ultralytics import YOLO

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

# Set up logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=config.LOG_FORMAT,
    datefmt=config.LOG_DATE_FORMAT
)
logger = logging.getLogger("yolo_detector")

class YOLODetector:
    """YOLOv8 detector for vehicles and persons."""
    
    def __init__(self, model_path=None, img_size=None, conf_threshold=None):
        """Initialize YOLOv8 detector."""
        self.model_path = model_path or config.YOLO_MODEL_PATH
        self.img_size = img_size or config.YOLO_IMG_SIZE
        self.conf_threshold = conf_threshold or config.DETECTION_CONFIDENCE
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.classes = config.DETECTION_CLASSES
        self.model = None
        self.load_model()
    
    def load_model(self):
        """Load YOLOv8 model."""
        try:
            # Check if model file exists, if not download it
            if not os.path.exists(self.model_path):
                logger.info(f"Model file not found at {self.model_path}, downloading...")
                os.makedirs(os.path.dirname(self.model_path), exist_ok=True)
                self.model = YOLO('yolov8n.pt')  # This will download the model
                self.model.save(self.model_path)
                logger.info(f"Model downloaded and saved to {self.model_path}")
            else:
                logger.info(f"Loading model from {self.model_path}")
                self.model = YOLO(self.model_path)
            
            # Set model parameters
            self.model.conf = self.conf_threshold
            logger.info(f"YOLOv8 model loaded successfully on {self.device}")
        except Exception as e:
            logger.error(f"Error loading YOLOv8 model: {e}")
            raise
    
    def detect(self, frame):
        """
        Detect objects in a frame.
        
        Args:
            frame: Input frame (numpy array)
            
        Returns:
            List of detections, each containing:
                - bbox: [x1, y1, x2, y2]
                - confidence: float
                - class_id: int
                - class_name: str
        """
        try:
            if self.model is None:
                logger.error("Model not loaded")
                return []
            
            # Perform inference
            results = self.model(frame, verbose=False)
            
            # Process results
            detections = []
            
            for result in results:
                boxes = result.boxes
                
                for i, box in enumerate(boxes):
                    # Get box coordinates (xyxy format)
                    x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                    
                    # Get confidence and class
                    conf = float(box.conf[0].cpu().numpy())
                    cls_id = int(box.cls[0].cpu().numpy())
                    
                    # Get class name
                    cls_name = result.names[cls_id]
                    
                    # Check if class is in our target classes
                    if cls_name.lower() in [c.lower() for c in self.classes.keys()]:
                        detection = {
                            'bbox': [int(x1), int(y1), int(x2), int(y2)],
                            'confidence': conf,
                            'class_id': cls_id,
                            'class_name': cls_name
                        }
                        detections.append(detection)
            
            return detections
        except Exception as e:
            logger.error(f"Error during detection: {e}")
            return []
    
    def draw_detections(self, frame, detections):
        """
        Draw detection boxes on frame.
        
        Args:
            frame: Input frame
            detections: List of detections from detect()
            
        Returns:
            Frame with drawn detections
        """
        result_frame = frame.copy()
        
        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            conf = det['confidence']
            cls_name = det['class_name']
            
            # Determine color based on class
            if cls_name.lower() == 'person':
                color = (0, 255, 0)  # Green for persons
            elif cls_name.lower() in ['car', 'truck', 'bus']:
                color = (0, 0, 255)  # Red for vehicles
            elif cls_name.lower() in ['motorcycle', 'bicycle']:
                color = (255, 0, 0)  # Blue for two-wheelers
            else:
                color = (255, 255, 0)  # Yellow for others
            
            # Draw bounding box
            cv2.rectangle(result_frame, (x1, y1), (x2, y2), color, 2)
            
            # Draw label
            label = f"{cls_name}: {conf:.2f}"
            (label_width, label_height), baseline = cv2.getTextSize(
                label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1
            )
            cv2.rectangle(
                result_frame,
                (x1, y1 - label_height - baseline),
                (x1 + label_width, y1),
                color,
                cv2.FILLED
            )
            cv2.putText(
                result_frame,
                label,
                (x1, y1 - baseline),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                1
            )
        
        return result_frame
    
    def get_vehicle_detections(self, detections):
        """Filter vehicle detections from all detections."""
        vehicle_classes = ['car', 'truck', 'bus', 'motorcycle', 'bicycle']
        return [det for det in detections if det['class_name'].lower() in vehicle_classes]
    
    def get_person_detections(self, detections):
        """Filter person detections from all detections."""
        return [det for det in detections if det['class_name'].lower() == 'person']
    
    def crop_detection(self, frame, detection):
        """Crop detection from frame."""
        x1, y1, x2, y2 = detection['bbox']
        return frame[y1:y2, x1:x2]

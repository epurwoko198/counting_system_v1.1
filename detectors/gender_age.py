
"""
Gender and age detection using Caffe models.
"""
import os
import cv2
import numpy as np
import logging
import sys

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

# Set up logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=config.LOG_FORMAT,
    datefmt=config.LOG_DATE_FORMAT
)
logger = logging.getLogger("gender_age_detector")

class GenderAgeDetector:
    """Gender and age detector using Caffe models."""
    
    def __init__(self):
        """Initialize gender and age detector."""
        self.gender_model_path = config.GENDER_MODEL_PATH
        self.gender_proto_path = config.GENDER_PROTO_PATH
        self.age_model_path = config.AGE_MODEL_PATH
        self.age_proto_path = config.AGE_PROTO_PATH
        self.gender_list = config.GENDER_LIST
        self.age_list = config.AGE_LIST
        
        self.gender_net = None
        self.age_net = None
        
        # Download models if not exists
        self.download_models()
        self.load_models()
    
    def download_models(self):
        """Download pre-trained models if they don't exist."""
        os.makedirs(os.path.dirname(self.gender_model_path), exist_ok=True)
        
        # URLs for pre-trained models
        gender_model_url = "https://github.com/opencv/opencv_extra/raw/master/testdata/dnn/gender_net.caffemodel"
        gender_proto_url = "https://github.com/opencv/opencv_extra/raw/master/testdata/dnn/gender_deploy.prototxt"
        age_model_url = "https://github.com/opencv/opencv_extra/raw/master/testdata/dnn/age_net.caffemodel"
        age_proto_url = "https://github.com/opencv/opencv_extra/raw/master/testdata/dnn/age_deploy.prototxt"
        
        # Download gender model
        if not os.path.exists(self.gender_model_path):
            logger.info(f"Downloading gender model from {gender_model_url}")
            try:
                import urllib.request
                urllib.request.urlretrieve(gender_model_url, self.gender_model_path)
                logger.info(f"Gender model downloaded to {self.gender_model_path}")
            except Exception as e:
                logger.error(f"Error downloading gender model: {e}")
        
        # Download gender proto
        if not os.path.exists(self.gender_proto_path):
            logger.info(f"Downloading gender proto from {gender_proto_url}")
            try:
                import urllib.request
                urllib.request.urlretrieve(gender_proto_url, self.gender_proto_path)
                logger.info(f"Gender proto downloaded to {self.gender_proto_path}")
            except Exception as e:
                logger.error(f"Error downloading gender proto: {e}")
        
        # Download age model
        if not os.path.exists(self.age_model_path):
            logger.info(f"Downloading age model from {age_model_url}")
            try:
                import urllib.request
                urllib.request.urlretrieve(age_model_url, self.age_model_path)
                logger.info(f"Age model downloaded to {self.age_model_path}")
            except Exception as e:
                logger.error(f"Error downloading age model: {e}")
        
        # Download age proto
        if not os.path.exists(self.age_proto_path):
            logger.info(f"Downloading age proto from {age_proto_url}")
            try:
                import urllib.request
                urllib.request.urlretrieve(age_proto_url, self.age_proto_path)
                logger.info(f"Age proto downloaded to {self.age_proto_path}")
            except Exception as e:
                logger.error(f"Error downloading age proto: {e}")
    
    def load_models(self):
        """Load gender and age models."""
        try:
            # Load gender model
            if os.path.exists(self.gender_model_path) and os.path.exists(self.gender_proto_path):
                self.gender_net = cv2.dnn.readNet(self.gender_model_path, self.gender_proto_path)
                logger.info("Gender model loaded successfully")
            else:
                logger.error("Gender model files not found")
            
            # Load age model
            if os.path.exists(self.age_model_path) and os.path.exists(self.age_proto_path):
                self.age_net = cv2.dnn.readNet(self.age_model_path, self.age_proto_path)
                logger.info("Age model loaded successfully")
            else:
                logger.error("Age model files not found")
        except Exception as e:
            logger.error(f"Error loading models: {e}")
    
    def predict_gender_age(self, face_img):
        """
        Predict gender and age from face image.
        
        Args:
            face_img: Face image (numpy array)
            
        Returns:
            Tuple of (gender, age_group, gender_confidence, age_confidence)
        """
        try:
            if self.gender_net is None or self.age_net is None:
                logger.error("Models not loaded")
                return None, None, 0, 0
            
            # Preprocess image
            blob = cv2.dnn.blobFromImage(
                face_img, 1.0, (227, 227),
                (78.4263377603, 87.7689143744, 114.895847746),
                swapRB=False
            )
            
            # Gender prediction
            self.gender_net.setInput(blob)
            gender_preds = self.gender_net.forward()
            gender_idx = gender_preds[0].argmax()
            gender = self.gender_list[gender_idx]
            gender_confidence = float(gender_preds[0][gender_idx])
            
            # Age prediction
            self.age_net.setInput(blob)
            age_preds = self.age_net.forward()
            age_idx = age_preds[0].argmax()
            age_group = self.age_list[age_idx]
            age_confidence = float(age_preds[0][age_idx])
            
            return gender, age_group, gender_confidence, age_confidence
        except Exception as e:
            logger.error(f"Error predicting gender and age: {e}")
            return None, None, 0, 0
    
    def draw_prediction(self, frame, face_box, gender, age):
        """
        Draw gender and age prediction on frame.
        
        Args:
            frame: Input frame
            face_box: Face bounding box [x1, y1, x2, y2]
            gender: Predicted gender
            age: Predicted age group
            
        Returns:
            Frame with drawn prediction
        """
        x1, y1, x2, y2 = face_box
        
        # Draw face box
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 255), 2)
        
        # Draw label
        label = f"{gender}, {age}"
        (label_width, label_height), baseline = cv2.getTextSize(
            label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1
        )
        cv2.rectangle(
            frame,
            (x1, y1 - label_height - baseline),
            (x1 + label_width, y1),
            (0, 255, 255),
            cv2.FILLED
        )
        cv2.putText(
            frame,
            label,
            (x1, y1 - baseline),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 0, 0),
            1
        )
        
        return frame


"""
Automatic Number Plate Recognition (ANPR) using EasyOCR.
"""
import os
import cv2
import numpy as np
import logging
import re
import easyocr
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
logger = logging.getLogger("anpr_detector")

class ANPRDetector:
    """Automatic Number Plate Recognition using EasyOCR."""
    
    def __init__(self, languages=None, gpu=None):
        """Initialize ANPR detector."""
        self.languages = languages or ['en']
        self.gpu = gpu if gpu is not None else (True if cv2.cuda.getCudaEnabledDeviceCount() > 0 else False)
        self.reader = None
        self.load_reader()
    
    def load_reader(self):
        """Load EasyOCR reader."""
        try:
            logger.info(f"Loading EasyOCR reader with languages: {self.languages}, GPU: {self.gpu}")
            self.reader = easyocr.Reader(self.languages, gpu=self.gpu)
            logger.info("EasyOCR reader loaded successfully")
        except Exception as e:
            logger.error(f"Error loading EasyOCR reader: {e}")
            raise
    
    def preprocess_plate(self, plate_img):
        """
        Preprocess license plate image for better OCR.
        
        Args:
            plate_img: License plate image (numpy array)
            
        Returns:
            Preprocessed image
        """
        try:
            # Convert to grayscale
            gray = cv2.cvtColor(plate_img, cv2.COLOR_BGR2GRAY)
            
            # Apply bilateral filter to remove noise while keeping edges sharp
            filtered = cv2.bilateralFilter(gray, 11, 17, 17)
            
            # Apply adaptive thresholding
            thresh = cv2.adaptiveThreshold(
                filtered, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                cv2.THRESH_BINARY_INV, 11, 2
            )
            
            # Find contours
            contours, _ = cv2.findContours(
                thresh.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            
            # Create mask with contours
            mask = np.zeros_like(thresh)
            cv2.drawContours(mask, contours, -1, 255, -1)
            
            # Apply mask to original grayscale image
            result = cv2.bitwise_and(gray, gray, mask=mask)
            
            # Apply another threshold to get binary image
            _, binary = cv2.threshold(result, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            return binary
        except Exception as e:
            logger.error(f"Error preprocessing plate: {e}")
            return plate_img
    
    def detect_plate(self, vehicle_img):
        """
        Detect license plate in vehicle image.
        
        Args:
            vehicle_img: Vehicle image (numpy array)
            
        Returns:
            Tuple of (plate_bbox, plate_img) or (None, None) if no plate found
        """
        try:
            # Convert to grayscale
            gray = cv2.cvtColor(vehicle_img, cv2.COLOR_BGR2GRAY)
            
            # Apply bilateral filter
            filtered = cv2.bilateralFilter(gray, 11, 17, 17)
            
            # Find edges
            edged = cv2.Canny(filtered, 30, 200)
            
            # Find contours
            contours, _ = cv2.findContours(
                edged.copy(), cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE
            )
            
            # Sort contours by area and keep top 10
            contours = sorted(contours, key=cv2.contourArea, reverse=True)[:10]
            
            plate_bbox = None
            
            # Loop through contours to find license plate
            for contour in contours:
                # Approximate contour
                peri = cv2.arcLength(contour, True)
                approx = cv2.approxPolyDP(contour, 0.018 * peri, True)
                
                # If contour has 4 points, it's likely a license plate
                if len(approx) == 4:
                    plate_bbox = approx
                    break
            
            if plate_bbox is not None:
                # Get bounding rectangle
                x, y, w, h = cv2.boundingRect(plate_bbox)
                
                # Check aspect ratio (typical license plate aspect ratio)
                aspect_ratio = w / float(h)
                if 1.5 <= aspect_ratio <= 5.0:
                    # Extract plate image
                    plate_img = vehicle_img[y:y+h, x:x+w]
                    return [x, y, x+w, y+h], plate_img
            
            return None, None
        except Exception as e:
            logger.error(f"Error detecting plate: {e}")
            return None, None
    
    def recognize_plate(self, plate_img, preprocess=True):
        """
        Recognize text on license plate.
        
        Args:
            plate_img: License plate image (numpy array)
            preprocess: Whether to preprocess the image
            
        Returns:
            Tuple of (plate_text, confidence)
        """
        try:
            if self.reader is None:
                logger.error("EasyOCR reader not loaded")
                return None, 0
            
            if plate_img is None or plate_img.size == 0:
                logger.error("Invalid plate image")
                return None, 0
            
            # Preprocess image if requested
            if preprocess:
                processed_img = self.preprocess_plate(plate_img)
            else:
                processed_img = plate_img
            
            # Recognize text
            results = self.reader.readtext(processed_img)
            
            if not results:
                # Try again without preprocessing
                if preprocess:
                    return self.recognize_plate(plate_img, preprocess=False)
                return None, 0
            
            # Combine all detected text
            texts = []
            total_confidence = 0
            
            for (_, text, confidence) in results:
                # Clean text (remove spaces and special characters)
                cleaned_text = re.sub(r'[^A-Z0-9]', '', text.upper())
                if cleaned_text:
                    texts.append(cleaned_text)
                    total_confidence += confidence
            
            if not texts:
                return None, 0
            
            # Join all texts and calculate average confidence
            plate_text = ''.join(texts)
            avg_confidence = total_confidence / len(results)
            
            return plate_text, avg_confidence
        except Exception as e:
            logger.error(f"Error recognizing plate: {e}")
            return None, 0
    
    def process_vehicle(self, vehicle_img):
        """
        Process vehicle image to detect and recognize license plate.
        
        Args:
            vehicle_img: Vehicle image (numpy array)
            
        Returns:
            Tuple of (plate_text, confidence, plate_bbox, plate_img)
        """
        try:
            # Detect plate
            plate_bbox, plate_img = self.detect_plate(vehicle_img)
            
            if plate_bbox is None or plate_img is None:
                return None, 0, None, None
            
            # Recognize plate
            plate_text, confidence = self.recognize_plate(plate_img)
            
            return plate_text, confidence, plate_bbox, plate_img
        except Exception as e:
            logger.error(f"Error processing vehicle: {e}")
            return None, 0, None, None
    
    def draw_plate(self, frame, plate_bbox, plate_text, confidence):
        """
        Draw license plate detection on frame.
        
        Args:
            frame: Input frame
            plate_bbox: License plate bounding box [x1, y1, x2, y2]
            plate_text: Recognized license plate text
            confidence: Recognition confidence
            
        Returns:
            Frame with drawn plate
        """
        if plate_bbox is None or plate_text is None:
            return frame
        
        x1, y1, x2, y2 = plate_bbox
        
        # Draw plate box
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
        
        # Draw label
        label = f"Plate: {plate_text} ({confidence:.2f})"
        (label_width, label_height), baseline = cv2.getTextSize(
            label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1
        )
        cv2.rectangle(
            frame,
            (x1, y1 - label_height - baseline),
            (x1 + label_width, y1),
            (0, 255, 0),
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

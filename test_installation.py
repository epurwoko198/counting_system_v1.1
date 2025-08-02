
"""
Test script to verify Velodrome installation and dependencies.
"""
import os
import sys
import importlib
import platform
import subprocess
import pkg_resources

def check_python_version():
    """Check Python version."""
    print(f"Python version: {platform.python_version()}")
    if sys.version_info < (3, 8):
        print("\u274c Python 3.8 or higher is required")
        return False
    else:
        print("\u2705 Python version OK")
        return True

def check_dependencies():
    """Check required dependencies."""
    required_packages = [
        'numpy',
        'opencv-python',
        'torch',
        'ultralytics',
        'easyocr',
        'flask',
        'mysql-connector-python',
        'pandas',
        'schedule',
        'fpdf',
        'openpyxl'
    ]
    
    missing_packages = []
    installed_packages = []
    
    print("\
Checking dependencies:")
    for package in required_packages:
        try:
            version = pkg_resources.get_distribution(package).version
            installed_packages.append(f"{package} ({version})")
            print(f"\u2705 {package} ({version})")
        except pkg_resources.DistributionNotFound:
            missing_packages.append(package)
            print(f"\u274c {package} not found")
    
    if missing_packages:
        print("\
\u274c Some dependencies are missing. Install them with:")
        print(f"pip install {' '.join(missing_packages)}")
        return False
    else:
        print("\
\u2705 All dependencies are installed")
        return True

def check_cuda():
    """Check CUDA availability."""
    try:
        import torch
        cuda_available = torch.cuda.is_available()
        if cuda_available:
            device_count = torch.cuda.device_count()
            device_name = torch.cuda.get_device_name(0) if device_count > 0 else "N/A"
            print(f"\
\u2705 CUDA is available: {device_count} device(s)")
            print(f"   Device: {device_name}")
        else:
            print("\
\u26a0\ufe0f CUDA is not available. GPU acceleration will not be used.")
        return True
    except ImportError:
        print("\
\u274c PyTorch is not installed properly")
        return False

def check_project_structure():
    """Check project structure."""
    required_files = [
        'main.py',
        'app.py',
        'config.py',
        'camera_stream.py',
        'detectors/yolo_detector.py',
        'detectors/gender_age.py',
        'detectors/anpr.py',
        'trackers/deep_sort_tracker.py',
        'utils/logger.py',
        'utils/mailer.py',
        'utils/scheduler.py',
        'database/db.py',
        'requirements.txt'
    ]
    
    required_dirs = [
        'detectors',
        'trackers',
        'utils',
        'database',
        'static',
        'templates',
        'logs',
        'snapshots',
        'models'
    ]
    
    print("\
Checking project structure:")
    
    # Check directories
    missing_dirs = []
    for directory in required_dirs:
        if not os.path.isdir(directory):
            missing_dirs.append(directory)
            print(f"\u274c Directory not found: {directory}")
        else:
            print(f"\u2705 Directory found: {directory}")
    
    # Check files
    missing_files = []
    for file in required_files:
        if not os.path.isfile(file):
            missing_files.append(file)
            print(f"\u274c File not found: {file}")
        else:
            print(f"\u2705 File found: {file}")
    
    if missing_dirs or missing_files:
        print("\
\u274c Some project files or directories are missing")
        return False
    else:
        print("\
\u2705 Project structure is complete")
        return True

def check_camera():
    """Check camera availability."""
    try:
        import cv2
        camera = cv2.VideoCapture(0)
        if camera.isOpened():
            ret, frame = camera.read()
            if ret:
                print("\
\u2705 Default camera is working")
                camera.release()
                return True
            else:
                print("\
\u26a0\ufe0f Could not read from default camera")
                camera.release()
                return False
        else:
            print("\
\u26a0\ufe0f Could not open default camera")
            return False
    except Exception as e:
        print(f"\
\u274c Error checking camera: {e}")
        return False

def main():
    """Main function."""
    print("=" * 60)
    print("Velodrome Installation Test")
    print("=" * 60)
    
    # Check system information
    print(f"Operating System: {platform.system()} {platform.release()}")
    print(f"Machine: {platform.machine()}")
    
    # Check if running on Raspberry Pi
    is_raspberry_pi = os.path.exists('/sys/firmware/devicetree/base/model') and 'Raspberry Pi' in open('/sys/firmware/devicetree/base/model').read()
    if is_raspberry_pi:
        print("Detected Raspberry Pi environment")
    
    # Run checks
    python_ok = check_python_version()
    deps_ok = check_dependencies()
    cuda_ok = check_cuda()
    structure_ok = check_project_structure()
    camera_ok = check_camera()
    
    # Summary
    print("\
" + "=" * 60)
    print("Test Summary:")
    print("=" * 60)
    print(f"Python Version: {'\u2705 OK' if python_ok else '\u274c Failed'}")
    print(f"Dependencies: {'\u2705 OK' if deps_ok else '\u274c Failed'}")
    print(f"CUDA: {'\u2705 Available' if cuda_ok and 'CUDA is available' in locals() else '\u26a0\ufe0f Not available'}")
    print(f"Project Structure: {'\u2705 OK' if structure_ok else '\u274c Failed'}")
    print(f"Camera: {'\u2705 OK' if camera_ok else '\u26a0\ufe0f Not available'}")
    
    # Overall result
    if python_ok and deps_ok and structure_ok:
        print("\
\u2705 Installation looks good! You can run the system with:")
        print("   python main.py")
    else:
        print("\
\u274c Some checks failed. Please fix the issues before running the system.")

if __name__ == "__main__":
    main()

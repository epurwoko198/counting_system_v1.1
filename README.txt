Velodrome Vehicle and Person Detection System

Velodrome is a comprehensive detection and tracking system for vehicles and persons. It uses computer vision and deep learning to detect, track, and analyze objects in video streams, with features including license plate recognition, gender/age detection, and detailed reporting.


Features
• **Multi-Camera Support**: Monitor multiple camera feeds simultaneously
• **Vehicle Detection**: Detect cars, motorcycles, and other vehicles
• **License Plate Recognition**: Automatically detect and read license plates
• **Person Detection**: Detect and track people
• **Gender and Age Detection**: Estimate gender and age group of detected persons
• **In/Out Counting**: Track people entering and exiting
• **Real-time Dashboard**: Web-based monitoring interface
• **Reporting System**: Generate daily reports in CSV, Excel, and PDF formats
• **Email Notifications**: Automated email alerts and reports
• **Database Storage**: Store detection data in MySQL or SQLite
• **Multi-platform**: Works on Windows and Raspberry Pi


System Requirements

Hardware Requirements
• CPU: Intel Core i5 or equivalent (i7 recommended for multiple cameras)
• RAM: 8GB minimum (16GB recommended)
• GPU: NVIDIA GPU with CUDA support recommended for optimal performance
• Storage: 50GB+ free space
• Camera: USB webcam, IP camera, or RTSP stream


Software Requirements
• Python 3.8 or higher
• MySQL (optional, SQLite is used as fallback)
• CUDA and cuDNN (optional, for GPU acceleration)


Installation

Windows Installation
1. Clone the repository:
```
git clone https://github.com/yourusername/velodrome.git
cd velodrome
```

2. Create a virtual environment:
```
python -m venv venv
venv\Scripts\activate
```

3. Install dependencies:
```
pip install -r requirements.txt
```

4. Configure the system:
- Edit `config.py` to set up your cameras, database, and email settings
- For MySQL, create a database and update the connection details

5. Run the application:
```
python main.py
```


Raspberry Pi Installation
1. Clone the repository:
```
git clone https://github.com/yourusername/velodrome.git
cd velodrome
```

2. Create a virtual environment:
```
python3 -m venv venv
source venv/bin/activate
```

3. Install dependencies:
```
pip install -r requirements.txt
```

4. Configure the system:
- Edit `config.py` to set up your cameras, database, and email settings
- For Raspberry Pi, it's recommended to use SQLite instead of MySQL

5. Run the application:
```
python main.py
```


Configuration

The main configuration file is `config.py`. Here you can configure:

• Camera sources (USB webcams, IP cameras, RTSP streams)
• Detection parameters (confidence threshold, detection interval)
• Database settings (MySQL or SQLite)
• Email settings for alerts and reports
• Web dashboard settings


Example camera configuration:

CAMERA_SOURCES = {
    "cam01": 0,  # Default webcam
    "cam02": "rtsp://username:password@ip_address:port/stream",  # IP camera
}


Usage

Starting the System
1. Start the application:
```
python main.py
```

2. Access the web dashboard:
- Open a web browser and navigate to `http://localhost:5000`
- Login with the default admin credentials (username: `admin`, password: `admin123`)
- **Important**: Change the default password after first login


Command Line Options
• `--no-web`: Run without the web interface
• `--no-cameras`: Run without starting cameras
• `--config <path>`: Use a custom config file
• `--camera <camera_id>`: Specify a single camera to run
• `--debug`: Enable debug mode


Example:

python main.py --camera cam01 --debug


Web Dashboard

The web dashboard provides:

• Real-time camera feeds
• Detection statistics
• Reports and analytics
• System settings
• User management


User Management

There are two user roles:
• **Admin**: Full access to all features
• **User**: Can view dashboard and reports, but cannot change settings


To add a new user, login as admin and navigate to the Users page.


Project Structure

velodrome_v1/ 
\u251c\u2500\u2500 app.py                      \u2190 Flask dashboard
\u251c\u2500\u2500 config.py                   \u2190 Configuration
\u251c\u2500\u2500 main.py                     \u2190 Entry point
\u251c\u2500\u2500 camera_stream.py            \u2190 Video processing
\u251c\u2500\u2500 detectors/
\u2502   \u251c\u2500\u2500 yolo_detector.py        \u2190 YOLOv8 detection
\u2502   \u251c\u2500\u2500 gender_age.py           \u2190 Gender & age detection
\u2502   \u251c\u2500\u2500 anpr.py                 \u2190 License plate recognition
\u251c\u2500\u2500 trackers/
\u2502   \u2514\u2500\u2500 deep_sort_tracker.py    \u2190 Object tracking
\u251c\u2500\u2500 utils/
\u2502   \u251c\u2500\u2500 logger.py               \u2190 Logging
\u2502   \u251c\u2500\u2500 mailer.py               \u2190 Email alerts
\u2502   \u2514\u2500\u2500 scheduler.py            \u2190 Report scheduling
\u251c\u2500\u2500 database/
\u2502   \u2514\u2500\u2500 db.py                   \u2190 Database operations
\u251c\u2500\u2500 static/                     \u2190 Static web assets
\u251c\u2500\u2500 templates/                  \u2190 HTML templates
\u251c\u2500\u2500 logs/                       \u2190 Detection logs
\u251c\u2500\u2500 snapshots/                  \u2190 Detection images
\u251c\u2500\u2500 models/                     \u2190 ML models
\u251c\u2500\u2500 requirements.txt            \u2190 Dependencies


Troubleshooting

Common Issues
1. **Camera not working**
- Check camera connection
- Verify camera ID or URL in config.py
- Try a different camera source

2. **Detection not working**
- Ensure models are downloaded correctly
- Check detection confidence threshold
- Verify CUDA is working if using GPU

3. **Database connection error**
- Check database credentials
- Ensure MySQL service is running
- System will fall back to SQLite if MySQL is unavailable

4. **Email alerts not sending**
- Verify SMTP settings
- For Gmail, use an App Password
- Check recipient email addresses


License

This project is licensed under the MIT License - see the LICENSE file for details.


Acknowledgements
• YOLOv8 by Ultralytics
• DeepSORT tracking algorithm
• EasyOCR for license plate recognition
• OpenCV for computer vision operations
• Flask for web dashboard
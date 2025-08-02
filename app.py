
"""
Flask web dashboard for Velodrome system.
Provides UI for monitoring, configuration, and reporting.
"""
import os
import time
import json
import logging
import threading
from datetime import datetime, timedelta
from functools import wraps
import pandas as pd
import numpy as np
import cv2
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, Response, session
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import base64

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
logger = logging.getLogger("velodrome_app")

# Initialize Flask app
app = Flask(__name__)
app.secret_key = config.FLASK_SECRET_KEY
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max upload size

# Ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialize Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Get singletons
db = get_db()
data_logger = get_logger()
email_sender = get_email_sender()
scheduler = get_scheduler()
camera_manager = get_camera_manager()

# Initialize cameras from config
for camera_id, source in config.CAMERA_SOURCES.items():
    camera_manager.add_camera(camera_id, source)

# User model for Flask-Login
class User(UserMixin):
    def __init__(self, id, username, password_hash, email, role):
        self.id = id
        self.username = username
        self.password_hash = password_hash
        self.email = email
        self.role = role
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def is_admin(self):
        return self.role == 'admin'

@login_manager.user_loader
def load_user(user_id):
    """Load user by ID."""
    try:
        # Query database for user
        if db.db_type == 'mysql':
            db.cursor.execute("SELECT id, username, password, email, role FROM users WHERE id = %s", (user_id,))
        else:
            db.cursor.execute("SELECT id, username, password, email, role FROM users WHERE id = ?", (user_id,))
        
        user_data = db.cursor.fetchone()
        
        if user_data:
            return User(
                id=user_data[0],
                username=user_data[1],
                password_hash=user_data[2],
                email=user_data[3],
                role=user_data[4]
            )
        
        return None
    except Exception as e:
        logger.error(f"Error loading user: {e}")
        return None

# Admin required decorator
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin():
            flash('You need admin privileges to access this page.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# Routes
@app.route('/')
@login_required
def index():
    """Dashboard home page."""
    # Get camera IDs
    camera_ids = list(camera_manager.get_all_cameras().keys())
    
    # Get today's date
    today = datetime.now().strftime("%Y-%m-%d")
    
    # Get daily stats
    daily_stats = db.get_daily_stats(date=today)
    
    # Calculate totals
    totals = {
        'total_vehicles': sum(stat.get('total_vehicles', 0) for stat in daily_stats),
        'cars': sum(stat.get('cars', 0) for stat in daily_stats),
        'motorcycles': sum(stat.get('motorcycles', 0) for stat in daily_stats),
        'other_vehicles': sum(stat.get('other_vehicles', 0) for stat in daily_stats),
        'total_persons': sum(stat.get('total_persons', 0) for stat in daily_stats),
        'persons_in': sum(stat.get('persons_in', 0) for stat in daily_stats),
        'persons_out': sum(stat.get('persons_out', 0) for stat in daily_stats),
        'males': sum(stat.get('males', 0) for stat in daily_stats),
        'females': sum(stat.get('females', 0) for stat in daily_stats),
        'unknown_gender': sum(stat.get('unknown_gender', 0) for stat in daily_stats)
    }
    
    return render_template(
        'index.html',
        camera_ids=camera_ids,
        daily_stats=daily_stats,
        totals=totals,
        today=today
    )

@app.route('/login', methods=['GET', 'POST'])
def login():
    """User login page."""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        try:
            # Query database for user
            if db.db_type == 'mysql':
                db.cursor.execute("SELECT id, username, password, email, role FROM users WHERE username = %s", (username,))
            else:
                db.cursor.execute("SELECT id, username, password, email, role FROM users WHERE username = ?", (username,))
            
            user_data = db.cursor.fetchone()
            
            if user_data:
                user = User(
                    id=user_data[0],
                    username=user_data[1],
                    password_hash=user_data[2],
                    email=user_data[3],
                    role=user_data[4]
                )
                
                # Check password (in production, use proper password hashing)
                if user.password_hash == password or (check_password_hash(user.password_hash, password) if user.password_hash.startswith('pbkdf2:sha256:') else False):
                    login_user(user)
                    flash('Login successful!', 'success')
                    return redirect(url_for('index'))
            
            flash('Invalid username or password', 'danger')
        except Exception as e:
            logger.error(f"Error during login: {e}")
            flash('An error occurred during login', 'danger')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    """User logout."""
    logout_user()
    flash('You have been logged out', 'info')
    return redirect(url_for('login'))

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """User profile page."""
    if request.method == 'POST':
        current_password = request.form.get('current_password')
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')
        
        # Validate input
        if not current_user.check_password(current_password):
            flash('Current password is incorrect', 'danger')
        elif new_password != confirm_password:
            flash('New passwords do not match', 'danger')
        elif len(new_password) < 6:
            flash('New password must be at least 6 characters', 'danger')
        else:
            try:
                # Update password in database
                password_hash = generate_password_hash(new_password)
                
                if db.db_type == 'mysql':
                    db.cursor.execute("UPDATE users SET password = %s WHERE id = %s", (password_hash, current_user.id))
                else:
                    db.cursor.execute("UPDATE users SET password = ? WHERE id = ?", (password_hash, current_user.id))
                
                db.connection.commit()
                
                flash('Password updated successfully', 'success')
            except Exception as e:
                logger.error(f"Error updating password: {e}")
                flash('An error occurred while updating password', 'danger')
    
    return render_template('profile.html')

@app.route('/video_feed/<camera_id>')
@login_required
def video_feed(camera_id):
    """Video feed for a specific camera."""
    def generate_frames():
        camera = camera_manager.get_camera(camera_id)
        if not camera:
            return
        
        while True:
            frame = camera.get_latest_frame()
            if frame is None:
                time.sleep(0.1)
                continue
            
            # Encode frame as JPEG
            ret, buffer = cv2.imencode('.jpg', frame)
            if not ret:
                continue
            
            # Convert to bytes
            frame_bytes = buffer.tobytes()
            
            # Yield frame in multipart response
            yield (b'--frame\
'
                   b'Content-Type: image/jpeg\
\
' + frame_bytes + b'\
')
    
    return Response(generate_frames(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/camera/<camera_id>/status')
@login_required
def camera_status(camera_id):
    """Get camera status."""
    camera = camera_manager.get_camera(camera_id)
    if camera:
        return jsonify({
            'status': 'running' if camera.running else 'stopped',
            'paused': camera.paused,
            'frame_width': camera.frame_width,
            'frame_height': camera.frame_height,
            'fps': camera.fps
        })
    
    return jsonify({'error': 'Camera not found'}), 404

@app.route('/api/camera/<camera_id>/control', methods=['POST'])
@login_required
def camera_control(camera_id):
    """Control camera (start, stop, pause, resume)."""
    camera = camera_manager.get_camera(camera_id)
    if not camera:
        return jsonify({'error': 'Camera not found'}), 404
    
    action = request.json.get('action')
    
    if action == 'start':
        success = camera.start()
    elif action == 'stop':
        success = camera.stop()
    elif action == 'pause':
        camera.pause()
        success = True
    elif action == 'resume':
        camera.resume()
        success = True
    else:
        return jsonify({'error': 'Invalid action'}), 400
    
    return jsonify({'success': success})

@app.route('/reports')
@login_required
def reports():
    """Reports page."""
    # Get date range
    start_date = request.args.get('start_date', (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d"))
    end_date = request.args.get('end_date', datetime.now().strftime("%Y-%m-%d"))
    camera_id = request.args.get('camera_id', '')
    
    # Get daily stats
    daily_stats = db.get_daily_stats()
    
    # Filter by date range and camera
    filtered_stats = []
    for stat in daily_stats:
        stat_date = stat.get('date')
        if isinstance(stat_date, str):
            stat_date = datetime.strptime(stat_date, "%Y-%m-%d").date()
        
        if start_date <= stat_date.strftime("%Y-%m-%d") <= end_date:
            if not camera_id or stat.get('camera_id') == camera_id:
                filtered_stats.append(stat)
    
    # Get camera IDs
    camera_ids = list(camera_manager.get_all_cameras().keys())
    
    return render_template(
        'reports.html',
        stats=filtered_stats,
        camera_ids=camera_ids,
        start_date=start_date,
        end_date=end_date,
        selected_camera=camera_id
    )

@app.route('/api/reports/export', methods=['POST'])
@login_required
def export_report():
    """Export report data."""
    try:
        # Get parameters
        start_date = request.json.get('start_date')
        end_date = request.json.get('end_date')
        camera_id = request.json.get('camera_id')
        report_type = request.json.get('report_type', 'daily')
        format_type = request.json.get('format', 'csv')
        
        # Get data based on report type
        if report_type == 'daily':
            # Get daily stats
            stats = db.get_daily_stats()
            
            # Filter by date range and camera
            filtered_stats = []
            for stat in stats:
                stat_date = stat.get('date')
                if isinstance(stat_date, str):
                    stat_date = datetime.strptime(stat_date, "%Y-%m-%d").date()
                
                if start_date <= stat_date.strftime("%Y-%m-%d") <= end_date:
                    if not camera_id or stat.get('camera_id') == camera_id:
                        filtered_stats.append(stat)
            
            # Convert to DataFrame
            df = pd.DataFrame(filtered_stats)
        
        elif report_type == 'vehicles':
            # Get vehicle detections
            vehicles = db.get_vehicle_detections(start_date, end_date, camera_id)
            
            # Convert to DataFrame
            df = pd.DataFrame(vehicles)
        
        elif report_type == 'persons':
            # Get person detections
            persons = db.get_person_detections(start_date, end_date, camera_id)
            
            # Convert to DataFrame
            df = pd.DataFrame(persons)
        
        else:
            return jsonify({'error': 'Invalid report type'}), 400
        
        if df.empty:
            return jsonify({'error': 'No data found for the selected criteria'}), 404
        
        # Generate filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"velodrome_{report_type}_report_{timestamp}"
        
        # Export based on format
        if format_type == 'csv':
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], f"{filename}.csv")
            df.to_csv(filepath, index=False)
            download_url = url_for('static', filename=f"uploads/{filename}.csv")
        
        elif format_type == 'excel':
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], f"{filename}.xlsx")
            df.to_excel(filepath, index=False)
            download_url = url_for('static', filename=f"uploads/{filename}.xlsx")
        
        elif format_type == 'pdf':
            from fpdf import FPDF
            
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], f"{filename}.pdf")
            
            # Create PDF
            pdf = FPDF()
            pdf.add_page()
            
            # Add title
            pdf.set_font("Arial", "B", 16)
            pdf.cell(0, 10, f"Velodrome {report_type.capitalize()} Report", 0, 1, "C")
            pdf.ln(10)
            
            # Add parameters
            pdf.set_font("Arial", "B", 12)
            pdf.cell(0, 10, "Report Parameters", 0, 1, "L")
            pdf.set_font("Arial", "", 10)
            pdf.cell(60, 8, "Start Date:", 1)
            pdf.cell(60, 8, start_date, 1, 1)
            pdf.cell(60, 8, "End Date:", 1)
            pdf.cell(60, 8, end_date, 1, 1)
            pdf.cell(60, 8, "Camera ID:", 1)
            pdf.cell(60, 8, camera_id if camera_id else "All", 1, 1)
            pdf.ln(10)
            
            # Add data table
            pdf.set_font("Arial", "B", 12)
            pdf.cell(0, 10, "Data Summary", 0, 1, "L")
            pdf.set_font("Arial", "B", 8)
            
            # Table header
            columns = df.columns[:6]  # Limit to first 6 columns for readability
            col_widths = [30] * len(columns)
            
            for i, col in enumerate(columns):
                pdf.cell(col_widths[i], 10, str(col), 1)
            pdf.ln()
            
            # Table data
            pdf.set_font("Arial", "", 8)
            for i, row in df.head(50).iterrows():  # Limit to first 50 rows
                for j, col in enumerate(columns):
                    pdf.cell(col_widths[j], 10, str(row[col])[:20], 1)
                pdf.ln()
            
            # Add summary
            pdf.ln(10)
            pdf.set_font("Arial", "B", 12)
            pdf.cell(0, 10, "Summary Statistics", 0, 1, "L")
            pdf.set_font("Arial", "", 10)
            
            # Add some basic statistics
            if 'total_vehicles' in df.columns:
                pdf.cell(60, 8, "Total Vehicles:", 1)
                pdf.cell(60, 8, str(df['total_vehicles'].sum()), 1, 1)
            
            if 'total_persons' in df.columns:
                pdf.cell(60, 8, "Total Persons:", 1)
                pdf.cell(60, 8, str(df['total_persons'].sum()), 1, 1)
            
            # Output PDF
            pdf.output(filepath)
            download_url = url_for('static', filename=f"uploads/{filename}.pdf")
        
        else:
            return jsonify({'error': 'Invalid format type'}), 400
        
        return jsonify({
            'success': True,
            'download_url': download_url,
            'filename': os.path.basename(filepath)
        })
    
    except Exception as e:
        logger.error(f"Error exporting report: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/settings', methods=['GET', 'POST'])
@login_required
@admin_required
def settings():
    """Settings page."""
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'update_email':
            # Update email settings
            smtp_server = request.form.get('smtp_server')
            smtp_port = request.form.get('smtp_port')
            sender_email = request.form.get('sender_email')
            sender_password = request.form.get('sender_password')
            recipient_emails = request.form.get('recipient_emails').split(',')
            
            # Update config
            config.EMAIL_CONFIG['smtp_server'] = smtp_server
            config.EMAIL_CONFIG['smtp_port'] = int(smtp_port)
            config.EMAIL_CONFIG['sender_email'] = sender_email
            if sender_password:  # Only update if provided
                config.EMAIL_CONFIG['sender_password'] = sender_password
            config.EMAIL_CONFIG['recipient_emails'] = recipient_emails
            
            flash('Email settings updated successfully', 'success')
        
        elif action == 'update_detection':
            # Update detection settings
            detection_confidence = request.form.get('detection_confidence')
            detection_interval = request.form.get('detection_interval')
            
            # Update config
            config.DETECTION_CONFIDENCE = float(detection_confidence)
            config.DETECTION_INTERVAL = int(detection_interval)
            
            flash('Detection settings updated successfully', 'success')
        
        elif action == 'add_camera':
            # Add new camera
            camera_id = request.form.get('camera_id')
            camera_source = request.form.get('camera_source')
            
            if camera_id and camera_source:
                # Add camera to manager
                success = camera_manager.add_camera(camera_id, camera_source)
                
                if success:
                    # Update config
                    config.CAMERA_SOURCES[camera_id] = camera_source
                    flash(f'Camera {camera_id} added successfully', 'success')
                else:
                    flash(f'Failed to add camera {camera_id}', 'danger')
        
        elif action == 'remove_camera':
            # Remove camera
            camera_id = request.form.get('camera_id')
            
            if camera_id:
                # Remove camera from manager
                success = camera_manager.remove_camera(camera_id)
                
                if success:
                    # Update config
                    if camera_id in config.CAMERA_SOURCES:
                        del config.CAMERA_SOURCES[camera_id]
                    flash(f'Camera {camera_id} removed successfully', 'success')
                else:
                    flash(f'Failed to remove camera {camera_id}', 'danger')
        
        elif action == 'test_email':
            # Send test email
            success = email_sender.send_email(
                subject="Test Email",
                body="<h1>Velodrome Test Email</h1><p>This is a test email from the Velodrome system.</p>",
                recipients=None
            )
            
            if success:
                flash('Test email sent successfully', 'success')
            else:
                flash('Failed to send test email', 'danger')
    
    # Get camera IDs
    camera_ids = list(camera_manager.get_all_cameras().keys())
    
    return render_template(
        'settings.html',
        camera_ids=camera_ids,
        email_config=config.EMAIL_CONFIG,
        detection_confidence=config.DETECTION_CONFIDENCE,
        detection_interval=config.DETECTION_INTERVAL,
        camera_sources=config.CAMERA_SOURCES
    )

@app.route('/users', methods=['GET', 'POST'])
@login_required
@admin_required
def users():
    """User management page."""
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'add_user':
            # Add new user
            username = request.form.get('username')
            password = request.form.get('password')
            email = request.form.get('email')
            role = request.form.get('role')
            
            # Validate input
            if not username or not password or not email:
                flash('All fields are required', 'danger')
            elif len(password) < 6:
                flash('Password must be at least 6 characters', 'danger')
            else:
                try:
                    # Check if username exists
                    if db.db_type == 'mysql':
                        db.cursor.execute("SELECT id FROM users WHERE username = %s", (username,))
                    else:
                        db.cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
                    
                    if db.cursor.fetchone():
                        flash(f'Username {username} already exists', 'danger')
                    else:
                        # Hash password
                        password_hash = generate_password_hash(password)
                        
                        # Insert user
                        if db.db_type == 'mysql':
                            db.cursor.execute(
                                "INSERT INTO users (username, password, email, role) VALUES (%s, %s, %s, %s)",
                                (username, password_hash, email, role)
                            )
                        else:
                            db.cursor.execute(
                                "INSERT INTO users (username, password, email, role) VALUES (?, ?, ?, ?)",
                                (username, password_hash, email, role)
                            )
                        
                        db.connection.commit()
                        flash(f'User {username} added successfully', 'success')
                except Exception as e:
                    logger.error(f"Error adding user: {e}")
                    flash('An error occurred while adding user', 'danger')
        
        elif action == 'delete_user':
            # Delete user
            user_id = request.form.get('user_id')
            
            if user_id:
                try:
                    # Delete user
                    if db.db_type == 'mysql':
                        db.cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
                    else:
                        db.cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
                    
                    db.connection.commit()
                    flash('User deleted successfully', 'success')
                except Exception as e:
                    logger.error(f"Error deleting user: {e}")
                    flash('An error occurred while deleting user', 'danger')
    
    # Get users
    try:
        db.cursor.execute("SELECT id, username, email, role FROM users")
        users_data = db.cursor.fetchall()
        
        users_list = []
        for user in users_data:
            users_list.append({
                'id': user[0],
                'username': user[1],
                'email': user[2],
                'role': user[3]
            })
    except Exception as e:
        logger.error(f"Error getting users: {e}")
        users_list = []
    
    return render_template('users.html', users=users_list)

@app.route('/api/stats/daily')
@login_required
def api_stats_daily():
    """API endpoint for daily statistics."""
    try:
        # Get parameters
        days = int(request.args.get('days', 7))
        camera_id = request.args.get('camera_id')
        
        # Calculate date range
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        # Get daily stats
        stats = db.get_daily_stats()
        
        # Filter by date range and camera
        filtered_stats = []
        for stat in stats:
            stat_date = stat.get('date')
            if isinstance(stat_date, str):
                stat_date = datetime.strptime(stat_date, "%Y-%m-%d").date()
            
            if start_date.date() <= stat_date <= end_date.date():
                if not camera_id or stat.get('camera_id') == camera_id:
                    filtered_stats.append(stat)
        
        return jsonify(filtered_stats)
    except Exception as e:
        logger.error(f"Error getting daily stats: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/stats/current')
@login_required
def api_stats_current():
    """API endpoint for current statistics."""
    try:
        # Get today's date
        today = datetime.now().strftime("%Y-%m-%d")
        
        # Get daily stats
        daily_stats = db.get_daily_stats(date=today)
        
        # Calculate totals
        totals = {
            'total_vehicles': sum(stat.get('total_vehicles', 0) for stat in daily_stats),
            'cars': sum(stat.get('cars', 0) for stat in daily_stats),
            'motorcycles': sum(stat.get('motorcycles', 0) for stat in daily_stats),
            'other_vehicles': sum(stat.get('other_vehicles', 0) for stat in daily_stats),
            'total_persons': sum(stat.get('total_persons', 0) for stat in daily_stats),
            'persons_in': sum(stat.get('persons_in', 0) for stat in daily_stats),
            'persons_out': sum(stat.get('persons_out', 0) for stat in daily_stats),
            'males': sum(stat.get('males', 0) for stat in daily_stats),
            'females': sum(stat.get('females', 0) for stat in daily_stats),
            'unknown_gender': sum(stat.get('unknown_gender', 0) for stat in daily_stats)
        }
        
        return jsonify({
            'today': today,
            'stats': daily_stats,
            'totals': totals
        })
    except Exception as e:
        logger.error(f"Error getting current stats: {e}")
        return jsonify({'error': str(e)}), 500

def start_scheduler():
    """Start the scheduler for automated tasks."""
    # Schedule daily report
    scheduler.schedule_daily_report()
    
    # Start scheduler
    scheduler.run_scheduler()
    logger.info("Scheduler started")

def start_cameras():
    """Start all cameras."""
    camera_manager.start_all()
    logger.info("Cameras started")

if __name__ == '__main__':
    # Start scheduler in a separate thread
    scheduler_thread = threading.Thread(target=start_scheduler)
    scheduler_thread.daemon = True
    scheduler_thread.start()
    
    # Start cameras in a separate thread
    cameras_thread = threading.Thread(target=start_cameras)
    cameras_thread.daemon = True
    cameras_thread.start()
    
    # Run Flask app
    app.run(
        host=config.FLASK_HOST,
        port=config.FLASK_PORT,
        debug=config.FLASK_DEBUG
    )

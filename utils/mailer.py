
"""
Email utility for Velodrome system.
Handles sending email alerts and reports.
"""
import os
import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.application import MIMEApplication
from datetime import datetime
import sys

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config
from utils.logger import get_logger

# Set up logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=config.LOG_FORMAT,
    datefmt=config.LOG_DATE_FORMAT
)
logger = logging.getLogger("velodrome_mailer")

class EmailSender:
    """Email sender for alerts and reports."""
    
    def __init__(self):
        """Initialize email sender with configuration."""
        self.smtp_server = config.EMAIL_CONFIG["smtp_server"]
        self.smtp_port = config.EMAIL_CONFIG["smtp_port"]
        self.sender_email = config.EMAIL_CONFIG["sender_email"]
        self.sender_password = config.EMAIL_CONFIG["sender_password"]
        self.recipient_emails = config.EMAIL_CONFIG["recipient_emails"]
        self.subject_prefix = config.EMAIL_CONFIG["subject_prefix"]
        self.data_logger = get_logger()
    
    def send_email(self, subject, body, attachments=None, recipients=None):
        """Send email with optional attachments."""
        try:
            # Create message
            msg = MIMEMultipart()
            msg["From"] = self.sender_email
            msg["To"] = ", ".join(recipients if recipients else self.recipient_emails)
            msg["Subject"] = f"{self.subject_prefix} {subject}"
            
            # Add body
            msg.attach(MIMEText(body, "html"))
            
            # Add attachments
            if attachments:
                for attachment_path in attachments:
                    if os.path.exists(attachment_path):
                        with open(attachment_path, "rb") as file:
                            part = MIMEApplication(file.read(), Name=os.path.basename(attachment_path))
                        
                        part["Content-Disposition"] = f'attachment; filename="{os.path.basename(attachment_path)}"'
                        msg.attach(part)
                    else:
                        logger.warning(f"Attachment not found: {attachment_path}")
            
            # Send email
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.send_message(msg)
            
            logger.info(f"Email sent: {subject}")
            return True
        except Exception as e:
            logger.error(f"Error sending email: {e}")
            return False
    
    def send_daily_report(self):
        """Send daily report email with attachments."""
        try:
            # Get today's date
            today = datetime.now().strftime("%Y-%m-%d")
            
            # Get summary from data logger
            summary = self.data_logger.get_daily_summary()
            
            # Export logs to Excel and PDF
            excel_path = self.data_logger.export_to_excel()
            pdf_path = self.data_logger.export_to_pdf()
            
            # Create email body
            body = f"""
            <html>
            <head>
                <style>
                    body {{ font-family: Arial, sans-serif; }}
                    h1 {{ color: #003366; }}
                    h2 {{ color: #0066cc; }}
                    table {{ border-collapse: collapse; width: 100%; }}
                    th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
                    th {{ background-color: #f2f2f2; }}
                    .summary {{ margin-bottom: 20px; }}
                </style>
            </head>
            <body>
                <h1>Velodrome Daily Report - {today}</h1>
                <p>Please find attached the daily detection logs in Excel and PDF formats.</p>
                
                <div class="summary">
                    <h2>Summary</h2>
            """
            
            # Add summary tables for each camera
            for camera_id, stats in summary['cameras'].items():
                body += f"""
                    <h3>Camera: {camera_id}</h3>
                    <table>
                        <tr>
                            <th colspan="2">Vehicle Statistics</th>
                        </tr>
                        <tr>
                            <td>Total Vehicles</td>
                            <td>{stats['total_vehicles']}</td>
                        </tr>
                        <tr>
                            <td>Cars</td>
                            <td>{stats['cars']}</td>
                        </tr>
                        <tr>
                            <td>Motorcycles</td>
                            <td>{stats['motorcycles']}</td>
                        </tr>
                        <tr>
                            <td>Other Vehicles</td>
                            <td>{stats['other_vehicles']}</td>
                        </tr>
                        <tr>
                            <th colspan="2">Person Statistics</th>
                        </tr>
                        <tr>
                            <td>Total Persons</td>
                            <td>{stats['total_persons']}</td>
                        </tr>
                        <tr>
                            <td>Persons In</td>
                            <td>{stats['persons_in']}</td>
                        </tr>
                        <tr>
                            <td>Persons Out</td>
                            <td>{stats['persons_out']}</td>
                        </tr>
                        <tr>
                            <td>Males</td>
                            <td>{stats['males']}</td>
                        </tr>
                        <tr>
                            <td>Females</td>
                            <td>{stats['females']}</td>
                        </tr>
                        <tr>
                            <td>Unknown Gender</td>
                            <td>{stats['unknown_gender']}</td>
                        </tr>
                    </table>
                """
            
            body += """
                </div>
                
                <p>This is an automated report from the Velodrome Detection System.</p>
            </body>
            </html>
            """
            
            # Send email with attachments
            attachments = [path for path in [excel_path, pdf_path] if path]
            return self.send_email(
                subject=f"Daily Report - {today}",
                body=body,
                attachments=attachments
            )
        except Exception as e:
            logger.error(f"Error sending daily report: {e}")
            return False
    
    def send_alert(self, alert_type, message, image_path=None):
        """Send alert email with optional image attachment."""
        try:
            # Create email body
            body = f"""
            <html>
            <head>
                <style>
                    body {{ font-family: Arial, sans-serif; }}
                    h1 {{ color: #cc0000; }}
                    .alert {{ background-color: #ffeeee; padding: 15px; border-left: 5px solid #cc0000; }}
                </style>
            </head>
            <body>
                <h1>Velodrome Alert: {alert_type}</h1>
                <div class="alert">
                    <p>{message}</p>
                    <p>Time: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
                </div>
                
                <p>This is an automated alert from the Velodrome Detection System.</p>
            </body>
            </html>
            """
            
            # Send email with optional image attachment
            attachments = [image_path] if image_path and os.path.exists(image_path) else None
            return self.send_email(
                subject=f"Alert: {alert_type}",
                body=body,
                attachments=attachments
            )
        except Exception as e:
            logger.error(f"Error sending alert: {e}")
            return False

# Singleton instance
email_sender_instance = None

def get_email_sender():
    """Get or create email sender instance."""
    global email_sender_instance
    if email_sender_instance is None:
        email_sender_instance = EmailSender()
    return email_sender_instance

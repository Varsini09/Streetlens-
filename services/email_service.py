# services/email_service.py
from flask_mail import Mail, Message
import os

mail = Mail()

def init_mail(app):
    app.config['MAIL_SERVER'] = 'smtp.gmail.com'
    app.config['MAIL_PORT'] = 587
    app.config['MAIL_USE_TLS'] = True
    app.config['MAIL_USERNAME'] = os.getenv("MAIL_USERNAME")
    app.config['MAIL_PASSWORD'] = os.getenv("MAIL_PASSWORD")
    app.config['MAIL_DEFAULT_SENDER'] = os.getenv("MAIL_USERNAME")
    mail.init_app(app)


def send_complaint_email(issue_type, latitude, longitude, concern_authority_email, admin_email):
    subject = f"New Complaint Reported: {issue_type}"
    body = f"""
A new civic issue has been reported.

Issue Type: {issue_type}
Location: {latitude}, {longitude}
Google Maps: https://maps.google.com/?q={latitude},{longitude}

Please review and take necessary action.
"""

    # Email to concern authority
    msg1 = Message(subject, recipients=[concern_authority_email], body=body)
    mail.send(msg1)

    # Email to admin
    msg2 = Message(f"[Admin Copy] {subject}", recipients=[admin_email], body=body)
    mail.send(msg2)

def send_user_confirmation(user_email, issue_type, complaint_id):
    subject = f"Your complaint #{complaint_id} has been submitted"
    body = f"""
Thanks for reporting a {issue_type} issue — you earned 10 points!

We've notified the responsible authority. You can track the status of this complaint anytime using your email on the tracking page.

Complaint ID: {complaint_id}
"""
    msg = Message(subject, recipients=[user_email], body=body)
    mail.send(msg)
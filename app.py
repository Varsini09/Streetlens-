from flask import Flask, request, jsonify, render_template
from db import get_db_connection
from services.email_service import init_mail, send_complaint_email
from dotenv import load_dotenv
import os

load_dotenv()

app = Flask(__name__)
init_mail(app)

@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


@app.route("/complaints", methods=["POST"])
def add_complaint():
    data = request.get_json()

    conn = get_db_connection()
    # cursor = conn.cursor(dictionary=True)
    cursor = conn.cursor(dictionary=True, buffered=True)

    # Look up authority info based on concern_authority text match
    cursor.execute("SELECT * FROM authority_zones WHERE concern_authority = %s", (data["concern_authority"],))
    authority = cursor.fetchone()

    if not authority:
        cursor.close()
        conn.close()
        return jsonify({"error": "No matching authority zone found"}), 400

    # Insert complaint
    cursor.execute("""
        INSERT INTO complaints (issue_type, latitude, longitude, concern_authority, higher_authority)
        VALUES (%s, %s, %s, %s, %s)
    """, (data["issue_type"], data["latitude"], data["longitude"],
          authority["concern_authority"], authority["higher_authority"]))
    conn.commit()
    cursor.close()
    conn.close()

    # Send emails
    try:
        send_complaint_email(
            issue_type=data["issue_type"],
            latitude=data["latitude"],
            longitude=data["longitude"],
            concern_authority_email=authority["concern_authority_email"],
            admin_email=os.getenv("ADMIN_EMAIL")
        )
    except Exception as e:
        print(f"Email failed to send: {e}")
        # Complaint is still saved even if email fails — don't block the response

    return jsonify({"message": "Complaint added and emails sent"}), 201


@app.route("/complaints", methods=["GET"])
def get_complaints():
    conn = get_db_connection()
    # cursor = conn.cursor(dictionary=True)
    cursor = conn.cursor(dictionary=True, buffered=True)
    cursor.execute("SELECT * FROM complaints ORDER BY created_at DESC")
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(rows), 200

import os
from werkzeug.utils import secure_filename
from services.gemini_service import classify_issue
from services.routing_service import find_nearest_zone
from services.email_service import send_complaint_email, send_user_confirmation

UPLOAD_FOLDER = "static/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@app.route("/capture")
def capture_page():
    return render_template("capture.html")


@app.route("/submit-complaint", methods=["POST"])
def submit_complaint():
    name = request.form["name"]
    email = request.form["email"]
    latitude = float(request.form["latitude"])
    longitude = float(request.form["longitude"])
    photo = request.files["photo"]

    # Save photo
    filename = secure_filename(photo.filename)
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    photo.save(filepath)

    # 1. Classify with Gemini
    try:
        issue_type, confidence = classify_issue(filepath)
    except Exception as e:
        return jsonify({"error": f"Classification failed: {e}"}), 500

    # 2. Find nearest ward/authority
    zone = find_nearest_zone(latitude, longitude)
    if not zone:
        return jsonify({"error": "No authority zone configured"}), 400

    conn = get_db_connection()
    # cursor = conn.cursor(dictionary=True)
    cursor = conn.cursor(dictionary=True, buffered=True)

    # 3. Get or create user
    cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
    user = cursor.fetchone()
    if not user:
        cursor.execute("INSERT INTO users (name, email) VALUES (%s, %s)", (name, email))
        conn.commit()
        user_id = cursor.lastrowid
    else:
        user_id = user["id"]

    # 4. Insert complaint
    cursor.execute("""
        INSERT INTO complaints (issue_type, confidence_score, latitude, longitude,
                                 concern_authority, higher_authority, image_ref, user_id)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """, (issue_type, confidence, latitude, longitude,
          zone["concern_authority"], zone["higher_authority"], filepath, user_id))
    conn.commit()
    complaint_id = cursor.lastrowid

    # 5. Award points
    cursor.execute("UPDATE users SET points = points + 10 WHERE id = %s", (user_id,))
    conn.commit()

    cursor.close()
    conn.close()

    # 6. Send emails (non-blocking on failure)
    try:
        send_complaint_email(issue_type, latitude, longitude,
                              zone["concern_authority_email"], os.getenv("ADMIN_EMAIL"))
        send_user_confirmation(email, issue_type, complaint_id)
    except Exception as e:
        print(f"Email failed: {e}")

    return jsonify({
        "message": "Complaint submitted",
        "issue_type": issue_type,
        "confidence": confidence,
        "complaint_id": complaint_id
    }), 201

@app.route("/my-complaints", methods=["GET"])
def my_complaints():
    email = request.args.get("email")
    if not email:
        return jsonify({"error": "Email required"}), 400

    conn = get_db_connection()
    # cursor = conn.cursor(dictionary=True)
    cursor = conn.cursor(dictionary=True, buffered=True)

    cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
    user = cursor.fetchone()

    if not user:
        cursor.close()
        conn.close()
        return jsonify({"error": "No user found with this email"}), 404

    cursor.execute("""
        SELECT id, issue_type, confidence_score, latitude, longitude,
               concern_authority, status, created_at
        FROM complaints
        WHERE user_id = %s
        ORDER BY created_at DESC
    """, (user["id"],))
    complaints = cursor.fetchall()

    cursor.close()
    conn.close()

    return jsonify({
        "name": user["name"],
        "points": user["points"],
        "complaints": complaints
    }), 200
@app.route("/track")
def track_page():
    return render_template("track.html")

@app.route("/complaints/<int:complaint_id>/status", methods=["PATCH"])
def update_status(complaint_id):
    data = request.get_json()
    new_status = data["status"]

    conn = get_db_connection()
    # cursor = conn.cursor(dictionary=True)
    cursor = conn.cursor(dictionary=True, buffered=True)

    cursor.execute("SELECT * FROM complaints WHERE id = %s", (complaint_id,))
    complaint = cursor.fetchone()
    if not complaint:
        cursor.close()
        conn.close()
        return jsonify({"error": "Complaint not found"}), 404

    cursor.execute("UPDATE complaints SET status = %s WHERE id = %s", (new_status, complaint_id))

    # Bonus points when marked Resolved (only once — check it wasn't already Resolved)
    if new_status == "Resolved" and complaint["status"] != "Resolved" and complaint["user_id"]:
        cursor.execute("UPDATE users SET points = points + 20 WHERE id = %s", (complaint["user_id"],))

    conn.commit()
    cursor.close()
    conn.close()

    return jsonify({"message": "Status updated"}), 200

if __name__ == "__main__":
    app.run(debug=True)
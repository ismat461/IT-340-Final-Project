import os
import re
import time
from collections import defaultdict
from datetime import timedelta #  imported datetime library for the session cookie expiry time Remember Me
from dotenv import load_dotenv
from flask import Flask, request, jsonify, session # imported session library
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY")

# Secure cookie settings for Remember Me
app.config["SESSION_COOKIE_HTTPONLY"] = True   #Our connection isn't secured
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"  # Browser only sens the cookie on same site requests, not cross-sit fetches
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(days=7)  # Remember me cookie lasts for 7 days

CORS(app, supports_credentials=True)

# Simple in-memory rate limiter: max 5 failed logins per IP within 60 seconds
FAILED_LOGINS = defaultdict(list)
MAX_ATTEMPTS = 5
WINDOW_SECONDS = 60


def is_rate_limited(ip_address):
    now = time.time()
    FAILED_LOGINS[ip_address] = [
        t for t in FAILED_LOGINS[ip_address] if now - t < WINDOW_SECONDS
    ]
    return len(FAILED_LOGINS[ip_address]) >= MAX_ATTEMPTS


# Function to connect to the MySQL database
# Suknain Database Functions
  
def connect_db():
    return mysql.connector.connect(
        host="100.68.100.30",
        user="gz_backend",
        password="Password123!",
        database="garbage_zone_db",
        connection_timeout=3  # Fast fails for 3 seconds if the DB VM is offline
    )

# Audit logging: records login events in the auth_audit_log table on the DB VM.
# The DB exports these rows to syslog, which are forwarded to the Log VM.
# NEVER pass passwords, hashes, or tokens into this function.
def log_auth_event(event_type, user_id=None, email=None, details=None):
    try:
        db = connect_db()
        cursor = db.cursor()

        # Placeholders prevent SQL injection
        sql = ("INSERT INTO auth_audit_log (event_type, user_id, email, source_ip, details) "
               "VALUES (%s, %s, %s, %s, %s)")
        cursor.execute(sql, (
            event_type,
            user_id,
            email[:255] if email else None,
            request.remote_addr,
            details,
        ))
        db.commit()
        cursor.close()
        db.close()
    except Exception:
        app.logger.exception("audit log insert failed")


@app.route("/ping")
def ping():
    return jsonify({"status": "node okay. FE -> BE, DB is off"})


# Supports both /check-session and account.js's /checkIsLoggedIn
@app.route("/check-session", methods=["GET"])
@app.route("/checkIsLoggedIn", methods=["GET"])
def check_session():
    if session.get("logged_in"):
        return jsonify({
            "logged_in": True,
            "first_name": session.get("first_name")
        }), 200
    return jsonify({"logged_in": False}), 200


# 1. Registration with Input Validation
@app.route("/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    first_name = (data.get("firstName") or "").strip()
    last_name = (data.get("lastName") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not first_name or not last_name or not email or not password:
        return jsonify({"error": "All fields are required."}), 400
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        return jsonify({"error": "Please enter a valid email address."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    hashed_password = generate_password_hash(password, method="scrypt")

    try:
        db = connect_db()
        cursor = db.cursor()

        # Placeholders prevent SQL injection
        sql = "INSERT INTO users (first_name, last_name, email, password_hash) VALUES (%s, %s, %s, %s)"
        cursor.execute(sql, (first_name, last_name, email, hashed_password))
        db.commit()

        cursor.close()
        db.close()
        return jsonify({"message": "Account created! You can now log in."}), 201

    except mysql.connector.IntegrityError:
        return jsonify({"error": "That email is already registered."}), 409
    except Exception as e:
        return jsonify({"error": "Database error: " + str(e)}), 500


# 2. Login with Brute-Force Protection & Secure Cookies
@app.route("/login", methods=["POST"])
def login():
    client_ip = request.remote_addr
    if is_rate_limited(client_ip):
        log_auth_event("LOGIN_BLOCKED", details="rate limit exceeded")
        return jsonify({"error": "Too many failed attempts. Try again in 1 minute."}), 429

    data = request.get_json() or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    remember_me = data.get("rememberMe", False)

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    try:
        db = connect_db()
        cursor = db.cursor(dictionary=True)
        sql = "SELECT * FROM users WHERE email = %s"
        cursor.execute(sql, (email,))
        user = cursor.fetchone()
        cursor.close()
        db.close()

        # Check if the user exists and the hashed password matches
        if user and check_password_hash(user["password_hash"], password):
            FAILED_LOGINS.pop(client_ip, None)
            log_auth_event("LOGIN_SUCCESS", user_id=user["user_id"], email=email)
            
            # Persistent log in cookie for Remember Me, on the browser via Flask
            session.permanent = bool(remember_me)   # permanent is a field of a session object
            session["logged_in"] = True              # if rememberME checked, make 7 day cookie. else, session ends with browser
            session["user_id"] = user["user_id"]
            session["first_name"] = user["first_name"]
            
            return jsonify({
                "message": "Login successful!",
                "first_name": user["first_name"]
            }), 200

        # Look up the user by email using a safe %s placeholder
        sql = "SELECT * FROM users WHERE email = %s"
        cursor.execute(sql, (email,))
        user = cursor.fetchone()

        cursor.close()
        db.close()

       
        else:
            FAILED_LOGINS[client_ip].append(time.time())
            log_auth_event(
                "LOGIN_FAILED",
                user_id=user["user_id"] if user else None,
                email=email,
                details="bad password" if user else "unknown email",
            )
            return jsonify({"error": "Wrong email or password."}), 401

    except Exception as e:
        return jsonify({"error": "Database error: " + str(e)}), 500


# 3. Logout
@app.route("/logout", methods=["POST"])
def logout():
    user_id = session.get("user_id")
    session.clear()
    log_auth_event("LOGOUT", user_id=user_id)
    return jsonify({"message": "Logged out successfully."}), 200


# 4. Save Address (Supports POST /addresses and POST /save-address)
@app.route("/addresses", methods=["POST"])
@app.route("/save-address", methods=["POST"])
def save_address():
    if not session.get("logged_in"):
        return jsonify({"error": "Please log in to save addresses."}), 401

    data = request.get_json() or {}
    street_address = (data.get("street_address") or data.get("streetAddress") or "").strip()
    city = (data.get("city") or "").strip()
    state = (data.get("state") or "").strip()
    zip_code = (data.get("zip_code") or data.get("zipCode") or "").strip()
    label = (data.get("label") or "Saved address").strip()

    if not street_address or not zip_code:
        return jsonify({"error": "Street address and ZIP code are required."}), 400

    try:
        db = connect_db()
        cursor = db.cursor()
        sql = ("INSERT INTO saved_addresses (user_id, label, street_address, city, state, zip_code) "
               "VALUES (%s, %s, %s, %s, %s, %s)")
        cursor.execute(sql, (session["user_id"], label, street_address, city, state, zip_code))
        db.commit()
        cursor.close()
        db.close()
        return jsonify({"message": "Address saved!"}), 201
    except Exception as e:
        return jsonify({"error": "Database error: " + str(e)}), 500



@app.route("/addresses", methods=["GET"])
def get_current_user_saved_addresses():
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Please log in to view your saved addresses."}), 401
    return get_saved_addresses(user_id)


# 5. Get Saved Addresses (Supports GET /addresses and GET /get-addresses)
@app.route("/get-addresses", methods=["GET"])
def get_addresses():
    if not session.get("logged_in"):
        return jsonify({"error": "Please log in to view saved addresses."}), 401

    try:
        db = connect_db()
        cursor = db.cursor(dictionary=True)
        sql = ("SELECT address_id, label, street_address, city, state, zip_code, created_at "
               "FROM saved_addresses WHERE user_id = %s ORDER BY created_at DESC")
        cursor.execute(sql, (session["user_id"],))
        addresses = cursor.fetchall()
        cursor.close()
        db.close()
        return jsonify({"addresses": addresses}), 200
    except Exception as e:
        return jsonify({"error": "Database error: " + str(e)}), 500


# 6. Delete a Saved Address (Requires Login)
@app.route("/delete-address/<int:address_id>", methods=["DELETE"])
def delete_address(address_id):
    if not session.get("logged_in"):
        return jsonify({"error": "Please log in to delete addresses."}), 401

    try:
        db = connect_db()
        cursor = db.cursor()
        sql = "DELETE FROM saved_addresses WHERE address_id = %s AND user_id = %s"
        cursor.execute(sql, (address_id, session["user_id"]))
        db.commit()
        deleted = cursor.rowcount
        cursor.close()
        db.close()

        if deleted == 0:
            return jsonify({"error": "Address not found."}), 404
        return jsonify({"message": "Address deleted."}), 200
    except Exception as e:
        return jsonify({"error": "Database error: " + str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

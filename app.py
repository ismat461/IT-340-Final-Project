import os
import re
import time
from collections import defaultdict
from datetime import timedelta  #  imported datetime library for the session cookie expiry time Remember Me
from flask import Flask, request, jsonify, session
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import timedelta #  imported datetime library for the session cookie expiry time Remember Me
import mysql.connector
import os


app = Flask(__name__)
# Moved into an environment variable
app.secret_key = os.environ["FLASK_SECRET_KEY"]
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False,
    PERMANENT_SESSION_LIFETIME=timedelta(days=7),
)

CORS(app, supports_credentials=True)

# Simple in-memory rate limiter for failed login attempts.
FAILED_LOGINS = defaultdict(list)
MAX_ATTEMPTS = 5
WINDOW_SECONDS = 60


def is_rate_limited(ip_address):
    now = time.time()
    FAILED_LOGINS[ip_address] = [
        timestamp for timestamp in FAILED_LOGINS[ip_address]
        if now - timestamp < WINDOW_SECONDS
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


def log_auth_event(event_type, user_id=None, email=None, details=None):
    """Write authentication events to the audit table. Never log secrets."""
    try:
        db = connect_db()
        cursor = db.cursor()
        cursor.execute(
            """INSERT INTO auth_audit_log
               (event_type, user_id, email, source_ip, details)
               VALUES (%s, %s, %s, %s, %s)""",
            (
                event_type,
                user_id,
                email[:255] if email else None,
                request.remote_addr,
                details,
            )
        )
        db.commit()
        cursor.close()
        db.close()
    except Exception:
        app.logger.exception("Authentication audit log insert failed")


# UNCOMMENT FOR NODE EVERYTIME WE WANT TO USE IT
''' 
def connect_db():
    return mysql.connector.connect(
        host="100.68.100.30",
        user="backend_node",
        password="Password123!",
        database="garbage_zone_db",
        connection_timeout=3  # Fast fails for 3 seconds if the DB VM is offline
    )
'''
# Ismat Database Functions
'''
def connect_db():
    return mysql.connector.connect(
        host="100.68.100.31",
        user="gz_backend",
        password="Password123!",
        database="garbage_zone_db",
        connection_timeout=3  # Fast fails for 3 seconds if the DB VM is offline
    )
'''
'''
# UNCOMMENT FOR NODE EVERYTIME WE WANT TO USE IT    
def connect_db():
    return mysql.connector.connect(
        host="100.68.100.31",
        user="backend_node",
        password="Password123!",
        database="garbage_zone_db",
        connection_timeout=3  # Fast fails for 3 seconds if the DB VM is offline
    )
'''
# Testing FE and Backend Node connection
@app.route("/ping")
def ping():
	return jsonify({"status": "node okay. FE -> BE, DB is off"})

# 1. Server-sided login check
@app.route("/check-session", methods=["GET"])
@app.route("/checkIsLoggedIn", methods=["GET"])
def checkIsLoggedIn():
    if session.get("logged_in") or ("email" in session and "user_id" in session):
        return jsonify({
            "logged_in": True,
            "first_name": session.get("first_name")
        }), 200
    return jsonify({"logged_in": False}), 200

# 2. Registration: Create a new user account
@app.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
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

# 3. Login: Verify email and password
@app.route("/login", methods=["POST"])
def login():
    client_ip = request.remote_addr
    if is_rate_limited(client_ip):
        log_auth_event("LOGIN_BLOCKED", details="rate limit exceeded")
        return jsonify({"error": "Too many failed attempts. Try again in 1 minute."}), 429

    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    remember = data.get("rememberMe", data.get("remember", False))

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    try:
        db = connect_db()
        cursor = db.cursor(dictionary=True)

        # Look up the user by email using a safe %s placeholder
        sql = "SELECT * FROM users WHERE email = %s"
        cursor.execute(sql, (email,))
        user = cursor.fetchone()

        cursor.close()
        db.close()

        # Check if the user exists and the hashed password matches
        if user and check_password_hash(user["password_hash"], password):
            FAILED_LOGINS.pop(client_ip, None)
            session.clear()
            log_auth_event(
                "LOGIN_SUCCESS",
                user_id=user["user_id"],
                email=email,
            )
            session["email"] = user["email"]
            session["first_name"] = user["first_name"]
            session["user_id"] = user["user_id"]
            session["logged_in"] = True
            session.permanent = bool(remember)
            return jsonify({
                "message": "Login successful!",
                "first_name": user["first_name"]
            }), 200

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


# 4. Server sided Logout
@app.route("/logout", methods=["POST"])
def logout():
    user_id = session.get("user_id")
    session.clear()
    log_auth_event("LOGOUT", user_id=user_id)
    return jsonify({"message": "Logged out successfully."}), 200


#M3 5.1 Saved addresses: list a user's saved addresses
@app.route("/addresses/<int:user_id>", methods=["GET"])
def get_saved_addresses(user_id):
    session_user_id = session.get("user_id")
    if session_user_id is None:
        return jsonify({"error": "Please log in to view your saved addresses."}), 401
    if user_id != session_user_id:
        return jsonify({"error": "You can only view your own saved addresses."}), 403

    try:
        db = connect_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute(
            """SELECT address_id, label, street_address, city, state, zip_code,
                      latitude, longitude, created_at
               FROM saved_addresses
               WHERE user_id = %s
               ORDER BY created_at DESC, address_id DESC""",
            (user_id,)
        )
        addresses = cursor.fetchall()
        cursor.close()
        db.close()
        return jsonify({"addresses": addresses}), 200
    except mysql.connector.Error:
        app.logger.exception("Could not load saved addresses for user %s", user_id)
        return jsonify({"error": "Saved addresses are temporarily unavailable. Please try again."}), 503

#M3 5.2 Saved addresses: list the signed-in user's saved addresses
@app.route("/addresses", methods=["GET"])
def get_current_user_saved_addresses():
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Please log in to view your saved addresses."}), 401
    return get_saved_addresses(user_id)


@app.route("/get-addresses", methods=["GET"])
def get_addresses_alias():
    return get_current_user_saved_addresses()

#M3 6. Saved addresses: save a searched address to a user's account
@app.route("/addresses", methods=["POST"])
@app.route("/save-address", methods=["POST"])
def save_address():
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Please log in to save addresses."}), 401

    data = request.get_json(silent=True) or {}
    street_address = (
        data.get("street_address")
        or data.get("streetAddress")
        or ""
    ).strip()
    zip_code = (
        data.get("zip_code")
        or data.get("zipCode")
        or ""
    ).strip()
    city = (data.get("city") or "Newark").strip()
    state = (data.get("state") or "NJ").strip()
    label = (data.get("label") or "Saved address").strip()

    if not street_address or not zip_code:
        return jsonify({"error": "A street address and ZIP code are required."}), 400

    try:
        db = connect_db()
        cursor = db.cursor()
        cursor.execute(
            """INSERT INTO saved_addresses
               (user_id, label, street_address, city, state, zip_code, latitude, longitude)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                user_id,
                label,
                street_address,
                city,
                state,
                zip_code,
                data.get("latitude"),
                data.get("longitude")
            )
        )
        db.commit()
        address_id = cursor.lastrowid
        cursor.close()
        db.close()
        return jsonify({"message": "Address saved.", "address_id": address_id}), 201
    except mysql.connector.Error:
        app.logger.exception("Could not save an address for user %s", user_id)
        return jsonify({"error": "Could not save your address right now. Please try again."}), 503

# 7. Delete a Saved Address (Requires Login)

@app.route("/delete-address/<int:address_id>", methods=["DELETE"])
def delete_address(address_id):
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Please log in to delete addresses."}), 401

    try:
        db = connect_db()
        cursor = db.cursor()
        cursor.execute(
            "DELETE FROM saved_addresses WHERE address_id = %s AND user_id = %s",
            (address_id, user_id)
        )
        db.commit()
        deleted = cursor.rowcount
        cursor.close()
        db.close()

        if deleted == 0:
            return jsonify({"error": "Address not found."}), 404
        return jsonify({"message": "Address deleted."}), 200
    except mysql.connector.Error:
        app.logger.exception(
            "Could not delete address %s for user %s",
            address_id,
            user_id
        )
        return jsonify({"error": "Could not delete the address right now. Please try again."}), 503

# Run the server on port 5000 so other VMs can reach it
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

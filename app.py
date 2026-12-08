import os
import re
import time
from collections import defaultdict
from datetime import timedelta
from dotenv import load_dotenv  # Loads secret keys from the hidden .env file
from flask import Flask, request, jsonify, session
from flask_cors import CORS  # Allows the Frontend VM (.10) to talk to this Backend VM (.20)
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector

# ==============================================================================
# 1. APP SETUP, SECRETS & SESSION COOKIE SECURITY
# ==============================================================================

# Load environment variables from .env (keeps FLASK_SECRET_KEY out of GitHub)
load_dotenv()

app = Flask(__name__)

# Secret key used by Flask to cryptographically sign session cookies
app.secret_key = os.environ["FLASK_SECRET_KEY"]

# Security settings for user login cookies
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,          # Blocks browser JS from reading cookies (prevents XSS theft)
    SESSION_COOKIE_SAMESITE="Lax",         # Helps protect against CSRF attacks
    SESSION_COOKIE_SECURE=False,           # False because we are running over HTTP on Tailscale
    PERMANENT_SESSION_LIFETIME=timedelta(days=7),  # "Remember Me" keeps users logged in for 7 days
)

# supports_credentials=True is required so the browser sends/receives session cookies
CORS(app, supports_credentials=True)


# ==============================================================================
# 2. BRUTE-FORCE RATE LIMITER (IN-MEMORY)
# ==============================================================================

# Tracks failed login timestamps per IP address: { "100.68.100.10": [time1, time2, ...] }
FAILED_LOGINS = defaultdict(list)
MAX_ATTEMPTS = 5       # Max failed logins allowed...
WINDOW_SECONDS = 60    # ...within a 60-second rolling window


def is_rate_limited(ip_address):
    """Returns True if this IP has 5 or more failed logins in the last 60 seconds."""
    now = time.time()
    # Remove any old failed attempts outside the 60-second window
    FAILED_LOGINS[ip_address] = [
        timestamp for timestamp in FAILED_LOGINS[ip_address]
        if now - timestamp < WINDOW_SECONDS
    ]
    return len(FAILED_LOGINS[ip_address]) >= MAX_ATTEMPTS


# ==============================================================================
# 3. DATABASE CONNECTION & AUTH AUDIT LOGGING
# ==============================================================================

def connect_db():
    """Opens a connection to Suknain's MySQL Database VM over Tailscale."""
    return mysql.connector.connect(
        host="100.68.100.30",
        user="gz_backend",
        password="Password123!",
        database="garbage_zone_db",
        connection_timeout=3  # Fails fast (3 sec) instead of hanging if the DB VM is offline
    )


def log_auth_event(event_type, user_id=None, email=None, details=None):
    """
    Records security events (LOGIN_SUCCESS, LOGIN_FAILED, LOGIN_BLOCKED, LOGOUT)
    into the auth_audit_log table. Never logs passwords or secrets.
    Wrapped in try/except so a logging error can never crash a real user's login.
    """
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


# ==============================================================================
# 4. HEALTH & CONNECTION CHECK ROUTES
# ==============================================================================

# Quick check to confirm Frontend -> Backend communication is up
@app.route("/ping")
def ping():
    return jsonify({"status": "node okay. FE -> BE, DB is off"})


# Live health check: verifies both Flask AND the MySQL database connection
@app.route("/health", methods=["GET"])
def health():
    try:
        db = connect_db()
        db.close()
        return jsonify({"backend": "ok", "database": "connected"}), 200
    except Exception:
        return jsonify({"backend": "ok", "database": "offline"}), 503


# ==============================================================================
# 5. AUTHENTICATION ROUTES (CHECK SESSION, REGISTER, LOGIN, LOGOUT)
# ==============================================================================

# Tells the frontend whether the current browser has an active login session
@app.route("/check-session", methods=["GET"])
@app.route("/checkIsLoggedIn", methods=["GET"])  # Alias used by account.js
def checkIsLoggedIn():
    if session.get("logged_in") or ("email" in session and "user_id" in session):
        return jsonify({
            "logged_in": True,
            "first_name": session.get("first_name")
        }), 200
    return jsonify({"logged_in": False}), 200


# Creates a new user account with input validation and scrypt password hashing
@app.route("/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}
    first_name = (data.get("firstName") or "").strip()
    last_name = (data.get("lastName") or "").strip()
    email = (data.get("email") or "").strip().lower()  # Normalize email to lowercase
    password = data.get("password") or ""

    # Basic input validation before touching the database
    if not first_name or not last_name or not email or not password:
        return jsonify({"error": "All fields are required."}), 400
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        return jsonify({"error": "Please enter a valid email address."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    # Hash the password with scrypt so plaintext passwords are never stored
    hashed_password = generate_password_hash(password, method="scrypt")

    try:
        db = connect_db()
        cursor = db.cursor()
        # Parameterized %s placeholders prevent SQL injection
        sql = "INSERT INTO users (first_name, last_name, email, password_hash) VALUES (%s, %s, %s, %s)"
        cursor.execute(sql, (first_name, last_name, email, hashed_password))
        db.commit()
        cursor.close()
        db.close()
        return jsonify({"message": "Account created! You can now log in."}), 201

    except mysql.connector.IntegrityError:
        # Triggered if the UNIQUE email constraint in MySQL is violated
        return jsonify({"error": "That email is already registered."}), 409
    except Exception:
        app.logger.exception("Registration database error")
        return jsonify({"error": "Registration is temporarily unavailable. Please try again."}), 503


# Verifies credentials, enforces rate limiting, and creates a signed session cookie
@app.route("/login", methods=["POST"])
def login():
    client_ip = request.remote_addr

    # Block the request if this IP exceeded 5 failed attempts in the last minute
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
        sql = "SELECT * FROM users WHERE email = %s"
        cursor.execute(sql, (email,))
        user = cursor.fetchone()
        cursor.close()
        db.close()

        # Verify that the user exists and the submitted password matches the stored hash
        if user and check_password_hash(user["password_hash"], password):
            FAILED_LOGINS.pop(client_ip, None)  # Reset failed attempts on successful login
            session.clear()                     # Clear any old session data first
            log_auth_event("LOGIN_SUCCESS", user_id=user["user_id"], email=email)

            # Store user identity in the signed Flask session cookie
            session["email"] = user["email"]
            session["first_name"] = user["first_name"]
            session["user_id"] = user["user_id"]
            session["logged_in"] = True
            session.permanent = bool(remember)  # True = 7-day cookie; False = expires on browser close

            return jsonify({
                "message": "Login successful!",
                "first_name": user["first_name"]
            }), 200
        else:
            # Record failed attempt for rate limiting and audit logging
            FAILED_LOGINS[client_ip].append(time.time())
            log_auth_event(
                "LOGIN_FAILED",
                user_id=user["user_id"] if user else None,
                email=email,
                details="bad password" if user else "unknown email",
            )
            return jsonify({"error": "Wrong email or password."}), 401

    except Exception:
        app.logger.exception("Login database error")
        return jsonify({"error": "Login is temporarily unavailable. Please try again."}), 503


# Clears the user's session cookie and logs the logout event
@app.route("/logout", methods=["POST"])
def logout():
    user_id = session.get("user_id")
    session.clear()
    log_auth_event("LOGOUT", user_id=user_id)
    return jsonify({"message": "Logged out successfully."}), 200


# ==============================================================================
# 6. SAVED ADDRESSES ROUTES (ALL REQUIRE LOGIN)
# ==============================================================================

# Returns saved addresses for a specific user_id (enforces ownership check)
@app.route("/addresses/<int:user_id>", methods=["GET"])
def get_saved_addresses(user_id):
    session_user_id = session.get("user_id")
    if session_user_id is None:
        return jsonify({"error": "Please log in to view your saved addresses."}), 401
    if user_id != session_user_id:
        # Prevents a logged-in user from viewing another user's addresses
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


# Convenience route used by account.js: returns addresses for whoever is logged in
@app.route("/addresses", methods=["GET"])
@app.route("/get-addresses", methods=["GET"])
def get_current_user_saved_addresses():
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Please log in to view your saved addresses."}), 401
    return get_saved_addresses(user_id)


# Saves a searched address (with optional lat/lng) to the logged-in user's account
@app.route("/addresses", methods=["POST"])
@app.route("/save-address", methods=["POST"])
def save_address():
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Please log in to save addresses."}), 401

    data = request.get_json(silent=True) or {}
    # Accepts either snake_case (from account.js) or camelCase field names
    street_address = (data.get("street_address") or data.get("streetAddress") or "").strip()
    zip_code = (data.get("zip_code") or data.get("zipCode") or "").strip()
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
                data.get("longitude"),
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


# Deletes a saved address ONLY if it belongs to the currently logged-in user
@app.route("/delete-address/<int:address_id>", methods=["DELETE"])
@app.route("/addresses/<int:address_id>", methods=["DELETE"])
def delete_address(address_id):
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Please log in to delete addresses."}), 401

    try:
        db = connect_db()
        cursor = db.cursor()
        # Checking BOTH address_id AND user_id prevents users from deleting others' addresses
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
        app.logger.exception("Could not delete address %s for user %s", address_id, user_id)
        return jsonify({"error": "Could not delete the address right now. Please try again."}), 503


# ==============================================================================
# 7. SERVER ENTRYPOINT
# ==============================================================================

# Listens on all interfaces (0.0.0.0) on port 5000 so Tailscale VMs can reach it.
# Managed automatically in the background by systemd (it340-backend.service).
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

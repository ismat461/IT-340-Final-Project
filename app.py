import hashlib
import os
import re
import secrets
import smtplib
import time
from collections import defaultdict
from datetime import timedelta
from email.message import EmailMessage
from dotenv import load_dotenv
from flask import Flask, request, jsonify, session
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector

# ==============================================================================
# 1. APP SETUP, SECRETS & SESSION COOKIE SECURITY
# ==============================================================================

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ["FLASK_SECRET_KEY"]
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False,
    PERMANENT_SESSION_LIFETIME=timedelta(days=7),
)

CORS(app, supports_credentials=True)

# Base URL used inside verification emails (can be overridden in .env)
VERIFY_BASE_URL = os.getenv("VERIFY_BASE_URL", "http://100.68.100.20:5000")


# ==============================================================================
# 2. BRUTE-FORCE RATE LIMITER (IN-MEMORY)
# ==============================================================================

FAILED_LOGINS = defaultdict(list)
MAX_ATTEMPTS = 5
WINDOW_SECONDS = 60


def is_rate_limited(ip_address):
    """Returns True if this IP has 5 or more failed logins in the last 60 seconds."""
    now = time.time()
    FAILED_LOGINS[ip_address] = [
        timestamp for timestamp in FAILED_LOGINS[ip_address]
        if now - timestamp < WINDOW_SECONDS
    ]
    return len(FAILED_LOGINS[ip_address]) >= MAX_ATTEMPTS


# ==============================================================================
# 3. DATABASE CONNECTION, EMAIL & AUTH AUDIT LOGGING
# ==============================================================================

def connect_db():
    """Opens a connection to Suknain's MySQL Database VM over Tailscale."""
    return mysql.connector.connect(
        host="100.68.100.30",
        user="gz_backend",
        password="Password123!",
        database="garbage_zone_db",
        connection_timeout=3
    )


def log_auth_event(event_type, user_id=None, email=None, details=None):
    """Records auth events in auth_audit_log. Never logs passwords or secrets."""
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


def send_verification_email(to_email, first_name, raw_token):
    """Sends an email verification link via Gmail SMTP using .env credentials."""
    gmail_user = os.getenv("GMAIL_USER")
    gmail_pass = os.getenv("GMAIL_APP_PASSWORD")
    if not gmail_user or not gmail_pass:
        app.logger.error("GMAIL_USER or GMAIL_APP_PASSWORD missing from .env")
        return False

    verify_link = f"{VERIFY_BASE_URL}/verify-email?token={raw_token}"
    msg = EmailMessage()
    msg["Subject"] = "Verify your Garbage Zone account"
    msg["From"] = gmail_user
    msg["To"] = to_email
    msg.set_content(
        f"Hi {first_name},\n\n"
        f"Thanks for registering! Please click the link below to verify your email address:\n\n"
        f"{verify_link}\n\n"
        f"This link expires in 24 hours.\n"
    )

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10) as smtp:
            smtp.login(gmail_user, gmail_pass)
            smtp.send_message(msg)
        return True
    except Exception:
        app.logger.exception("Failed to send verification email to %s", to_email)
        return False


# ==============================================================================
# 4. HEALTH & CONNECTION CHECK ROUTES
# ==============================================================================

@app.route("/ping")
def ping():
    return jsonify({"status": "node okay. FE -> BE, DB is off"})


@app.route("/health", methods=["GET"])
def health():
    try:
        db = connect_db()
        db.close()
        return jsonify({"backend": "ok", "database": "connected"}), 200
    except Exception:
        return jsonify({"backend": "ok", "database": "offline"}), 503


# ==============================================================================
# 5. AUTHENTICATION & EMAIL VERIFICATION ROUTES
# ==============================================================================

@app.route("/check-session", methods=["GET"])
@app.route("/checkIsLoggedIn", methods=["GET"])
def checkIsLoggedIn():
    if session.get("logged_in") or ("email" in session and "user_id" in session):
        return jsonify({
            "logged_in": True,
            "first_name": session.get("first_name")
        }), 200
    return jsonify({"logged_in": False}), 200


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
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    try:
        db = connect_db()
        cursor = db.cursor()
        sql = "INSERT INTO users (first_name, last_name, email, password_hash) VALUES (%s, %s, %s, %s)"
        cursor.execute(sql, (first_name, last_name, email, hashed_password))
        user_id = cursor.lastrowid

        # Store hashed verification token (expires in 24 hours)
        cursor.execute(
            """INSERT INTO email_verification_tokens (user_id, token_hash, expires_at)
               VALUES (%s, %s, NOW() + INTERVAL 24 HOUR)""",
            (user_id, token_hash)
        )
        db.commit()
        cursor.close()
        db.close()

        email_sent = send_verification_email(email, first_name, raw_token)
        if email_sent:
            return jsonify({"message": "Account created! Please check your email to verify your account."}), 201
        return jsonify({"message": "Account created, but we could not send the verification email."}), 201

    except mysql.connector.IntegrityError:
        return jsonify({"error": "That email is already registered."}), 409
    except Exception:
        app.logger.exception("Registration database error")
        return jsonify({"error": "Registration is temporarily unavailable. Please try again."}), 503


@app.route("/verify-email", methods=["GET"])
def verify_email():
    raw_token = (request.args.get("token") or "").strip()
    if not raw_token:
        return jsonify({"error": "Verification token is missing."}), 400

    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    try:
        db = connect_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute(
            """SELECT token_id, user_id
               FROM email_verification_tokens
               WHERE token_hash = %s
                 AND used_at IS NULL
                 AND expires_at > NOW()""",
            (token_hash,)
        )
        record = cursor.fetchone()

        if not record:
            cursor.close()
            db.close()
            return jsonify({"error": "Invalid or expired verification link."}), 400

        cursor.execute(
            "UPDATE email_verification_tokens SET used_at = NOW() WHERE token_id = %s",
            (record["token_id"],)
        )
        cursor.execute(
            "UPDATE users SET is_verified = TRUE WHERE user_id = %s",
            (record["user_id"],)
        )
        db.commit()
        cursor.close()
        db.close()

        log_auth_event("EMAIL_VERIFIED", user_id=record["user_id"])
        return jsonify({"message": "Email verified! You can now log in."}), 200

    except Exception:
        app.logger.exception("Email verification error")
        return jsonify({"error": "Verification is temporarily unavailable. Please try again."}), 503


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
        sql = "SELECT * FROM users WHERE email = %s"
        cursor.execute(sql, (email,))
        user = cursor.fetchone()
        cursor.close()
        db.close()

        if user and check_password_hash(user["password_hash"], password):
            # Block login if is_verified exists and is False/0
            if not user.get("is_verified", True):
                log_auth_event("LOGIN_UNVERIFIED", user_id=user["user_id"], email=email)
                return jsonify({"error": "Please verify your email before logging in."}), 403

            FAILED_LOGINS.pop(client_ip, None)
            session.clear()
            log_auth_event("LOGIN_SUCCESS", user_id=user["user_id"], email=email)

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

    except Exception:
        app.logger.exception("Login database error")
        return jsonify({"error": "Login is temporarily unavailable. Please try again."}), 503


@app.route("/logout", methods=["POST"])
def logout():
    user_id = session.get("user_id")
    session.clear()
    log_auth_event("LOGOUT", user_id=user_id)
    return jsonify({"message": "Logged out successfully."}), 200


# ==============================================================================
# 6. SAVED ADDRESSES ROUTES (ALL REQUIRE LOGIN)
# ==============================================================================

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


@app.route("/addresses", methods=["GET"])
@app.route("/get-addresses", methods=["GET"])
def get_current_user_saved_addresses():
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Please log in to view your saved addresses."}), 401
    return get_saved_addresses(user_id)


@app.route("/addresses", methods=["POST"])
@app.route("/save-address", methods=["POST"])
def save_address():
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Please log in to save addresses."}), 401

    data = request.get_json(silent=True) or {}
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


@app.route("/delete-address/<int:address_id>", methods=["DELETE"])
@app.route("/addresses/<int:address_id>", methods=["DELETE"])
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
        app.logger.exception("Could not delete address %s for user %s", address_id, user_id)
        return jsonify({"error": "Could not delete the address right now. Please try again."}), 503


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
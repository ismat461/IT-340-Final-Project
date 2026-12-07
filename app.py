from flask import Flask, request, jsonify
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector

app = Flask(__name__)
CORS(app)  # Allows communication between frontend and backend VMs


# Function to connect to the MySQL database

def connect_db():
    return mysql.connector.connect(
        host="100.68.100.30",
        user="gz_backend",
        password="Password123!",
        database="garbage_zone_db",
        connection_timeout=3  # Fast fails for 3 seconds if the DB VM is offline
    )
  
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
        # A logging failure must never break registration or login
        app.logger.exception("audit log insert failed")


# Testing FE and Backend Node connection
@app.route("/ping")
def ping():
	return jsonify({"status": "node okay. FE -> BE, DB is off"})

# 1. Registration: Create a new user account
@app.route("/register", methods=["POST"])
def register():
    data = request.get_json()
    first_name = data.get("firstName")
    last_name = data.get("lastName")
    email = data.get("email")
    password = data.get("password")

    # Password Hashing: Store only the hashed version of the password for security.
    # method="scrypt" is explicit because the DB only accepts hashes starting with "scrypt:"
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
        # Registration is logged automatically by a DB trigger (USER_REGISTERED)
        return jsonify({"message": "Account created! You can now log in."}), 201

    except mysql.connector.IntegrityError:
        return jsonify({"error": "That email is already registered."}), 409
    except Exception as e:
        return jsonify({"error": "Database error: " + str(e)}), 500

# 2. Login: Verify email and password
@app.route("/login", methods=["POST"])
def login():
    data = request.get_json()
    email = data.get("email")
    password = data.get("password")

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
            log_auth_event("LOGIN_SUCCESS", user_id=user["user_id"], email=email)
            # Persistent log in cookie, server side for Remember Me
            #session['logged_in'] = True;
            return jsonify({
                "message": "Login successful!",
                "first_name": user["first_name"]
            }), 200
            
        else:
            log_auth_event(
                "LOGIN_FAILED",
                user_id=user["user_id"] if user else None,
                email=email,
                details="bad password" if user else "unknown email",
            )
            #session['logged_in'] = False;
            return jsonify({"error": "Wrong email or password."}), 401

    except Exception as e:
        return jsonify({"error": "Database error: " + str(e)}), 500

# Run the server on port 5000 so other VMs can reach it
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

from flask import Flask, request, jsonify, session # imported session library
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import timedelta #  imported datetime library for the session cookie expiry time Remember Me
import mysql.connector
import os


app = Flask(__name__)
# Moved into an environment variable
app.secret_key = os.environ["FLASK_SECRET_KEY"]
app.config.update(
	SESSION_COOKIE_HTTPONLY=True,	# Javascript can't read the cookies, so it blocks theft via XSS
	SESSION_COOKIE_SAMESITE="Lax", # Browser only sens the cookie on same site requests, not cross-sit fetches
	SESSION_COOKIE_SECURE=False, # We're on HTTP, so must be false or cookies won't get sent
	PERMANENT_SESSION_LIFETIME=timedelta(days=30),#Remember me cookie lasts for 30 days
)

# CORS no longer required because of the FE -> BE proxy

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

# 1. Server sided login check
@app.route("/checkIsLoggedIn")
def checkIsLoggedIn():
	if "email" in session and "user_id" in session:
		return jsonify({"logged_in": True, "first_name": session["first_name"]})
	session.clear()
	return jsonify({"logged_in": False})

# 2. Registration: Create a new user account
@app.route("/register", methods=["POST"])
def register():
    data = request.get_json()
    first_name = data.get("firstName")
    last_name = data.get("lastName")
    email = data.get("email")
    password = data.get("password")

    # Password Hashing: Store only the hashed version of the password for security
    hashed_password = generate_password_hash(password)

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
    data = request.get_json()
    email = data.get("email")
    password = data.get("password")
    remember = data.get("remember", False) # True/False from the remember me checkbox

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
            # Persistent log in cookie, server side for Remember Me
            session.clear() # Wipe out previous cookies/users before setting the new cookie
            session["email"] = user["email"]
            session["first_name"] = user["first_name"] 
            session["user_id"] = user["user_id"]
            session.permanent = remember # permanent is a field of a session object
            				                      # if rememberME checked, make 30 day cookie. else, session ends with browser
            return jsonify({
                "message": "Login successful!",
                "first_name": user["first_name"]
            }), 200
            
        else:
            return jsonify({"error": "Wrong email or password."}), 401

    except Exception as e:
        return jsonify({"error": "Database error: " + str(e)}), 500


# 4. Server sided Logout
@app.route("/logout", methods=["POST"])
def logout():
	session.clear()
	return jsonify({"message": "Logged out."})


#M3 5. Saved addresses: list a user's saved addresses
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
            """SELECT address_id, label, street_address, city, state, zip_code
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

#M3 5. Saved addresses: list the signed-in user's saved addresses
@app.route("/addresses", methods=["GET"])
def get_current_user_saved_addresses():
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Please log in to view your saved addresses."}), 401
    return get_saved_addresses(user_id)

#M3 6. Saved addresses: save a searched address to a user's account
@app.route("/addresses", methods=["POST"])
def save_address():
    user_id = session.get("user_id")
    if user_id is None:
        return jsonify({"error": "Please log in to save addresses."}), 401

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Address details are required."}), 400

    street_address = data.get("street_address")
    zip_code = data.get("zip_code")
    if (
        not isinstance(street_address, str)
        or not street_address.strip()
        or not isinstance(zip_code, str)
        or not zip_code.strip()
    ):
        return jsonify({"error": "A street address and ZIP code are required."}), 400

    street_address = street_address.strip()
    zip_code = zip_code.strip()

    try:
        db = connect_db()
        cursor = db.cursor()
        cursor.execute(
            """INSERT INTO saved_addresses
               (user_id, street_address, city, state, zip_code, latitude, longitude)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (
                user_id,
                street_address,
                data.get("city") or "Newark",
                data.get("state") or "NJ",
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

# Run the server on port 5000 so other VMs can reach it
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
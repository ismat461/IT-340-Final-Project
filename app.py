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
# Suknain Backend Function
def connect_db():
    return mysql.connector.connect(
        host="100.68.100.30",
        user="gz_backend",
        password="Password123!",
        database="garbage_zone_db",
        connection_timeout=3  # Fast fails for 3 seconds if the DB VM is offline
    )
'''
# UNCOMMENT FOR NODE EVERYTIME WE WANT TO USE IT
# Suknain Database Functions    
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

# 1. Server sided login check
@app.route("/checkIsLoggedIn")
def checkIsLoggedIn():
	if "email" in session:
		return jsonify({"logged_in": True, "first_name": session["first_name"]})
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
            session.permanent = remember # Where does permanent come from? it comes from the session library, and permanent is a field of a session object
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


# Run the server on port 5000 so other VMs can reach it
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

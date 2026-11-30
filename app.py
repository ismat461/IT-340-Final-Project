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
            # Persistent log in cookie, server side for Remember Me
            #session['logged_in'] = True;
            return jsonify({
                "message": "Login successful!",
                "first_name": user["first_name"]
            }), 200
            
        else:
            #session['logged_in'] = False;
            return jsonify({"error": "Wrong email or password."}), 401

    except Exception as e:
        return jsonify({"error": "Database error: " + str(e)}), 500

# Run the server on port 5000 so other VMs can reach it
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

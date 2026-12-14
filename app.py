
import os
import sys

from flask import Flask, redirect, url_for
from dotenv import load_dotenv

# =========================================================
# PROJECT ROOT
# =========================================================

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# =========================================================
# ENVIRONMENT VARIABLES
# =========================================================

load_dotenv()

# =========================================================
# DATABASE INITIALIZATION
# =========================================================

from database.database import initialize_database

# =========================================================
# FLASK IMPORTS
# =========================================================

from routes.auth import auth_bp
from routes.students import students_bp
from routes.attendance import attendance_bp

# =========================================================
# CREATE FLASK APPLICATION
# =========================================================

app = Flask(__name__)

# =========================================================
# SECRET KEY
# =========================================================

app.secret_key = os.getenv(
    "SECRET_KEY",
    "attendance-erp-development-key"
)

# =========================================================
# INITIALIZE SQLITE DATABASE
# =========================================================

initialize_database()

# =========================================================
# REGISTER BLUEPRINTS
# =========================================================

# MySQL authentication
app.register_blueprint(auth_bp)

# SQLite student management
app.register_blueprint(students_bp)

# SQLite attendance management
app.register_blueprint(attendance_bp)

# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():
    return redirect(url_for("auth.login"))

# =========================================================
# DASHBOARD
# =========================================================

@app.route("/dashboard")
def dashboard():
    return redirect(url_for("auth.login"))

# =========================================================
# ERROR HANDLERS
# =========================================================

@app.errorhandler(403)
def forbidden(error):
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Access Denied</title>
        <style>
            body {
                margin: 0;
                min-height: 100vh;
                display: flex;
                align-items: center;
                justify-content: center;
                font-family: Arial, sans-serif;
                background: #f5f7fb;
                color: #172033;
            }

            .card {
                background: white;
                padding: 40px;
                border-radius: 18px;
                text-align: center;
                box-shadow: 0 15px 40px rgba(0,0,0,0.08);
            }

            h1 {
                margin-bottom: 10px;
            }

            a {
                display: inline-block;
                margin-top: 20px;
                padding: 11px 18px;
                background: #315efb;
                color: white;
                text-decoration: none;
                border-radius: 9px;
            }
        </style>
    </head>

    <body>
        <div class="card">
            <h1>Access Denied</h1>

            <p>
                You do not have permission to access this page.
            </p>

            <a href="/">Return to Login</a>
        </div>
    </body>
    </html>
    """, 403

# =========================================================
# APPLICATION START
# =========================================================

if __name__ == "__main__":

    print()
    print("==========================================")
    print("        ATTENDANCE ERP SYSTEM")
    print("==========================================")
    print()

    print("Login:")
    print("http://127.0.0.1:5000/auth/login")
    print()

    print("==========================================")
    print()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )

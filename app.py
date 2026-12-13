
import os
import sys

# =========================================================
# PROJECT ROOT AND PYTHON PATH
# =========================================================

PROJECT_ROOT = os.path.dirname(
    os.path.abspath(__file__)
)

if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


# =========================================================
# STARTUP DIAGNOSTICS
# =========================================================

print("\n========== STARTUP DIAGNOSTICS ==========")
print("APP FILE:", __file__)
print("WORKING DIRECTORY:", os.getcwd())
print("PYTHON:", sys.executable)
print("PROJECT ROOT:", PROJECT_ROOT)

DATABASE_FILE = os.path.join(
    PROJECT_ROOT,
    "database",
    "mysql_auth.py"
)

print("DATABASE EXISTS:", os.path.exists(DATABASE_FILE))

try:
    import database.mysql_auth
    print("DATABASE IMPORT: SUCCESS")

except Exception as error:
    print("DATABASE IMPORT FAILED:", error)
    raise

print("=========================================\n")


# =========================================================
# FLASK IMPORTS
# =========================================================

from flask import Flask, redirect, url_for
from dotenv import load_dotenv


# =========================================================
# ENVIRONMENT VARIABLES
# =========================================================

load_dotenv(
    os.path.join(PROJECT_ROOT, ".env")
)


# =========================================================
# BLUEPRINT IMPORTS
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

app.secret_key = os.getenv("SECRET_KEY")

if not app.secret_key:
    raise RuntimeError(
        "SECRET_KEY is missing from the .env file. "
        "Please configure a secure SECRET_KEY."
    )


# =========================================================
# BLUEPRINT REGISTRATION
# =========================================================

app.register_blueprint(auth_bp)
app.register_blueprint(students_bp)
app.register_blueprint(attendance_bp)


# =========================================================
# HOME ROUTE
# =========================================================

@app.route("/")
def home():
    return redirect(url_for("auth.login"))


# =========================================================
# DASHBOARD ROUTE
# =========================================================

@app.route("/dashboard")
def dashboard():
    return redirect(url_for("auth.login"))


# =========================================================
# ERROR HANDLER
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

    print("Recognition Control:")
    print("http://127.0.0.1:5000/attendance/recognition")
    print()

    print("Server Mode: Local")
    print("Debug Mode: Disabled")
    print("Auto Reloader: Disabled")
    print()

    print("==========================================")
    print()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        use_reloader=False
    )

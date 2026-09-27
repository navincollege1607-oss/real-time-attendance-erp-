from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash
)

from werkzeug.security import (
    check_password_hash,
    generate_password_hash
)

from datetime import datetime

import sqlite3
import os

from database.mysql_auth import (
    get_user_by_username,
    create_student_account,
    username_exists
)


auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/auth"
)


# =========================================================
# SQLITE DATABASE PATH
# =========================================================

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

DATABASE_PATH = os.path.join(
    PROJECT_ROOT,
    "database",
    "attendance.db"
)


# =========================================================
# LOGIN
# =========================================================

@auth_bp.route(
    "/login",
    methods=["GET", "POST"]
)
def login():

    # -----------------------------------------------------
    # ALREADY LOGGED IN
    # -----------------------------------------------------

    if request.method == "GET":

        if "user_id" in session:

            # ADMIN
            if session.get("role") == "admin":

                return redirect(
                    url_for(
                        "attendance.attendance_home"
                    )
                )

            # STUDENT
            if session.get("role") == "student":

                if not session.get(
                    "profile_completed",
                    False
                ):

                    return redirect(
                        url_for(
                            "students.student_setup"
                        )
                    )

                return redirect(
                    url_for(
                        "auth.student_dashboard"
                    )
                )


    # -----------------------------------------------------
    # LOGIN FORM
    # -----------------------------------------------------

    if request.method == "POST":

        username = request.form.get(
            "username",
            ""
        ).strip()

        password = request.form.get(
            "password",
            ""
        )


        if not username or not password:

            flash(
                "Username and password are required.",
                "error"
            )

            return render_template(
                "login.html"
            )


        # -------------------------------------------------
        # GET USER FROM MYSQL
        # -------------------------------------------------

        try:

            user = get_user_by_username(
                username
            )

        except Exception as error:

            print(
                "Login database error:",
                error
            )

            flash(
                "Unable to connect to the login system.",
                "error"
            )

            return render_template(
                "login.html"
            )


        if user is None:

            flash(
                "Invalid username or password.",
                "error"
            )

            return render_template(
                "login.html"
            )


        # -------------------------------------------------
        # VERIFY PASSWORD
        # -------------------------------------------------

        try:

            password_valid = check_password_hash(
                user["password_hash"],
                password
            )

        except Exception as error:

            print(
                "Password verification error:",
                error
            )

            password_valid = False


        if not password_valid:

            flash(
                "Invalid username or password.",
                "error"
            )

            return render_template(
                "login.html"
            )


        # -------------------------------------------------
        # CREATE SESSION
        # -------------------------------------------------

        session.clear()

        session["user_id"] = user["id"]

        session["username"] = user["username"]

        session["role"] = user["role"]

        session["student_id"] = user["student_id"]

        session["profile_completed"] = bool(
            user["profile_completed"]
        )


        # -------------------------------------------------
        # ADMIN LOGIN
        # -------------------------------------------------

        if user["role"] == "admin":

            print(
                f"Admin login: {user['username']}"
            )

            return redirect(
                url_for(
                    "attendance.attendance_home"
                )
            )


        # -------------------------------------------------
        # STUDENT LOGIN
        # -------------------------------------------------

        if user["role"] == "student":

            print(
                f"Student login: "
                f"{user['username']} | "
                f"Student ID: "
                f"{user['student_id']}"
            )


            # Student account exists but profile
            # has not been linked yet.

            if not user["profile_completed"]:

                return redirect(
                    url_for(
                        "students.student_setup"
                    )
                )


            # Completed student account

            return redirect(
                url_for(
                    "auth.student_dashboard"
                )
            )


        # -------------------------------------------------
        # INVALID ROLE
        # -------------------------------------------------

        session.clear()

        flash(
            "Invalid account role.",
            "error"
        )

        return render_template(
            "login.html"
        )


    return render_template(
        "login.html"
    )


# =========================================================
# STUDENT ACCOUNT REGISTRATION
# =========================================================

@auth_bp.route(
    "/register",
    methods=["GET", "POST"]
)
def register():

    if request.method == "POST":

        username = request.form.get(
            "username",
            ""
        ).strip()

        password = request.form.get(
            "password",
            ""
        )

        confirm_password = request.form.get(
            "confirm_password",
            ""
        )


        # -------------------------------------------------
        # USERNAME VALIDATION
        # -------------------------------------------------

        if not username:

            flash(
                "Username is required.",
                "error"
            )

            return render_template(
                "register.html"
            )


        # -------------------------------------------------
        # PASSWORD VALIDATION
        # -------------------------------------------------

        if len(password) < 6:

            flash(
                "Password must contain at least 6 characters.",
                "error"
            )

            return render_template(
                "register.html"
            )


        if password != confirm_password:

            flash(
                "Passwords do not match.",
                "error"
            )

            return render_template(
                "register.html"
            )


        # -------------------------------------------------
        # CHECK USERNAME
        # -------------------------------------------------

        try:

            if username_exists(username):

                flash(
                    "Username already exists.",
                    "error"
                )

                return render_template(
                    "register.html"
                )

        except Exception as error:

            print(
                "Username check error:",
                error
            )

            flash(
                "Unable to check username.",
                "error"
            )

            return render_template(
                "register.html"
            )


        # -------------------------------------------------
        # CREATE PASSWORD HASH
        # -------------------------------------------------

        password_hash = generate_password_hash(
            password
        )


        # -------------------------------------------------
        # CREATE STUDENT ACCOUNT
        # -------------------------------------------------

        try:

            create_student_account(
                username,
                password_hash
            )

        except Exception as error:

            print(
                "Student account creation error:",
                error
            )

            flash(
                "Could not create account.",
                "error"
            )

            return render_template(
                "register.html"
            )


        flash(
            "Account created successfully. Please log in.",
            "success"
        )

        return redirect(
            url_for(
                "auth.login"
            )
        )


    return render_template(
        "register.html"
    )


# =========================================================
# STUDENT DASHBOARD
# =========================================================

@auth_bp.route(
    "/student-dashboard"
)
def student_dashboard():

    # -----------------------------------------------------
    # LOGIN CHECK
    # -----------------------------------------------------

    if "user_id" not in session:

        return redirect(
            url_for(
                "auth.login"
            )
        )


    # -----------------------------------------------------
    # STUDENT ONLY
    # -----------------------------------------------------

    if session.get("role") != "student":

        return redirect(
            url_for(
                "attendance.attendance_home"
            )
        )


    # -----------------------------------------------------
    # PROFILE COMPLETION CHECK
    # -----------------------------------------------------

    if not session.get(
        "profile_completed",
        False
    ):

        return redirect(
            url_for(
                "students.student_setup"
            )
        )


    student_id = session.get(
        "student_id"
    )


    if not student_id:

        return redirect(
            url_for(
                "students.student_setup"
            )
        )


    # -----------------------------------------------------
    # CONNECT TO SQLITE
    # -----------------------------------------------------

    connection = sqlite3.connect(
        DATABASE_PATH
    )

    connection.row_factory = sqlite3.Row

    cursor = connection.cursor()


    # =====================================================
    # STUDENT INFORMATION
    # =====================================================

    cursor.execute("""
        SELECT
            student_id,
            name,
            department,
            course,
            year,
            email,
            phone
        FROM students
        WHERE student_id = ?
        LIMIT 1
    """, (student_id,))


    student = cursor.fetchone()


    if student is None:

        connection.close()

        return redirect(
            url_for(
                "students.student_setup"
            )
        )


    # =====================================================
    # TOTAL PRESENT RECORDS
    # =====================================================

    cursor.execute("""
        SELECT COUNT(*)
        FROM attendance
        WHERE student_id = ?
        AND status = 'Present'
    """, (student_id,))


    present_count = cursor.fetchone()[0]


    # =====================================================
    # TOTAL PRESENT DAYS
    # =====================================================

    cursor.execute("""
        SELECT COUNT(DISTINCT date)
        FROM attendance
        WHERE student_id = ?
        AND status = 'Present'
    """, (student_id,))


    present_days = cursor.fetchone()[0]


    # =====================================================
    # TOTAL RECORDED CLASS DAYS
    # =====================================================

    cursor.execute("""
        SELECT COUNT(DISTINCT date)
        FROM attendance
    """)


    recorded_class_days = cursor.fetchone()[0]


    # =====================================================
    # ATTENDANCE PERCENTAGE
    # =====================================================

    if recorded_class_days > 0:

        attendance_percentage = round(
            (
                present_days
                / recorded_class_days
            ) * 100,
            1
        )

    else:

        attendance_percentage = 0


    # =====================================================
    # TODAY
    # =====================================================

    today = datetime.now().strftime(
        "%Y-%m-%d"
    )


    # =====================================================
    # TODAY'S ATTENDANCE
    # =====================================================

    cursor.execute("""
        SELECT COUNT(*)
        FROM attendance
        WHERE student_id = ?
        AND date = ?
        AND status = 'Present'
    """, (
        student_id,
        today
    ))


    present_today = cursor.fetchone()[0]


    # =====================================================
    # RECENT ATTENDANCE
    # =====================================================

    cursor.execute("""
        SELECT
            date,
            time,
            status,
            session
        FROM attendance
        WHERE student_id = ?
        ORDER BY
            date DESC,
            time DESC
        LIMIT 10
    """, (student_id,))


    recent_attendance = cursor.fetchall()


    # =====================================================
    # SESSION-WISE ATTENDANCE
    # =====================================================

    cursor.execute("""
        SELECT
            session,
            COUNT(*) AS attended
        FROM attendance
        WHERE student_id = ?
        AND status = 'Present'
        GROUP BY session
        ORDER BY session
    """, (student_id,))


    session_rows = cursor.fetchall()


    session_attendance = []


    for row in session_rows:

        session_name = (
            row["session"]
            if row["session"]
            else "General Session"
        )


        session_attendance.append({

            "session": session_name,

            "attended": row["attended"]

        })


    # =====================================================
    # CLOSE DATABASE
    # =====================================================

    connection.close()


    # =====================================================
    # RENDER STUDENT DASHBOARD
    # =====================================================

    print(
        "Opening student dashboard:",
        session.get("username"),
        "| Student ID:",
        student_id
    )


    return render_template(
        "student_dashboard.html",

        student=student,

        present_count=present_count,

        present_days=present_days,

        recorded_class_days=recorded_class_days,

        attendance_percentage=attendance_percentage,

        present_today=present_today,

        recent_attendance=recent_attendance,

        session_attendance=session_attendance
    )


# =========================================================
# STUDENT DASHBOARD DATA
# =========================================================

@auth_bp.route(
    "/student-dashboard-data"
)
def student_dashboard_data():

    if "user_id" not in session:

        return {
            "success": False,
            "message": "Login required."
        }, 401


    if session.get("role") != "student":

        return {
            "success": False,
            "message": "Student access required."
        }, 403


    return redirect(
        url_for(
            "auth.student_dashboard"
        )
    )


# =========================================================
# LOGOUT
# =========================================================

@auth_bp.route(
    "/logout"
)
def logout():

    session.clear()

    flash(
        "You have been logged out.",
        "success"
    )

    return redirect(
        url_for(
            "auth.login"
        )
    )
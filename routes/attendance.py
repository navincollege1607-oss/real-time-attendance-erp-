import os
import sys
import sqlite3
import subprocess
from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    jsonify,
    request,
    session
)

from database.db import get_db_connection

from auth.decorators import (
    login_required,
    admin_required
)


attendance_bp = Blueprint(
    "attendance",
    __name__,
    url_prefix="/attendance"
)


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


LIVE_ATTENDANCE_FILE = os.path.join(
    PROJECT_ROOT,
    "live_attendance.py"
)


# =========================================================
# ADMIN DASHBOARD
# =========================================================

@attendance_bp.route("/")
@admin_required
def attendance_home():

    connection = sqlite3.connect(
        DATABASE_PATH
    )

    cursor = connection.cursor()

    today = datetime.now().strftime(
        "%Y-%m-%d"
    )

    # -----------------------------------------------------
    # TOTAL STUDENTS
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*)
        FROM students
    """)

    total_students = cursor.fetchone()[0]

    # -----------------------------------------------------
    # PRESENT TODAY
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(DISTINCT student_id)
        FROM attendance
        WHERE date = ?
        AND status = 'Present'
    """, (today,))

    present_today = cursor.fetchone()[0]

    # -----------------------------------------------------
    # ABSENT TODAY
    # -----------------------------------------------------

    absent_today = max(
        0,
        total_students - present_today
    )

    # -----------------------------------------------------
    # TOTAL RECORDS TODAY
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*)
        FROM attendance
        WHERE date = ?
    """, (today,))

    records_today = cursor.fetchone()[0]

    # -----------------------------------------------------
    # ATTENDANCE PERCENTAGE
    # -----------------------------------------------------

    if total_students > 0:

        attendance_percentage = round(
            (
                present_today /
                total_students
            ) * 100,
            1
        )

    else:

        attendance_percentage = 0

    connection.close()

    return render_template(
        "dashboard.html",

        total_students=
            total_students,

        present_today=
            present_today,

        absent_today=
            absent_today,

        records_today=
            records_today,

        attendance_percentage=
            attendance_percentage
    )


# =========================================================
# ADMIN DASHBOARD DATA
# =========================================================

@attendance_bp.route(
    "/dashboard-data"
)
@admin_required
def dashboard_data():

    connection = sqlite3.connect(
        DATABASE_PATH
    )

    cursor = connection.cursor()

    today = datetime.now().strftime(
        "%Y-%m-%d"
    )

    # -----------------------------------------------------
    # TOTAL STUDENTS
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*)
        FROM students
    """)

    total_students = cursor.fetchone()[0]

    # -----------------------------------------------------
    # PRESENT TODAY
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(DISTINCT student_id)
        FROM attendance
        WHERE date = ?
        AND status = 'Present'
    """, (today,))

    present_today = cursor.fetchone()[0]

    # -----------------------------------------------------
    # ABSENT TODAY
    # -----------------------------------------------------

    absent_today = max(
        0,
        total_students - present_today
    )

    # -----------------------------------------------------
    # ATTENDANCE PERCENTAGE
    # -----------------------------------------------------

    if total_students > 0:

        attendance_percentage = round(
            (
                present_today /
                total_students
            ) * 100,
            1
        )

    else:

        attendance_percentage = 0

    # -----------------------------------------------------
    # RECORDS TODAY
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*)
        FROM attendance
        WHERE date = ?
    """, (today,))

    records_today = cursor.fetchone()[0]

    # -----------------------------------------------------
    # LAST 7 DAYS
    # -----------------------------------------------------

    cursor.execute("""
        SELECT
            date,
            COUNT(DISTINCT student_id)

        FROM attendance

        WHERE date >= date(
            'now',
            '-6 days'
        )

        AND status = 'Present'

        GROUP BY date

        ORDER BY date
    """)

    weekly_rows = cursor.fetchall()

    weekly_labels = []
    weekly_values = []

    for row in weekly_rows:

        weekly_labels.append(
            row[0]
        )

        weekly_values.append(
            row[1]
        )

    # -----------------------------------------------------
    # DEPARTMENT ATTENDANCE
    # -----------------------------------------------------

    cursor.execute("""
        SELECT
            students.department,
            COUNT(
                DISTINCT attendance.student_id
            )

        FROM attendance

        INNER JOIN students
        ON attendance.student_id =
           students.student_id

        WHERE attendance.date = ?
        AND attendance.status = 'Present'

        GROUP BY students.department

        ORDER BY COUNT(
            DISTINCT attendance.student_id
        ) DESC
    """, (today,))

    department_rows = cursor.fetchall()

    department_labels = []
    department_values = []

    for row in department_rows:

        department_labels.append(
            row[0]
            if row[0]
            else "Unknown"
        )

        department_values.append(
            row[1]
        )

    connection.close()

    return jsonify({

        "date": today,

        "total_students":
            total_students,

        "present_today":
            present_today,

        "absent_today":
            absent_today,

        "records_today":
            records_today,

        "attendance_percentage":
            attendance_percentage,

        "weekly": {

            "labels":
                weekly_labels,

            "values":
                weekly_values

        },

        "departments": {

            "labels":
                department_labels,

            "values":
                department_values

        }

    })


# =========================================================
# ATTENDANCE RECORDS
#
# ADMIN:
#     Can see all students.
#
# STUDENT:
#     Can see ONLY their own student_id.
#
# Date can be selected using:
#
#     /attendance/records?selected_date=2026-09-27
# =========================================================

@attendance_bp.route(
    "/records"
)
@login_required
def attendance_records():

    role = session.get(
        "role"
    )

    # -----------------------------------------------------
    # SELECTED DATE
    # -----------------------------------------------------

    selected_date = request.args.get(
        "selected_date",
        ""
    ).strip()

    # If no date selected,
    # use today's date.

    if not selected_date:

        selected_date = datetime.now().strftime(
            "%Y-%m-%d"
        )

    # -----------------------------------------------------
    # VALIDATE DATE
    # -----------------------------------------------------

    try:

        datetime.strptime(
            selected_date,
            "%Y-%m-%d"
        )

    except ValueError:

        selected_date = datetime.now().strftime(
            "%Y-%m-%d"
        )

    # -----------------------------------------------------
    # DATABASE
    # -----------------------------------------------------

    connection = sqlite3.connect(
        DATABASE_PATH
    )

    connection.row_factory = sqlite3.Row

    cursor = connection.cursor()

    # =====================================================
    # STUDENT
    # =====================================================

    if role == "student":

        student_id = session.get(
            "student_id"
        )

        # -------------------------------------------------
        # Safety check
        # -------------------------------------------------

        if not student_id:

            connection.close()

            return render_template(
                "attendance.html",

                records=[],

                selected_date=
                    selected_date,

                is_student=True,

                student_id=None,

                error=
                    "Your student account is not linked to a student record."
            )

        # -------------------------------------------------
        # IMPORTANT:
        #
        # Only this logged-in student's records
        # are returned.
        # -------------------------------------------------

        cursor.execute("""
            SELECT

                attendance.id,

                attendance.student_id,

                students.name,

                students.department,

                attendance.date,

                attendance.time,

                attendance.status,

                attendance.session

            FROM attendance

            LEFT JOIN students
            ON attendance.student_id =
               students.student_id

            WHERE attendance.student_id = ?

            AND attendance.date = ?

            ORDER BY
                attendance.time DESC

        """, (
            student_id,
            selected_date
        ))

        records = cursor.fetchall()

        connection.close()

        return render_template(

            "attendance.html",

            records=records,

            selected_date=
                selected_date,

            is_student=True,

            student_id=
                student_id,

            error=None
        )

    # =====================================================
    # ADMIN
    # =====================================================

    if role == "admin":

        cursor.execute("""
            SELECT

                attendance.id,

                attendance.student_id,

                students.name,

                students.department,

                attendance.date,

                attendance.time,

                attendance.status,

                attendance.session

            FROM attendance

            LEFT JOIN students
            ON attendance.student_id =
               students.student_id

            WHERE attendance.date = ?

            ORDER BY
                attendance.time DESC

        """, (
            selected_date,
        ))

        records = cursor.fetchall()

        connection.close()

        return render_template(

            "attendance.html",

            records=records,

            selected_date=
                selected_date,

            is_student=False,

            student_id=None,

            error=None
        )

    # -----------------------------------------------------
    # UNKNOWN ROLE
    # -----------------------------------------------------

    connection.close()

    return (
        "Invalid account role.",
        403
    )


# =========================================================
# FACE RECOGNITION PAGE
# ADMIN ONLY
# =========================================================

@attendance_bp.route(
    "/recognition"
)
@admin_required
def recognition_page():

    return render_template(
        "recognition.html"
    )


# =========================================================
# START FACE RECOGNITION
# ADMIN ONLY
# =========================================================

@attendance_bp.route(
    "/start-recognition",
    methods=["POST"]
)
@admin_required
def start_recognition():

    if not os.path.exists(
        LIVE_ATTENDANCE_FILE
    ):

        return jsonify({

            "success": False,

            "message":
                "live_attendance.py was not found."

        }), 404

    try:

        subprocess.Popen(

            [
                sys.executable,
                LIVE_ATTENDANCE_FILE
            ],

            cwd=PROJECT_ROOT
        )

        return jsonify({

            "success": True,

            "message":
                "Face recognition started."

        })

    except Exception as error:

        print(
            "Recognition start error:",
            error
        )

        return jsonify({

            "success": False,

            "message":
                "Could not start face recognition: "
                + str(error)

        }), 500

import os
import sys
import subprocess
import tempfile
import uuid
import threading

from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    jsonify,
    request,
    session
)

from database.mysql_auth import get_auth_connection

from auth.decorators import (
    login_required,
    admin_required
)


# =========================================================
# BLUEPRINT
# =========================================================

attendance_bp = Blueprint(
    "attendance",
    __name__,
    url_prefix="/attendance"
)


# =========================================================
# PROJECT PATHS
# =========================================================

PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

LIVE_ATTENDANCE_FILE = os.path.join(
    PROJECT_ROOT,
    "live_attendance.py"
)


# =========================================================
# RECOGNITION PROCESS MANAGEMENT
# =========================================================

recognition_process = None
recognition_stop_file = None

recognition_lock = threading.Lock()


def is_recognition_running():

    global recognition_process

    return (
        recognition_process is not None
        and recognition_process.poll() is None
    )


def cleanup_recognition_process():

    global recognition_process
    global recognition_stop_file

    if (
        recognition_process is not None
        and recognition_process.poll() is not None
    ):

        recognition_process = None

        if recognition_stop_file:

            try:
                if os.path.exists(recognition_stop_file):
                    os.remove(recognition_stop_file)

            except OSError:
                pass

        recognition_stop_file = None


# =========================================================
# ADMIN DASHBOARD
# =========================================================

@attendance_bp.route("/")
@admin_required
def attendance_home():

    connection = None
    cursor = None

    today = datetime.now().strftime("%Y-%m-%d")

    try:

        connection = get_auth_connection()
        cursor = connection.cursor()

        # TOTAL STUDENTS

        cursor.execute("""
            SELECT COUNT(*)
            FROM students
        """)

        total_students = cursor.fetchone()[0]

        # PRESENT TODAY

        cursor.execute("""
            SELECT COUNT(DISTINCT student_id)
            FROM attendance
            WHERE date = %s
              AND status = 'Present'
        """, (today,))

        present_today = cursor.fetchone()[0]

        # ABSENT TODAY

        absent_today = max(
            0,
            total_students - present_today
        )

        # TOTAL RECORDS TODAY

        cursor.execute("""
            SELECT COUNT(*)
            FROM attendance
            WHERE date = %s
        """, (today,))

        records_today = cursor.fetchone()[0]

        # ATTENDANCE PERCENTAGE

        attendance_percentage = (
            round(
                (present_today / total_students) * 100,
                1
            )
            if total_students > 0
            else 0
        )

        return render_template(
            "dashboard.html",
            total_students=total_students,
            present_today=present_today,
            absent_today=absent_today,
            records_today=records_today,
            attendance_percentage=attendance_percentage
        )

    except Exception as error:

        print("Admin dashboard error:", error)
        return "Unable to load dashboard.", 500

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# =========================================================
# ADMIN DASHBOARD DATA
# =========================================================

@attendance_bp.route("/dashboard-data")
@admin_required
def dashboard_data():

    connection = None
    cursor = None

    today = datetime.now().strftime("%Y-%m-%d")

    try:

        connection = get_auth_connection()
        cursor = connection.cursor()

        # TOTAL STUDENTS

        cursor.execute("""
            SELECT COUNT(*)
            FROM students
        """)

        total_students = cursor.fetchone()[0]

        # PRESENT TODAY

        cursor.execute("""
            SELECT COUNT(DISTINCT student_id)
            FROM attendance
            WHERE date = %s
              AND status = 'Present'
        """, (today,))

        present_today = cursor.fetchone()[0]

        # ABSENT TODAY

        absent_today = max(
            0,
            total_students - present_today
        )

        # ATTENDANCE PERCENTAGE

        attendance_percentage = (
            round(
                (present_today / total_students) * 100,
                1
            )
            if total_students > 0
            else 0
        )

        # RECORDS TODAY

        cursor.execute("""
            SELECT COUNT(*)
            FROM attendance
            WHERE date = %s
        """, (today,))

        records_today = cursor.fetchone()[0]

        # LAST 7 DAYS
        # MySQL / TiDB date syntax

        cursor.execute("""
            SELECT
                date,
                COUNT(DISTINCT student_id) AS total
            FROM attendance
            WHERE date >= DATE_FORMAT(
                DATE_SUB(CURDATE(), INTERVAL 6 DAY),
                '%Y-%m-%d'
            )
            AND status = 'Present'
            GROUP BY date
            ORDER BY date
        """)

        weekly_rows = cursor.fetchall()

        weekly_labels = []
        weekly_values = []

        for row in weekly_rows:

            weekly_labels.append(row[0])
            weekly_values.append(row[1])

        # DEPARTMENT ATTENDANCE

        cursor.execute("""
            SELECT
                students.department,
                COUNT(DISTINCT attendance.student_id) AS total
            FROM attendance

            INNER JOIN students
                ON attendance.student_id = students.student_id

            WHERE attendance.date = %s
              AND attendance.status = 'Present'

            GROUP BY students.department

            ORDER BY total DESC
        """, (today,))

        department_rows = cursor.fetchall()

        department_labels = []
        department_values = []

        for row in department_rows:

            department_labels.append(
                row[0] if row[0] else "Unknown"
            )

            department_values.append(row[1])

        return jsonify({

            "date": today,

            "total_students": total_students,

            "present_today": present_today,

            "absent_today": absent_today,

            "records_today": records_today,

            "attendance_percentage": attendance_percentage,

            "weekly": {
                "labels": weekly_labels,
                "values": weekly_values
            },

            "departments": {
                "labels": department_labels,
                "values": department_values
            }

        })

    except Exception as error:

        print("Dashboard data error:", error)

        return jsonify({
            "success": False,
            "message": "Unable to load dashboard data."
        }), 500

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# =========================================================
# ATTENDANCE RECORDS
#
# ADMIN: ALL STUDENTS
# STUDENT: OWN RECORDS ONLY
# =========================================================

@attendance_bp.route("/records")
@login_required
def attendance_records():

    role = session.get("role")

    selected_date = request.args.get(
        "selected_date",
        ""
    ).strip()

    if not selected_date:
        selected_date = datetime.now().strftime("%Y-%m-%d")

    # VALIDATE DATE

    try:

        datetime.strptime(
            selected_date,
            "%Y-%m-%d"
        )

    except ValueError:

        selected_date = datetime.now().strftime("%Y-%m-%d")

    connection = None
    cursor = None

    try:

        connection = get_auth_connection()
        cursor = connection.cursor(dictionary=True)

        # STUDENT RECORDS

        if role == "student":

            student_id = session.get("student_id")

            if not student_id:

                return render_template(
                    "attendance.html",
                    records=[],
                    selected_date=selected_date,
                    is_student=True,
                    student_id=None,
                    error=(
                        "Your student account is not linked "
                        "to a student record."
                    )
                )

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
                    ON attendance.student_id = students.student_id

                WHERE attendance.student_id = %s
                  AND attendance.date = %s

                ORDER BY attendance.time DESC

            """, (
                student_id,
                selected_date
            ))

            records = cursor.fetchall()

            return render_template(
                "attendance.html",
                records=records,
                selected_date=selected_date,
                is_student=True,
                student_id=student_id,
                error=None
            )

        # ADMIN RECORDS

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
                    ON attendance.student_id = students.student_id

                WHERE attendance.date = %s

                ORDER BY attendance.time DESC

            """, (selected_date,))

            records = cursor.fetchall()

            return render_template(
                "attendance.html",
                records=records,
                selected_date=selected_date,
                is_student=False,
                student_id=None,
                error=None
            )

        return "Invalid account role.", 403

    except Exception as error:

        print("Attendance records error:", error)

        return render_template(
            "attendance.html",
            records=[],
            selected_date=selected_date,
            is_student=(role == "student"),
            student_id=session.get("student_id"),
            error="Unable to load attendance records."
        ), 500

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# =========================================================
# FACE RECOGNITION PAGE
# ADMIN ONLY
# =========================================================

@attendance_bp.route("/recognition")
@admin_required
def recognition_page():

    return render_template("recognition.html")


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

    global recognition_process
    global recognition_stop_file

    if not os.path.isfile(LIVE_ATTENDANCE_FILE):

        return jsonify({
            "success": False,
            "message": "live_attendance.py was not found."
        }), 404

    with recognition_lock:

        cleanup_recognition_process()

        if is_recognition_running():

            return jsonify({
                "success": True,
                "message": "Face recognition is already running."
            })

        try:

            recognition_stop_file = os.path.join(
                tempfile.gettempdir(),
                "attendance_stop_" + uuid.uuid4().hex + ".signal"
            )

            process_environment = os.environ.copy()

            process_environment[
                "ATTENDANCE_STOP_FILE"
            ] = recognition_stop_file

            recognition_process = subprocess.Popen(
                [
                    sys.executable,
                    LIVE_ATTENDANCE_FILE
                ],
                cwd=PROJECT_ROOT,
                env=process_environment
            )

            return jsonify({
                "success": True,
                "message": "Face recognition started."
            })

        except Exception as error:

            print("Recognition start error:", error)

            recognition_process = None
            recognition_stop_file = None

            return jsonify({
                "success": False,
                "message": (
                    "Could not start face recognition: "
                    + str(error)
                )
            }), 500


# =========================================================
# STOP FACE RECOGNITION
# ADMIN ONLY
# =========================================================

@attendance_bp.route(
    "/stop-recognition",
    methods=["POST"]
)
@admin_required
def stop_recognition():

    global recognition_process
    global recognition_stop_file

    with recognition_lock:

        cleanup_recognition_process()

        if not is_recognition_running():

            return jsonify({
                "success": False,
                "message": "No active recognition session was found."
            }), 400

        try:

            if not recognition_stop_file:

                return jsonify({
                    "success": False,
                    "message": "Stop signal is unavailable."
                }), 500

            with open(
                recognition_stop_file,
                "w",
                encoding="utf-8"
            ) as stop_file:

                stop_file.write("STOP")

            return jsonify({
                "success": True,
                "message": (
                    "Stop command sent. "
                    "The camera is closing."
                )
            })

        except Exception as error:

            print("Recognition stop error:", error)

            return jsonify({
                "success": False,
                "message": (
                    "Could not stop recognition: "
                    + str(error)
                )
            }), 500


# =========================================================
# RECOGNITION STATUS
# ADMIN ONLY
# =========================================================

@attendance_bp.route("/recognition-status")
@admin_required
def recognition_status():

    with recognition_lock:

        running = is_recognition_running()

        if not running:
            cleanup_recognition_process()

    return jsonify({
        "running": running
    })

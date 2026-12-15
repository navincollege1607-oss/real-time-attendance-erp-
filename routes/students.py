
import base64
import uuid

import cv2
import numpy as np

from flask import (
    Blueprint,
    render_template,
    request,
    jsonify,
    redirect,
    url_for,
    session
)

from werkzeug.security import generate_password_hash

from database.mysql_auth import (
    get_auth_connection,
    complete_student_account,
    create_student_account,
    username_exists
)

from database.face_samples import (
    delete_student_samples
)

from auth.decorators import (
    login_required,
    admin_required,
    student_required
)

from registration.enrollment_manager import (
    enrollment_manager
)


students_bp = Blueprint(
    "students",
    __name__,
    url_prefix="/students"
)


# =========================================================
# HELPER
# =========================================================

def enrollment_access_allowed():

    if "user_id" not in session:
        return False

    role = session.get("role")

    if role == "admin":
        return True

    if role == "student":
        return not session.get("profile_completed", False)

    return False


# =========================================================
# DATABASE CLEANUP HELPER
# =========================================================

def cleanup_student_data(student_id):

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()
        cursor = connection.cursor()

        cursor.execute(
            "DELETE FROM attendance WHERE student_id = %s",
            (student_id,)
        )

        cursor.execute(
            "DELETE FROM face_samples WHERE student_id = %s",
            (student_id,)
        )

        cursor.execute(
            "DELETE FROM students WHERE student_id = %s",
            (student_id,)
        )

        connection.commit()

    except Exception:
        if connection:
            connection.rollback()
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


# =========================================================
# STUDENT LIST
# ADMIN ONLY
# =========================================================

@students_bp.route("/")
@admin_required
def student_list():

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                student_id,
                name,
                department,
                course,
                year,
                email,
                phone,
                created_at
            FROM students
            ORDER BY created_at DESC
        """)

        students = cursor.fetchall()

        return render_template(
            "student_list.html",
            students=students
        )

    except Exception as error:
        print("Student list database error:", error)
        return "Unable to load students.", 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


# =========================================================
# STUDENT FIRST-TIME SETUP
# =========================================================

@students_bp.route("/setup", methods=["GET"])
@student_required
def student_setup():

    if session.get("profile_completed", False):
        return redirect(
            url_for("auth.student_dashboard")
        )

    return render_template(
        "add_student.html",
        first_time_setup=True
    )


# =========================================================
# ADMIN ADD STUDENT
# =========================================================

@students_bp.route("/add")
@admin_required
def add_student():

    return render_template(
        "add_student.html",
        first_time_setup=False
    )


# =========================================================
# START FACE ENROLLMENT
# =========================================================

@students_bp.route(
    "/enrollment/start",
    methods=["POST"]
)
@login_required
def start_enrollment():

    if not enrollment_access_allowed():
        return jsonify({
            "success": False,
            "error": "You are not allowed to start enrollment."
        }), 403

    try:
        session_id = str(uuid.uuid4())

        enrollment_manager.start(session_id)

        return jsonify({
            "success": True,
            "session_id": session_id
        })

    except Exception as error:
        print("Enrollment start error:", error)

        return jsonify({
            "success": False,
            "error": "Unable to start face enrollment."
        }), 500


# =========================================================
# PROCESS FACE ENROLLMENT FRAME
# =========================================================

@students_bp.route(
    "/enrollment/process",
    methods=["POST"]
)
@login_required
def process_enrollment():

    if not enrollment_access_allowed():
        return jsonify({
            "success": False,
            "error": "You are not allowed to process enrollment."
        }), 403

    data = request.get_json(silent=True) or {}

    session_id = data.get("session_id")
    image_data = data.get("image")

    if not session_id:
        return jsonify({
            "success": False,
            "error": "Enrollment session is required."
        }), 400

    if not image_data:
        return jsonify({
            "success": False,
            "error": "Image data is required."
        }), 400

    enrollment = enrollment_manager.get(session_id)

    if enrollment is None:
        return jsonify({
            "success": False,
            "error": "Enrollment session not found."
        }), 404

    try:
        if "," in image_data:
            image_data = image_data.split(",", 1)[1]

        image_bytes = base64.b64decode(
            image_data,
            validate=True
        )

        image_array = np.frombuffer(
            image_bytes,
            dtype=np.uint8
        )

        frame = cv2.imdecode(
            image_array,
            cv2.IMREAD_COLOR
        )

        if frame is None:
            return jsonify({
                "success": False,
                "error": "Unable to decode image."
            }), 400

        result = enrollment.process_frame(frame)

        return jsonify({
            "success": True,
            **result
        })

    except Exception as error:
        print("Enrollment processing error:", error)

        return jsonify({
            "success": False,
            "error": "Unable to process enrollment frame."
        }), 500


# =========================================================
# SAVE ENROLLMENT
# =========================================================

@students_bp.route(
    "/enrollment/save",
    methods=["POST"]
)
@login_required
def save_enrollment():

    if not enrollment_access_allowed():
        return jsonify({
            "success": False,
            "error": "You are not allowed to save enrollment."
        }), 403

    data = request.get_json(silent=True) or {}

    # -----------------------------------------------------
    # STUDENT INFORMATION
    # -----------------------------------------------------

    session_id = data.get("session_id")

    student_id = data.get("student_id", "").strip()
    name = data.get("name", "").strip()
    department = data.get("department", "").strip()
    course = data.get("course", "").strip()
    year = data.get("year", "").strip()
    email = data.get("email", "").strip()
    phone = data.get("phone", "").strip()

    # -----------------------------------------------------
    # ADMIN ACCOUNT INFORMATION
    # -----------------------------------------------------

    account_username = data.get(
        "account_username",
        ""
    ).strip()

    account_password = data.get(
        "account_password",
        ""
    )

    account_confirm_password = data.get(
        "account_confirm_password",
        ""
    )

    role = session.get("role")

    # -----------------------------------------------------
    # VALIDATION
    # -----------------------------------------------------

    if not session_id:
        return jsonify({
            "success": False,
            "error": "Enrollment session is required."
        }), 400

    if not student_id:
        return jsonify({
            "success": False,
            "error": "Student ID is required."
        }), 400

    if not name:
        return jsonify({
            "success": False,
            "error": "Student name is required."
        }), 400

    enrollment = enrollment_manager.get(session_id)

    if enrollment is None:
        return jsonify({
            "success": False,
            "error": "Enrollment session not found."
        }), 404

    if not enrollment.is_finished():
        return jsonify({
            "success": False,
            "error": "Face enrollment is not complete."
        }), 400

    # -----------------------------------------------------
    # ADMIN ACCOUNT VALIDATION
    # -----------------------------------------------------

    if role == "admin":

        if not account_username:
            return jsonify({
                "success": False,
                "error": "Student login username is required."
            }), 400

        if len(account_password) < 6:
            return jsonify({
                "success": False,
                "error": "Student password must contain at least 6 characters."
            }), 400

        if account_password != account_confirm_password:
            return jsonify({
                "success": False,
                "error": "Student passwords do not match."
            }), 400

        try:
            if username_exists(account_username):
                return jsonify({
                    "success": False,
                    "error": "Username already exists."
                }), 400

        except Exception as error:
            print("Username check error:", error)

            return jsonify({
                "success": False,
                "error": "Unable to check username."
            }), 500

    # -----------------------------------------------------
    # STUDENT FIRST-TIME SETUP VALIDATION
    # -----------------------------------------------------

    elif role == "student":

        if session.get("profile_completed", False):
            return jsonify({
                "success": False,
                "error": "Student profile is already completed."
            }), 400

        account_username = session.get("username")

    else:
        return jsonify({
            "success": False,
            "error": "Invalid account role."
        }), 403

    # -----------------------------------------------------
    # CHECK STUDENT ID IN TIDB
    # -----------------------------------------------------

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT student_id
            FROM students
            WHERE student_id = %s
            LIMIT 1
        """, (student_id,))

        existing_student = cursor.fetchone()

        if existing_student is not None:
            return jsonify({
                "success": False,
                "error": "Student ID already exists."
            }), 400

        # -------------------------------------------------
        # CREATE STUDENT RECORD IN TIDB
        # -------------------------------------------------

        cursor.execute("""
            INSERT INTO students (
                student_id,
                name,
                department,
                course,
                year,
                email,
                phone
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (
            student_id,
            name,
            department,
            course,
            year,
            email,
            phone
        ))

        connection.commit()

    except Exception as error:
        if connection:
            connection.rollback()

        print("Student database insert error:", error)

        return jsonify({
            "success": False,
            "error": "Unable to create student record."
        }), 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    # -----------------------------------------------------
    # SAVE FACE SAMPLES IN TIDB
    # -----------------------------------------------------

    try:
        enrollment.save(student_id)

    except Exception as error:
        print("Face enrollment save error:", error)

        try:
            cleanup_student_data(student_id)
        except Exception as cleanup_error:
            print("Student cleanup error:", cleanup_error)

        return jsonify({
            "success": False,
            "error": "Unable to save face enrollment."
        }), 500

    # -----------------------------------------------------
    # CREATE ADMIN-ASSIGNED STUDENT LOGIN
    # -----------------------------------------------------

    if role == "admin":

        created_user_id = None

        try:
            password_hash = generate_password_hash(
                account_password
            )

            created_user_id = create_student_account(
                account_username,
                password_hash
            )

            complete_student_account(
                created_user_id,
                student_id
            )

        except Exception as error:
            print("Student login account creation error:", error)

            try:
                cleanup_student_data(student_id)
            except Exception as cleanup_error:
                print("Student cleanup error:", cleanup_error)

            # Remove partially created account if necessary.
            if created_user_id is not None:
                from database.mysql_auth import delete_user_by_id

                try:
                    delete_user_by_id(created_user_id)
                except Exception as cleanup_error:
                    print("User cleanup error:", cleanup_error)

            return jsonify({
                "success": False,
                "error": "Unable to create student login account."
            }), 500

    # -----------------------------------------------------
    # LINK EXISTING STUDENT LOGIN
    # -----------------------------------------------------

    elif role == "student":

        try:
            complete_student_account(
                session["user_id"],
                student_id
            )

        except Exception as error:
            print("Student account linking error:", error)

            try:
                cleanup_student_data(student_id)
            except Exception as cleanup_error:
                print("Student cleanup error:", cleanup_error)

            return jsonify({
                "success": False,
                "error": "Unable to link student account."
            }), 500

        session["student_id"] = student_id
        session["profile_completed"] = True

    # -----------------------------------------------------
    # REMOVE ENROLLMENT SESSION
    # -----------------------------------------------------

    enrollment_manager.remove(session_id)

    # -----------------------------------------------------
    # SUCCESS
    # -----------------------------------------------------

    return jsonify({
        "success": True,
        "message": "Student registered successfully.",
        "student_id": student_id,
        "username": account_username,
        "redirect": url_for("auth.student_dashboard")
    })


# =========================================================
# STUDENT PROFILE
# =========================================================

@students_bp.route("/<student_id>")
@login_required
def student_profile(student_id):

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                student_id,
                name,
                department,
                course,
                year,
                email,
                phone,
                created_at
            FROM students
            WHERE student_id = %s
            LIMIT 1
        """, (student_id,))

        student = cursor.fetchone()

    except Exception as error:
        print("Student profile database error:", error)
        return "Unable to load student profile.", 500

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    if student is None:
        return "Student not found.", 404

    if session.get("role") == "student":

        if session.get("student_id") != student_id:
            return "Access denied.", 403

    return render_template(
        "student_profile.html",
        student=student
    )


# =========================================================
# DELETE STUDENT
# ADMIN ONLY
# =========================================================

@students_bp.route(
    "/<student_id>/delete",
    methods=["POST"]
)
@admin_required
def delete_student(student_id):

    student_id = student_id.strip()

    if not student_id:
        return redirect(url_for("students.student_list"))

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()
        cursor = connection.cursor()

        # Verify student exists.
        cursor.execute("""
            SELECT student_id
            FROM students
            WHERE student_id = %s
            LIMIT 1
        """, (student_id,))

        student = cursor.fetchone()

        if student is None:
            return redirect(url_for("students.student_list"))

        # Delete related records from the same TiDB database.
        cursor.execute("""
            DELETE FROM attendance
            WHERE student_id = %s
        """, (student_id,))

        cursor.execute("""
            DELETE FROM face_samples
            WHERE student_id = %s
        """, (student_id,))

        cursor.execute("""
            DELETE FROM students
            WHERE student_id = %s
        """, (student_id,))

        cursor.execute("""
            DELETE FROM users
            WHERE student_id = %s
              AND role = 'student'
        """, (student_id,))

        connection.commit()

        print(f"Student deleted successfully: {student_id}")

    except Exception as error:
        if connection:
            connection.rollback()

        print("Student deletion error:", error)

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

    return redirect(url_for("students.student_list"))

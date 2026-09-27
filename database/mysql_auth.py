import os

import mysql.connector

from dotenv import load_dotenv


load_dotenv()


# ============================================================
# MYSQL AUTHENTICATION DATABASE CONNECTION
# ============================================================

def get_auth_connection():

    return mysql.connector.connect(
        host=os.getenv(
            "MYSQL_HOST",
            "localhost"
        ),
        port=int(
            os.getenv(
                "MYSQL_PORT",
                "3306"
            )
        ),
        user=os.getenv(
            "MYSQL_USER",
            "root"
        ),
        password=os.getenv(
            "MYSQL_PASSWORD",
            ""
        ),
        database=os.getenv(
            "MYSQL_DATABASE",
            "attendance_login"
        )
    )


# ============================================================
# GET USER BY USERNAME
# ============================================================

def get_user_by_username(username):

    connection = get_auth_connection()
    cursor = connection.cursor(
        dictionary=True
    )

    try:

        cursor.execute(
            """
            SELECT
                id,
                username,
                password_hash,
                role,
                student_id,
                profile_completed,
                created_at
            FROM users
            WHERE username = %s
            LIMIT 1
            """,
            (username,)
        )

        return cursor.fetchone()

    finally:

        cursor.close()
        connection.close()


# ============================================================
# GET USER BY ID
# ============================================================

def get_user_by_id(user_id):

    connection = get_auth_connection()
    cursor = connection.cursor(
        dictionary=True
    )

    try:

        cursor.execute(
            """
            SELECT
                id,
                username,
                password_hash,
                role,
                student_id,
                profile_completed,
                created_at
            FROM users
            WHERE id = %s
            LIMIT 1
            """,
            (user_id,)
        )

        return cursor.fetchone()

    finally:

        cursor.close()
        connection.close()


# ============================================================
# CHECK USERNAME EXISTS
# ============================================================

def username_exists(username):

    connection = get_auth_connection()
    cursor = connection.cursor()

    try:

        cursor.execute(
            """
            SELECT id
            FROM users
            WHERE username = %s
            LIMIT 1
            """,
            (username,)
        )

        return cursor.fetchone() is not None

    finally:

        cursor.close()
        connection.close()


# ============================================================
# CREATE STUDENT ACCOUNT
# ============================================================

def create_student_account(
    username,
    password_hash
):

    connection = get_auth_connection()
    cursor = connection.cursor()

    try:

        cursor.execute(
            """
            INSERT INTO users
            (
                username,
                password_hash,
                role,
                student_id,
                profile_completed
            )
            VALUES
            (
                %s,
                %s,
                'student',
                NULL,
                FALSE
            )
            """,
            (
                username,
                password_hash
            )
        )

        connection.commit()

        return cursor.lastrowid

    except Exception:

        connection.rollback()

        raise

    finally:

        cursor.close()
        connection.close()


# ============================================================
# COMPLETE STUDENT ACCOUNT
# ============================================================

def complete_student_account(
    user_id,
    student_id
):

    connection = get_auth_connection()
    cursor = connection.cursor()

    try:

        cursor.execute(
            """
            UPDATE users
            SET
                student_id = %s,
                profile_completed = TRUE
            WHERE
                id = %s
                AND role = 'student'
            """,
            (
                student_id,
                user_id
            )
        )

        connection.commit()

    except Exception:

        connection.rollback()

        raise

    finally:

        cursor.close()
        connection.close()


# ============================================================
# DELETE USER BY ID
# ============================================================

def delete_user_by_id(user_id):

    connection = get_auth_connection()
    cursor = connection.cursor()

    try:

        cursor.execute(
            """
            DELETE FROM users
            WHERE id = %s
            """,
            (user_id,)
        )

        connection.commit()

    except Exception:

        connection.rollback()

        raise

    finally:

        cursor.close()
        connection.close()


# ============================================================
# DELETE STUDENT LOGIN ACCOUNT
# ============================================================
#
# IMPORTANT:
# This deletes ONLY accounts where:
#     role = 'student'
#
# Admin accounts cannot be deleted by this function.
#
# It is used when an admin removes a student from
# the Attendance ERP system.
# ============================================================

def delete_student_account(student_id):

    connection = get_auth_connection()
    cursor = connection.cursor()

    try:

        cursor.execute(
            """
            DELETE FROM users
            WHERE
                student_id = %s
                AND role = 'student'
            """,
            (student_id,)
        )

        connection.commit()

    except Exception:

        connection.rollback()

        raise

    finally:

        cursor.close()
        connection.close()


# ============================================================
# CREATE ADMIN ACCOUNT
# ============================================================

def create_admin_account(
    username,
    password_hash
):

    connection = get_auth_connection()
    cursor = connection.cursor()

    try:

        cursor.execute(
            """
            INSERT INTO users
            (
                username,
                password_hash,
                role,
                student_id,
                profile_completed
            )
            VALUES
            (
                %s,
                %s,
                'admin',
                NULL,
                TRUE
            )
            """,
            (
                username,
                password_hash
            )
        )

        connection.commit()

        return cursor.lastrowid

    except Exception:

        connection.rollback()

        raise

    finally:

        cursor.close()
        connection.close()
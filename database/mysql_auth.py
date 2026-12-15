
from database.db import get_db_connection


# ============================================================
# MYSQL AUTHENTICATION DATABASE CONNECTION
# ============================================================

def get_auth_connection():
    """
    Uses the central TiDB database connection.

    SSL verification, host, port, credentials and database
    configuration are managed by database/db.py.
    """
    return get_db_connection()


# ============================================================
# GET USER BY USERNAME
# ============================================================

def get_user_by_username(username):

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()

        cursor = connection.cursor(
            dictionary=True
        )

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
        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ============================================================
# GET USER BY ID
# ============================================================

def get_user_by_id(user_id):

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()

        cursor = connection.cursor(
            dictionary=True
        )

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
        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ============================================================
# CHECK USERNAME EXISTS
# ============================================================

def username_exists(username):

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()

        cursor = connection.cursor()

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
        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ============================================================
# CREATE STUDENT ACCOUNT
# ============================================================

def create_student_account(
    username,
    password_hash
):

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()

        cursor = connection.cursor()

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
        if connection:
            connection.rollback()

        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ============================================================
# COMPLETE STUDENT ACCOUNT
# ============================================================

def complete_student_account(
    user_id,
    student_id
):

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()

        cursor = connection.cursor()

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
        if connection:
            connection.rollback()

        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ============================================================
# DELETE USER BY ID
# ============================================================

def delete_user_by_id(user_id):

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            DELETE FROM users
            WHERE id = %s
            """,
            (user_id,)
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


# ============================================================
# DELETE STUDENT LOGIN ACCOUNT
# ============================================================
#
# Deletes ONLY accounts where role = 'student'.
# Admin accounts cannot be deleted by this function.
# ============================================================

def delete_student_account(student_id):

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()

        cursor = connection.cursor()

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
        if connection:
            connection.rollback()

        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ============================================================
# CREATE ADMIN ACCOUNT
# ============================================================

def create_admin_account(
    username,
    password_hash
):

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()

        cursor = connection.cursor()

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
        if connection:
            connection.rollback()

        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

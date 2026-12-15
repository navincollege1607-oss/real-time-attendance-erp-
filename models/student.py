
from database.db import get_db_connection


# =========================================================
# CREATE STUDENT
# =========================================================

def create_student(
    student_id,
    name,
    department,
    course,
    year,
    email,
    phone,
    face_image
):
    """
    Add a new student to the TiDB database.
    """

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO students (
                student_id,
                name,
                department,
                course,
                year,
                email,
                phone,
                face_image
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                student_id,
                name,
                department,
                course,
                year,
                email,
                phone,
                face_image
            )
        )

        connection.commit()

        return True

    except Exception as error:

        if connection:
            connection.rollback()

        print("Error creating student:", error)

        return False

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# =========================================================
# GET STUDENT BY ID
# =========================================================

def get_student_by_id(student_id):
    """
    Retrieve a student using their student ID.
    Returns a dictionary or None.
    """

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT *
            FROM students
            WHERE student_id = %s
            """,
            (student_id,)
        )

        student = cursor.fetchone()

        return student

    except Exception as error:

        print("Error retrieving student:", error)

        return None

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# =========================================================
# GET ALL STUDENTS
# =========================================================

def get_all_students():
    """
    Retrieve all registered students.
    Returns a list of dictionaries.
    """

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT *
            FROM students
            ORDER BY created_at DESC
            """
        )

        students = cursor.fetchall()

        return students

    except Exception as error:

        print("Error retrieving students:", error)

        return []

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

from database.database import get_db_connection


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
    Add a new student to the database.
    """

    connection = get_db_connection()

    try:
        connection.execute(
            """
            INSERT INTO students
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
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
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
        print("❌ Error creating student:", error)
        return False

    finally:
        connection.close()


def get_student_by_id(student_id):
    """
    Get a student using their student ID.
    """

    connection = get_db_connection()

    student = connection.execute(
        """
        SELECT *
        FROM students
        WHERE student_id = ?
        """,
        (student_id,)
    ).fetchone()

    connection.close()

    return student


def get_all_students():
    """
    Get all registered students.
    """

    connection = get_db_connection()

    students = connection.execute(
        """
        SELECT *
        FROM students
        ORDER BY created_at DESC
        """
    ).fetchall()

    connection.close()

    return students
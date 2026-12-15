
import numpy as np

from database.mysql_auth import get_auth_connection


# =========================================================
# INITIALIZE FACE SAMPLES TABLE
# =========================================================

def initialize_face_samples_table():
    """
    TiDB table is created during database setup.
    This function verifies that the table is accessible.
    """

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT COUNT(*)
            FROM face_samples
        """)

        cursor.fetchone()

        print("Face samples table ready in TiDB.")

    except Exception as error:
        print("Face samples initialization error:", error)
        raise

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


# =========================================================
# DELETE STUDENT FACE SAMPLES
# =========================================================

def delete_student_samples(student_id):

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()
        cursor = connection.cursor()

        cursor.execute("""
            DELETE FROM face_samples
            WHERE student_id = %s
        """, (student_id,))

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
# SAVE FACE SAMPLE
# =========================================================

def save_face_sample(student_id, embedding, sample_type):

    connection = None
    cursor = None

    try:
        embedding = np.asarray(
            embedding,
            dtype=np.float32
        ).flatten()

        connection = get_auth_connection()
        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO face_samples
            (student_id, embedding, sample_type)
            VALUES (%s, %s, %s)
        """, (
            student_id,
            embedding.tobytes(),
            sample_type
        ))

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
# GET STUDENT FACE SAMPLES
# =========================================================

def get_face_samples(student_id):

    connection = None
    cursor = None

    try:
        connection = get_auth_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT embedding, sample_type
            FROM face_samples
            WHERE student_id = %s
            ORDER BY id
        """, (student_id,))

        rows = cursor.fetchall()

        samples = []

        for embedding_bytes, sample_type in rows:

            embedding = np.frombuffer(
                bytes(embedding_bytes),
                dtype=np.float32
            ).reshape(1, -1)

            samples.append({
                "embedding": embedding,
                "sample_type": sample_type
            })

        return samples

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()

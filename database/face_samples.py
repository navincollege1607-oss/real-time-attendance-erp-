import sqlite3
import numpy as np

DATABASE_PATH = "database/attendance.db"


def initialize_face_samples_table():
    connection = sqlite3.connect(DATABASE_PATH)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS face_samples (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            embedding BLOB NOT NULL,
            sample_type TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(student_id)
        )
    """)

    connection.commit()
    connection.close()

    print("✅ Face samples table ready.")


def delete_student_samples(student_id):
    connection = sqlite3.connect(DATABASE_PATH)

    connection.execute(
        "DELETE FROM face_samples WHERE student_id = ?",
        (student_id,)
    )

    connection.commit()
    connection.close()


def save_face_sample(student_id, embedding, sample_type):
    connection = sqlite3.connect(DATABASE_PATH)

    embedding = np.asarray(
        embedding,
        dtype=np.float32
    ).flatten()

    connection.execute(
        """
        INSERT INTO face_samples
        (student_id, embedding, sample_type)
        VALUES (?, ?, ?)
        """,
        (
            student_id,
            embedding.tobytes(),
            sample_type
        )
    )

    connection.commit()
    connection.close()


def get_face_samples(student_id):
    connection = sqlite3.connect(DATABASE_PATH)

    rows = connection.execute(
        """
        SELECT embedding, sample_type
        FROM face_samples
        WHERE student_id = ?
        ORDER BY id
        """,
        (student_id,)
    ).fetchall()

    connection.close()

    samples = []

    for embedding_bytes, sample_type in rows:
        embedding = np.frombuffer(
            embedding_bytes,
            dtype=np.float32
        ).reshape(1, -1)

        samples.append({
            "embedding": embedding,
            "sample_type": sample_type
        })

    return samples
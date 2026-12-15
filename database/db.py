
import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATABASE_PATH = os.path.join(BASE_DIR, "database", "attendance.db")


def get_db_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    os.makedirs(os.path.dirname(DATABASE_PATH), exist_ok=True)

    connection = get_db_connection()

    try:
        cursor = connection.cursor()

        # Students table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                department TEXT,
                course TEXT,
                year TEXT,
                email TEXT,
                phone TEXT,
                face_image TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Attendance table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                status TEXT DEFAULT 'Present',
                FOREIGN KEY (student_id)
                    REFERENCES students(student_id)
            )
        """)

        # Safely add session to existing attendance tables
        columns = [
            row["name"]
            for row in cursor.execute(
                "PRAGMA table_info(attendance)"
            ).fetchall()
        ]

        if "session" not in columns:
            cursor.execute("""
                ALTER TABLE attendance
                ADD COLUMN session TEXT DEFAULT 'General'
            """)

        # Face samples table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS face_samples (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                embedding BLOB NOT NULL,
                sample_type TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (student_id)
                    REFERENCES students(student_id)
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_attendance_student_date
            ON attendance(student_id, date)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_face_samples_student
            ON face_samples(student_id)
        """)

        connection.commit()
        print("SQLite database initialized successfully.")

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    initialize_database()

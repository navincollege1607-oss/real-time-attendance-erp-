import sqlite3
from datetime import datetime, timedelta


DATABASE_PATH = "database/attendance.db"

# Attendance is allowed for 5 minutes after the lecture starts.
ATTENDANCE_WINDOW_MINUTES = 5


class AttendanceManager:

    def __init__(self, database_path=DATABASE_PATH):
        self.database_path = database_path
        self.create_attendance_table()

    def get_connection(self):
        return sqlite3.connect(self.database_path)

    def create_attendance_table(self):
        """
        Make sure the attendance table exists.
        """

        connection = self.get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                status TEXT NOT NULL,
                session TEXT
            )
        """)

        connection.commit()
        connection.close()

    def is_attendance_open(self, lecture_start_time):
        """
        Check whether attendance is currently within
        the allowed 5-minute window.

        lecture_start_time:
            datetime object representing lecture start time.

        Returns:
            True  -> attendance allowed
            False -> attendance closed
        """

        now = datetime.now()

        window_end = (
            lecture_start_time
            + timedelta(minutes=ATTENDANCE_WINDOW_MINUTES)
        )

        return lecture_start_time <= now <= window_end

    def mark_present(
        self,
        student_id,
        session=None,
        lecture_start_time=None
    ):
        """
        Mark a student present.

        Attendance is allowed only during the
        first 5 minutes of the lecture.

        Duplicate attendance is prevented.
        """

        now = datetime.now()

        date = now.strftime("%Y-%m-%d")
        time = now.strftime("%H:%M:%S")

        # -----------------------------------------
        # Check attendance window
        # -----------------------------------------

        if lecture_start_time is not None:

            if not self.is_attendance_open(
                lecture_start_time
            ):

                return {
                    "success": False,
                    "message": "Attendance window is closed",
                    "student_id": student_id,
                    "date": date,
                    "time": time
                }

        # -----------------------------------------
        # Connect to database
        # -----------------------------------------

        connection = self.get_connection()
        cursor = connection.cursor()

        # -----------------------------------------
        # Check duplicate attendance
        # -----------------------------------------

        cursor.execute("""
            SELECT id
            FROM attendance
            WHERE student_id = ?
            AND date = ?
            AND (
                session = ?
                OR (session IS NULL AND ? IS NULL)
            )
        """, (
            student_id,
            date,
            session,
            session
        ))

        existing = cursor.fetchone()

        if existing:

            connection.close()

            return {
                "success": False,
                "message": "Attendance already marked",
                "student_id": student_id,
                "date": date,
                "time": time
            }

        # -----------------------------------------
        # Insert attendance
        # -----------------------------------------

        cursor.execute("""
            INSERT INTO attendance
            (
                student_id,
                date,
                time,
                status,
                session
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            student_id,
            date,
            time,
            "Present",
            session
        ))

        connection.commit()
        connection.close()

        return {
            "success": True,
            "message": "Attendance marked successfully",
            "student_id": student_id,
            "date": date,
            "time": time
        }

    def get_today_attendance(self):

        """
        Return today's attendance records.
        """

        today = datetime.now().strftime(
            "%Y-%m-%d"
        )

        connection = self.get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                attendance.id,
                attendance.student_id,
                students.name,
                attendance.date,
                attendance.time,
                attendance.status,
                attendance.session
            FROM attendance
            LEFT JOIN students
            ON attendance.student_id =
               students.student_id
            WHERE attendance.date = ?
            ORDER BY attendance.time
        """, (today,))

        records = cursor.fetchall()

        connection.close()

        return records
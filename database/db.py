
import os
import mysql.connector
import certifi

from dotenv import load_dotenv


# ==========================================
# LOAD ENVIRONMENT VARIABLES
# ==========================================

BASE_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

ENV_PATH = os.path.join(BASE_DIR, ".env")

load_dotenv(ENV_PATH)


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_db_connection():
    """
    Establish a secure SSL connection to TiDB Cloud.
    """

    config = {
        "host": os.getenv("MYSQL_HOST"),
        "port": int(os.getenv("MYSQL_PORT", "4000")),
        "user": os.getenv("MYSQL_USER"),
        "password": os.getenv("MYSQL_PASSWORD"),
        "database": os.getenv(
            "MYSQL_DATABASE",
            "attendance_login"
        ),
        "autocommit": False,
        "connection_timeout": 15,

        # SSL security - verification remains enabled
        "ssl_verify_cert": True,
        "ssl_verify_identity": True
    }

    # Validate required configuration
    required = [
        "host",
        "user",
        "password",
        "database"
    ]

    missing = [
        key for key in required
        if not config.get(key)
    ]

    if missing:
        raise ValueError(
            "Missing MySQL configuration: "
            + ", ".join(missing)
        )

    # ------------------------------------------
    # SSL CA CERTIFICATE
    # ------------------------------------------

    ssl_ca = os.getenv("MYSQL_SSL_CA")

    if ssl_ca:

        if not os.path.isabs(ssl_ca):
            ssl_ca = os.path.join(BASE_DIR, ssl_ca)

        if not os.path.isfile(ssl_ca):
            raise FileNotFoundError(
                f"CA certificate not found: {ssl_ca}"
            )

    else:
        # Use certifi's trusted CA bundle
        ssl_ca = certifi.where()

    config["ssl_ca"] = ssl_ca

    return mysql.connector.connect(**config)


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def initialize_database():
    """
    Initialize the ERP database in TiDB Cloud.

    Existing tables and records are preserved.
    Missing columns and indexes are added safely.
    """

    connection = None
    cursor = None

    try:

        connection = get_db_connection()
        cursor = connection.cursor()

        # ----------------------------------
        # STUDENTS TABLE
        # ----------------------------------

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INT AUTO_INCREMENT PRIMARY KEY,
                student_id VARCHAR(100) NOT NULL UNIQUE,
                name VARCHAR(255) NOT NULL,
                department VARCHAR(255),
                course VARCHAR(255),
                year VARCHAR(50),
                email VARCHAR(255),
                phone VARCHAR(50),
                face_image TEXT,
                face_embedding BLOB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB
        """)

        # ----------------------------------
        # ATTENDANCE TABLE
        # ----------------------------------

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS attendance (
                id INT AUTO_INCREMENT PRIMARY KEY,
                student_id VARCHAR(100) NOT NULL,
                date VARCHAR(50) NOT NULL,
                time VARCHAR(50) NOT NULL,
                status VARCHAR(50) DEFAULT 'Present',
                session VARCHAR(100) DEFAULT 'General',

                FOREIGN KEY (student_id)
                    REFERENCES students(student_id)
            ) ENGINE=InnoDB
        """)

        # ----------------------------------
        # FACE SAMPLES TABLE
        # ----------------------------------

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS face_samples (
                id INT AUTO_INCREMENT PRIMARY KEY,
                student_id VARCHAR(100) NOT NULL,
                embedding BLOB NOT NULL,
                sample_type VARCHAR(100),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (student_id)
                    REFERENCES students(student_id)
            ) ENGINE=InnoDB
        """)

        # ----------------------------------
        # CHECK EXISTING COLUMNS
        # ----------------------------------

        def column_exists(table_name, column_name):

            cursor.execute("""
                SELECT COUNT(*)
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_SCHEMA = DATABASE()
                AND TABLE_NAME = %s
                AND COLUMN_NAME = %s
            """, (table_name, column_name))

            return cursor.fetchone()[0] > 0

        # Add face_embedding if missing
        if not column_exists("students", "face_embedding"):

            cursor.execute("""
                ALTER TABLE students
                ADD COLUMN face_embedding BLOB NULL
            """)

        # Add session if missing
        if not column_exists("attendance", "session"):

            cursor.execute("""
                ALTER TABLE attendance
                ADD COLUMN session VARCHAR(100)
                DEFAULT 'General'
            """)

        # ----------------------------------
        # CHECK EXISTING INDEXES
        # ----------------------------------

        def index_exists(table_name, index_name):

            cursor.execute("""
                SELECT COUNT(*)
                FROM INFORMATION_SCHEMA.STATISTICS
                WHERE TABLE_SCHEMA = DATABASE()
                AND TABLE_NAME = %s
                AND INDEX_NAME = %s
            """, (table_name, index_name))

            return cursor.fetchone()[0] > 0

        # Attendance index
        if not index_exists(
            "attendance",
            "idx_attendance_student_date"
        ):

            cursor.execute("""
                CREATE INDEX idx_attendance_student_date
                ON attendance(student_id, date)
            """)

        # Face samples index
        if not index_exists(
            "face_samples",
            "idx_face_samples_student"
        ):

            cursor.execute("""
                CREATE INDEX idx_face_samples_student
                ON face_samples(student_id)
            """)

        # ----------------------------------
        # COMMIT CHANGES
        # ----------------------------------

        connection.commit()

        print(
            "TiDB Cloud database initialized successfully."
        )

    except Exception as error:

        if connection:
            connection.rollback()

        print("Database initialization failed:", error)

        raise

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()


# ==========================================
# DIRECT EXECUTION
# ==========================================

if __name__ == "__main__":

    initialize_database()

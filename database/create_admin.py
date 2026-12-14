
import os
import mysql.connector
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

load_dotenv()

print()
print("==========================================")
print("          CREATE ADMIN ACCOUNT")
print("==========================================")
print()

username = input("Admin username: ").strip()
admin_password = input("Admin login password: ")

if not username:
    print("Username cannot be empty.")
    exit()

if not admin_password:
    print("Admin password cannot be empty.")
    exit()

try:
    connection = mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD"),
        database=os.getenv("MYSQL_DATABASE", "attendance_login")
    )

    cursor = connection.cursor()

    password_hash = generate_password_hash(admin_password)

    cursor.execute("""
        INSERT INTO users
        (username, password_hash, role, student_id, profile_completed)
        VALUES (%s, %s, 'admin', NULL, TRUE)
    """, (username, password_hash))

    connection.commit()

    print("\nAdmin account created successfully.")
    print("Username:", username)
    print("Role: admin")

except mysql.connector.Error as error:
    print("\nMySQL Error:", error)

finally:
    if 'cursor' in locals():
        cursor.close()

    if 'connection' in locals() and connection.is_connected():
        connection.close()

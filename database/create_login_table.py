import mysql.connector

print()
print("==========================================")
print("     CREATE MYSQL LOGIN TABLE")
print("==========================================")
print()

password = input("MySQL password: ")

connection = mysql.connector.connect(
    host="localhost",
    port=3306,
    user="root",
    password=password,
    database="attendance_login"
)

cursor = connection.cursor()

cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(100) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL,
        role ENUM('admin', 'student') NOT NULL,
        student_id VARCHAR(100) NULL UNIQUE,
        profile_completed BOOLEAN NOT NULL DEFAULT FALSE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
""")

connection.commit()

print()
print("Users table created successfully.")
print()

cursor.close()
connection.close()
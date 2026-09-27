import mysql.connector
from werkzeug.security import generate_password_hash

print()
print("==========================================")
print("          CREATE ADMIN ACCOUNT")
print("==========================================")
print()

mysql_password = input("MySQL root password: ")

username = input("Admin username: ").strip()
admin_password = input("Admin login password: ")

if not username:
    print("❌ Username cannot be empty.")
    exit()

if not admin_password:
    print("❌ Admin password cannot be empty.")
    exit()

connection = mysql.connector.connect(
    host="localhost",
    port=3306,
    user="root",
    password=mysql_password,
    database="attendance_login"
)

cursor = connection.cursor()

password_hash = generate_password_hash(admin_password)

cursor.execute("""
    INSERT INTO users
    (username, password_hash, role, student_id, profile_completed)
    VALUES (%s, %s, 'admin', NULL, TRUE)
""", (
    username,
    password_hash
))

connection.commit()

print()
print("==========================================")
print("Admin account created successfully.")
print("Username:", username)
print("Role: admin")
print("==========================================")
print()

cursor.close()
connection.close()
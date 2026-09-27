import os
import mysql.connector
from dotenv import load_dotenv

load_dotenv()

print()
print("==========================================")
print("     MYSQL LOGIN CONNECTION TEST")
print("==========================================")
print()

try:
    connection = mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD"),
        database=os.getenv("MYSQL_DATABASE", "attendance_login")
    )

    cursor = connection.cursor()

    cursor.execute("SELECT COUNT(*) FROM users")
    user_count = cursor.fetchone()[0]

    print("MySQL authentication database connection OK")
    print("Users table is accessible")
    print("User accounts:", user_count)

    cursor.close()
    connection.close()

except Exception as error:
    print()
    print("MYSQL CONNECTION ERROR")
    print(error)
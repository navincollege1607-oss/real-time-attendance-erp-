import sqlite3

DB_PATH = "database/attendance.db"

connection = sqlite3.connect(DB_PATH)

cursor = connection.cursor()

cursor.execute(
    "SELECT name FROM sqlite_master WHERE type='table'"
)

tables = cursor.fetchall()

print("Tables in attendance.db:")

for table in tables:
    print(table[0])

connection.close()
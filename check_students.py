import sqlite3

connection = sqlite3.connect(
    "database/attendance.db"
)

cursor = connection.cursor()

cursor.execute("""
    SELECT
        student_id,
        name,
        face_image,
        face_embedding
    FROM students
""")

students = cursor.fetchall()

print()
print("======================================")
print("        REGISTERED STUDENTS")
print("======================================")

for student_id, name, face_image, embedding in students:

    if embedding is not None:
        embedding_status = "YES"
    else:
        embedding_status = "NO"

    print(
        f"ID: {student_id}"
    )

    print(
        f"Name: {name}"
    )

    print(
        f"Image: {face_image}"
    )

    print(
        f"Face embedding: {embedding_status}"
    )

    print("--------------------------------------")

connection.close()
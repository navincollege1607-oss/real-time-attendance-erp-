import sqlite3
import numpy as np

DATABASE_PATH = "database/attendance.db"


def load_embedding(data):

    if data is None:
        return None

    embedding = np.frombuffer(
        data,
        dtype=np.float32
    )

    if embedding.size == 0:
        return None

    return embedding.reshape(1, -1)


def cosine_similarity(a, b):

    a = a.flatten()
    b = b.flatten()

    denominator = (
        np.linalg.norm(a)
        * np.linalg.norm(b)
    )

    if denominator == 0:
        return 0.0

    return float(
        np.dot(a, b) / denominator
    )


connection = sqlite3.connect(
    DATABASE_PATH
)

cursor = connection.cursor()

rows = cursor.execute("""
    SELECT
        student_id,
        name,
        face_image,
        face_embedding
    FROM students
    WHERE face_embedding IS NOT NULL
""").fetchall()

connection.close()


print()
print("======================================")
print("       STORED FACE EMBEDDING TEST")
print("======================================")
print()

if len(rows) == 0:

    print("❌ No face embeddings found.")

    exit()


for student_id, name, image, embedding in rows:

    feature = load_embedding(
        embedding
    )

    print(
        f"Student : {student_id}"
    )

    print(
        f"Name    : {name}"
    )

    print(
        f"Image   : {image}"
    )

    if feature is None:

        print(
            "Embedding: ❌ INVALID"
        )

    else:

        print(
            "Embedding: ✅ VALID"
        )

        print(
            "Shape:",
            feature.shape
        )

        print(
            "Norm:",
            np.linalg.norm(feature)
        )

    print("--------------------------------------")


# ==================================================
# COMPARE EVERY STUDENT WITH EVERY OTHER STUDENT
# ==================================================

print()
print("======================================")
print("       STUDENT-TO-STUDENT TEST")
print("======================================")
print()


features = []

for student_id, name, image, embedding in rows:

    feature = load_embedding(
        embedding
    )

    if feature is not None:

        features.append(
            (
                student_id,
                name,
                feature
            )
        )


for i in range(len(features)):

    id1, name1, feature1 = features[i]

    for j in range(i + 1, len(features)):

        id2, name2, feature2 = features[j]

        score = cosine_similarity(
            feature1,
            feature2
        )

        print(
            f"{name1} ({id1})"
        )

        print(
            f"vs"
        )

        print(
            f"{name2} ({id2})"
        )

        print(
            f"Cosine similarity: {score:.4f}"
        )

        print("--------------------------------------")


print()
print("TEST COMPLETE")
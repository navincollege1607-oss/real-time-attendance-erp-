import cv2
import sqlite3
import numpy as np

from recognition.face_detector import FaceDetector
from recognition.face_recognizer import FaceRecognizer


DATABASE_PATH = "database/attendance.db"


def load_registered_students():
    """
    Load student face embeddings from SQLite.
    """

    connection = sqlite3.connect(DATABASE_PATH)
    cursor = connection.cursor()

    cursor.execute("""
        SELECT student_id, name, face_embedding
        FROM students
        WHERE face_embedding IS NOT NULL
    """)

    students = cursor.fetchall()

    connection.close()

    return students


def convert_embedding(value):
    """
    Convert SQLite stored embedding into NumPy array.
    """

    if value is None:
        return None

    if isinstance(value, bytes):
        return np.frombuffer(
            value,
            dtype=np.float32
        ).reshape(1, -1)

    return None


print("Loading face detection...")
detector = FaceDetector()

print("Loading face recognition...")
recognizer = FaceRecognizer()

students = load_registered_students()

print(f"Registered students with embeddings: {len(students)}")

if len(students) == 0:
    print("⚠️ No face embeddings found in database.")
    print("We need to generate STU001's embedding first.")
    exit()


camera = cv2.VideoCapture(0)

if not camera.isOpened():
    print("❌ Camera could not be opened.")
    exit()


print("✅ Face recognition started.")
print("Press Q to quit.")


while True:

    success, frame = camera.read()

    if not success:
        print("❌ Could not read camera frame.")
        break

    frame = cv2.flip(frame, 1)

    faces = detector.detect_faces(frame)

    for face in faces:

        x, y, w, h = face

        face_image = recognizer.align_face(
            frame,
            face
        )

        feature = recognizer.get_feature(
            face_image
        )

        best_student = None
        best_score = 0.0

        if feature is not None:

            for student_id, name, embedding_data in students:

                registered_feature = convert_embedding(
                    embedding_data
                )

                if registered_feature is None:
                    continue

                score = recognizer.compare(
                    feature,
                    registered_feature
                )

                if score > best_score:

                    best_score = score

                    best_student = (
                        student_id,
                        name
                    )


        # Recognition threshold
        if best_student is not None and best_score >= 0.363:

            student_id, name = best_student

            label = f"{name} ({student_id})"

        else:

            label = "Unknown"


        cv2.rectangle(
            frame,
            (x, y),
            (x + w, y + h),
            (0, 255, 0),
            2
        )

        cv2.putText(
            frame,
            label,
            (x, max(30, y - 10)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 0),
            2
        )

        cv2.putText(
            frame,
            f"Score: {best_score:.3f}",
            (x, y + h + 25),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2
        )


    cv2.imshow(
        "Attendance ERP - Face Recognition",
        frame
    )


    if cv2.waitKey(1) & 0xFF == ord("q"):
        break


camera.release()
detector.close()
cv2.destroyAllWindows()
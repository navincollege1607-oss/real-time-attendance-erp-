import cv2
import sqlite3
import numpy as np

from recognition.face_detector import FaceDetector
from recognition.face_recognizer import FaceRecognizer


DATABASE_PATH = "database/attendance.db"


# ============================================================
# LOAD REGISTERED STUDENTS
# ============================================================

def load_students():

    connection = sqlite3.connect(
        DATABASE_PATH
    )

    cursor = connection.cursor()

    rows = cursor.execute("""
        SELECT
            student_id,
            name,
            face_embedding
        FROM students
        WHERE face_embedding IS NOT NULL
    """).fetchall()

    connection.close()

    students = []

    for student_id, name, data in rows:

        try:

            embedding = np.frombuffer(
                data,
                dtype=np.float32
            )

            embedding = embedding.reshape(
                1,
                -1
            )

            students.append(
                (
                    student_id,
                    name,
                    embedding
                )
            )

        except Exception as error:

            print(
                f"❌ Could not load embedding "
                f"for {student_id}: {error}"
            )

    return students


# ============================================================
# START
# ============================================================

print()
print("==============================================")
print("          CLEAN FACE RECOGNITION TEST")
print("==============================================")
print()


students = load_students()


print(
    f"Registered students: {len(students)}"
)

for student_id, name, embedding in students:

    print(
        f"  {student_id} - {name} "
        f"{embedding.shape}"
    )


if len(students) == 0:

    print()
    print("❌ No students with embeddings found.")
    exit()


# ============================================================
# LOAD MODELS
# ============================================================

print()
print("Loading face detector...")

detector = FaceDetector()

print("Loading SFace recognizer...")

recognizer = FaceRecognizer()


# ============================================================
# CAMERA
# ============================================================

camera = cv2.VideoCapture(0)


if not camera.isOpened():

    print("❌ Camera could not be opened.")

    detector.close()

    exit()


print()
print("==============================================")
print("CAMERA STARTED")
print("==============================================")
print()
print("Stand in front of the camera.")
print("Press Q to quit.")
print()


# ============================================================
# MAIN LOOP
# ============================================================

while True:

    success, frame = camera.read()

    if not success:
        continue


    # Mirror camera
    frame = cv2.flip(
        frame,
        1
    )


    # --------------------------------------------------------
    # Detect
    # --------------------------------------------------------

    faces = detector.detect_faces(
        frame
    )


    # --------------------------------------------------------
    # Process each face
    # --------------------------------------------------------

    for face in faces:

        x, y, w, h = face["box"]


        # ----------------------------------------------------
        # Draw face box
        # ----------------------------------------------------

        cv2.rectangle(
            frame,
            (x, y),
            (x + w, y + h),
            (255, 255, 255),
            2
        )


        # ----------------------------------------------------
        # Crop / prepare face
        # ----------------------------------------------------

        face_image = recognizer.align_face(
            frame,
            face
        )


        feature = recognizer.get_feature(
            face_image
        )


        if feature is None:

            cv2.putText(
                frame,
                "FEATURE ERROR",
                (x, y - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2
            )

            continue


        # ====================================================
        # COMPARE WITH EVERY STUDENT
        # ====================================================

        results = []


        for (
            student_id,
            name,
            registered_embedding
        ) in students:

            score = recognizer.compare(
                feature,
                registered_embedding
            )


            results.append(
                (
                    score,
                    student_id,
                    name
                )
            )


        # ----------------------------------------------------
        # Sort highest → lowest
        # ----------------------------------------------------

        results.sort(
            key=lambda item: item[0],
            reverse=True
        )


        # ----------------------------------------------------
        # Display ALL scores
        # ----------------------------------------------------

        text_y = 30


        for score, student_id, name in results:

            text = (
                f"{student_id} "
                f"{name}: "
                f"{score:.4f}"
            )

            cv2.putText(
                frame,
                text,
                (20, text_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (255, 255, 255),
                2
            )

            text_y += 25


        # ====================================================
        # BEST MATCH
        # ====================================================

        if len(results) > 0:

            best_score = results[0][0]

            best_id = results[0][1]

            best_name = results[0][2]


            # ------------------------------------------------
            # Display best match
            # ------------------------------------------------

            cv2.putText(
                frame,
                f"BEST: {best_name}",
                (20, text_y + 20),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.70,
                (255, 255, 255),
                2
            )


            cv2.putText(
                frame,
                f"SCORE: {best_score:.4f}",
                (20, text_y + 50),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.55,
                (255, 255, 255),
                2
            )


    # ========================================================
    # SHOW
    # ========================================================

    cv2.imshow(
        "Clean Face Recognition Test",
        frame
    )


    # ========================================================
    # QUIT
    # ========================================================

    if (
        cv2.waitKey(1) & 0xFF
        == ord("q")
    ):

        break


# ============================================================
# CLEANUP
# ============================================================

camera.release()

cv2.destroyAllWindows()

detector.close()


print()
print("==============================================")
print("RECOGNITION TEST COMPLETE")
print("==============================================")
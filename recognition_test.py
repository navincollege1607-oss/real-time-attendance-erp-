import cv2
import sqlite3
import numpy as np

from recognition.face_detector import FaceDetector
from recognition.face_recognizer import FaceRecognizer


DATABASE_PATH = "database/attendance.db"

# Recognition settings
THRESHOLD = 0.55
STABLE_MATCHES_REQUIRED = 5


# ============================================================
# LOAD STUDENTS + ALL FACE SAMPLES
# ============================================================

def load_students():

    connection = sqlite3.connect(DATABASE_PATH)

    cursor = connection.cursor()

    students_rows = cursor.execute(
        """
        SELECT student_id, name
        FROM students
        """
    ).fetchall()

    students = []

    for student_id, name in students_rows:

        sample_rows = cursor.execute(
            """
            SELECT embedding, sample_type
            FROM face_samples
            WHERE student_id = ?
            ORDER BY id
            """,
            (student_id,)
        ).fetchall()

        samples = []

        for embedding_bytes, sample_type in sample_rows:

            embedding = np.frombuffer(
                embedding_bytes,
                dtype=np.float32
            )

            if embedding.size == 0:
                continue

            embedding = embedding.reshape(1, -1)

            samples.append(
                {
                    "embedding": embedding,
                    "sample_type": sample_type
                }
            )

        if len(samples) > 0:

            students.append(
                {
                    "student_id": student_id,
                    "name": name,
                    "samples": samples
                }
            )

    connection.close()

    return students


# ============================================================
# FIND BEST MATCH FOR ONE STUDENT
# ============================================================

def get_student_score(
    recognizer,
    live_feature,
    samples
):

    scores = []

    for sample in samples:

        score = recognizer.compare(
            live_feature,
            sample["embedding"]
        )

        scores.append(score)

    if not scores:
        return 0.0, None

    # Highest similarity = best matching enrollment angle
    best_index = int(
        np.argmax(scores)
    )

    best_score = float(
        scores[best_index]
    )

    best_type = samples[
        best_index
    ]["sample_type"]

    return best_score, best_type


# ============================================================
# START
# ============================================================

print()
print("==========================================")
print("       FACE RECOGNITION TEST")
print("==========================================")
print()

print("Loading detector...")

detector = FaceDetector()

print("✅ Detector ready.")

print("Loading recognizer...")

recognizer = FaceRecognizer()

print("✅ Recognizer ready.")

print()
print("Loading face samples...")

students = load_students()

print(
    f"✅ Loaded {len(students)} students."
)

for student in students:

    print(
        f"   {student['student_id']} - "
        f"{student['name']} - "
        f"{len(student['samples'])} samples"
    )


if len(students) == 0:

    print()
    print("❌ No face samples found.")
    print("Run the enrollment scanner first.")

    detector.close()

    exit()


# ============================================================
# CAMERA
# ============================================================

camera = cv2.VideoCapture(0)

if not camera.isOpened():

    print("❌ Camera could not be opened.")

    detector.close()

    exit()


print()
print("==========================================")
print("Camera opened.")
print("Look at the camera.")
print("Move your head naturally.")
print("Press Q to quit.")
print("==========================================")
print()


# ============================================================
# RECOGNITION STABILITY
# ============================================================

last_id = None
stable_count = 0

last_printed_id = None


# ============================================================
# MAIN LOOP
# ============================================================

while True:

    success, frame = camera.read()

    if not success:
        continue

    frame = cv2.flip(
        frame,
        1
    )

    # --------------------------------------------------------
    # DETECT FACE
    # --------------------------------------------------------

    faces = detector.detect_faces(
        frame
    )

    if len(faces) == 0:

        cv2.putText(
            frame,
            "NO FACE",
            (30, 50),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 0, 255),
            2
        )

        last_id = None
        stable_count = 0

    else:

        cv2.putText(
            frame,
            f"FACE DETECTED: {len(faces)}",
            (30, 50),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 255, 0),
            2
        )


    # --------------------------------------------------------
    # PROCESS EACH FACE
    # --------------------------------------------------------

    for face in faces:

        face_image = recognizer.align_face(
            frame,
            face
        )

        if face_image is None:
            continue

        live_feature = recognizer.get_feature(
            face_image
        )

        if live_feature is None:
            continue


        # ----------------------------------------------------
        # COMPARE AGAINST ALL STUDENTS
        # ----------------------------------------------------

        results = []

        for student in students:

            score, sample_type = get_student_score(
                recognizer,
                live_feature,
                student["samples"]
            )

            results.append(
                (
                    score,
                    student["student_id"],
                    student["name"],
                    sample_type
                )
            )


        # Highest score first
        results.sort(
            key=lambda item: item[0],
            reverse=True
        )


        # ----------------------------------------------------
        # BEST MATCH
        # ----------------------------------------------------

        if len(results) > 0:

            best_score = results[0][0]
            best_id = results[0][1]
            best_name = results[0][2]
            best_sample = results[0][3]


            # ------------------------------------------------
            # UNKNOWN
            # ------------------------------------------------

            if best_score < THRESHOLD:

                result_text = (
                    f"UNKNOWN "
                    f"({best_score:.3f})"
                )

                last_id = None
                stable_count = 0

                result_color = (
                    0,
                    0,
                    255
                )


            # ------------------------------------------------
            # MATCH
            # ------------------------------------------------

            else:

                result_text = (
                    f"MATCH: {best_name} "
                    f"({best_score:.3f})"
                )

                result_color = (
                    0,
                    255,
                    0
                )


                # --------------------------------------------
                # STABILITY CHECK
                # --------------------------------------------

                if best_id == last_id:

                    stable_count += 1

                else:

                    last_id = best_id
                    stable_count = 1


                # --------------------------------------------
                # TERMINAL OUTPUT
                # --------------------------------------------

                if (
                    stable_count >= STABLE_MATCHES_REQUIRED
                    and last_printed_id != best_id
                ):

                    print()
                    print("------------------------------------------")
                    print(
                        f"Student : {best_name}"
                    )
                    print(
                        f"ID      : {best_id}"
                    )
                    print(
                        f"Score   : {best_score:.4f}"
                    )
                    print(
                        f"Sample  : {best_sample}"
                    )
                    print(
                        "Result  : FACE RECOGNIZED"
                    )
                    print("------------------------------------------")

                    last_printed_id = best_id


            # ------------------------------------------------
            # DISPLAY RESULT
            # ------------------------------------------------

            cv2.putText(
                frame,
                result_text,
                (30, 100),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                result_color,
                2
            )


            # ------------------------------------------------
            # DISPLAY STABILITY
            # ------------------------------------------------

            if best_score >= THRESHOLD:

                stability_text = (
                    f"Stable: "
                    f"{stable_count}/"
                    f"{STABLE_MATCHES_REQUIRED}"
                )

                cv2.putText(
                    frame,
                    stability_text,
                    (30, 135),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (255, 255, 255),
                    2
                )


            # ------------------------------------------------
            # DISPLAY SAMPLE MATCH
            # ------------------------------------------------

            if best_sample is not None:

                sample_text = (
                    f"Best sample: {best_sample}"
                )

                cv2.putText(
                    frame,
                    sample_text,
                    (30, 170),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (255, 255, 255),
                    2
                )


            # ------------------------------------------------
            # DISPLAY ALL STUDENT SCORES
            # ------------------------------------------------

            y_text = 210

            for (
                score,
                student_id,
                name,
                sample_type
            ) in results:

                text = (
                    f"{student_id} {name}: "
                    f"{score:.3f}"
                )

                cv2.putText(
                    frame,
                    text,
                    (30, y_text),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (255, 255, 255),
                    2
                )

                y_text += 25


        # ----------------------------------------------------
        # DRAW FACE BOX
        # ----------------------------------------------------

        try:

            if isinstance(face, dict):

                x, y, w, h = face["box"]

            else:

                x, y, w, h = face

            x = int(x)
            y = int(y)
            w = int(w)
            h = int(h)

            cv2.rectangle(
                frame,
                (x, y),
                (x + w, y + h),
                (0, 255, 0),
                2
            )

        except Exception:
            pass


    # --------------------------------------------------------
    # SHOW CAMERA
    # --------------------------------------------------------

    cv2.imshow(
        "Face Recognition Test",
        frame
    )

    key = cv2.waitKey(1) & 0xFF

    if key == ord("q"):
        break


# ============================================================
# CLEANUP
# ============================================================

camera.release()

detector.close()

cv2.destroyAllWindows()


print()
print("==========================================")
print("       RECOGNITION TEST COMPLETE")
print("==========================================")
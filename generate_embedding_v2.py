import cv2
import sqlite3
import numpy as np
import sys
import time

from recognition.face_detector import FaceDetector
from recognition.face_recognizer import FaceRecognizer
from database.face_samples import (
    initialize_face_samples_table,
    delete_student_samples,
    save_face_sample
)


DATABASE_PATH = "database/attendance.db"

TOTAL_SAMPLES = 8

# Number of consecutive frames required before
# automatically capturing a sample.
STABLE_FRAMES = 8

# Minimum time between automatic captures.
CAPTURE_COOLDOWN = 1.0

# Minimum similarity to previous sample.
CONSISTENCY_THRESHOLD = 0.30


# ============================================================
# STUDENT ID
# ============================================================

if len(sys.argv) < 2:

    print()
    print("Usage:")
    print("python generate_embedding_v2.py STU001")
    print()

    sys.exit()


STUDENT_ID = sys.argv[1]


# ============================================================
# DATABASE
# ============================================================

connection = sqlite3.connect(DATABASE_PATH)

student = connection.execute(
    """
    SELECT student_id, name
    FROM students
    WHERE student_id = ?
    """,
    (STUDENT_ID,)
).fetchone()

connection.close()


if student is None:

    print()
    print(f"❌ Student {STUDENT_ID} was not found.")
    print("Add the student first.")
    print()

    sys.exit()


student_id, name = student


# Make sure face_samples exists.
initialize_face_samples_table()


# Remove old samples so we start clean.
delete_student_samples(student_id)


# ============================================================
# INTRODUCTION
# ============================================================

print()
print("==========================================")
print("        FACE ENROLLMENT SCANNER")
print("==========================================")
print()
print(f"Student ID : {student_id}")
print(f"Name       : {name}")
print()
print("The camera will automatically capture")
print("good samples of your face.")
print()
print("Follow the instructions on screen.")
print()
print("Press Q to cancel.")
print()


# ============================================================
# MODELS
# ============================================================

print("Loading face detector...")
detector = FaceDetector()

print("Loading face recognizer...")
recognizer = FaceRecognizer()


# ============================================================
# CAMERA
# ============================================================

camera = cv2.VideoCapture(0)

if not camera.isOpened():

    print("❌ Camera could not be opened.")

    detector.close()

    sys.exit()


# ============================================================
# SCAN DIRECTIONS
# ============================================================

directions = [
    ("FRONT", "Look straight at the camera"),
    ("LEFT", "Slowly turn your head LEFT"),
    ("RIGHT", "Slowly turn your head RIGHT"),
    ("UP", "Slowly look UP"),
    ("DOWN", "Slowly look DOWN"),
    ("FRONT_2", "Look straight again"),
    ("LEFT_2", "Turn slightly LEFT again"),
    ("RIGHT_2", "Turn slightly RIGHT again")
]


collected_embeddings = []

stable_count = 0
last_capture_time = 0

direction_index = 0

current_direction = directions[direction_index]


# ============================================================
# MAIN SCAN LOOP
# ============================================================

while len(collected_embeddings) < TOTAL_SAMPLES:

    success, frame = camera.read()

    if not success:
        continue


    # Mirror camera for natural interaction.
    frame = cv2.flip(frame, 1)

    faces = detector.detect_faces(frame)

    display_frame = frame.copy()


    # --------------------------------------------------------
    # HEADER
    # --------------------------------------------------------

    cv2.putText(
        display_frame,
        "FACE ENROLLMENT",
        (20, 35),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.9,
        (0, 255, 0),
        2
    )


    # --------------------------------------------------------
    # SAMPLE COUNTER
    # --------------------------------------------------------

    sample_text = (
        f"Samples: "
        f"{len(collected_embeddings)}/{TOTAL_SAMPLES}"
    )

    cv2.putText(
        display_frame,
        sample_text,
        (20, 70),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (255, 255, 255),
        2
    )


    # --------------------------------------------------------
    # CURRENT INSTRUCTION
    # --------------------------------------------------------

    direction_name, instruction = current_direction

    cv2.putText(
        display_frame,
        instruction,
        (20, 110),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (0, 255, 255),
        2
    )


    # --------------------------------------------------------
    # FACE CHECK
    # --------------------------------------------------------

    if len(faces) == 0:

        stable_count = 0

        cv2.putText(
            display_frame,
            "No face detected",
            (20, 150),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (0, 0, 255),
            2
        )


    elif len(faces) > 1:

        stable_count = 0

        cv2.putText(
            display_frame,
            "Only one person should be visible",
            (20, 150),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 0, 255),
            2
        )


    else:

        face = faces[0]

        box = face.get("box")

        if box is not None:

            x, y, w, h = [
                int(v) for v in box
            ]

            cv2.rectangle(
                display_frame,
                (x, y),
                (x + w, y + h),
                (0, 255, 0),
                2
            )


        # ----------------------------------------------------
        # ALIGN FACE
        # ----------------------------------------------------

        face_image = recognizer.align_face(
            frame,
            face
        )


        if face_image is None:

            stable_count = 0

        else:

            feature = recognizer.get_feature(
                face_image
            )


            if feature is None:

                stable_count = 0

            else:

                feature = feature.flatten()


                # --------------------------------------------
                # CONSISTENCY CHECK
                # --------------------------------------------

                consistent = True

                if len(collected_embeddings) > 0:

                    previous = np.mean(
                        collected_embeddings,
                        axis=0
                    )

                    denominator = (
                        np.linalg.norm(feature)
                        *
                        np.linalg.norm(previous)
                    )


                    if denominator != 0:

                        similarity = float(
                            np.dot(
                                feature,
                                previous
                            )
                            /
                            denominator
                        )


                        if (
                            similarity
                            <
                            CONSISTENCY_THRESHOLD
                        ):

                            consistent = False


                if consistent:

                    stable_count += 1

                else:

                    stable_count = 0


                # --------------------------------------------
                # STABILITY DISPLAY
                # --------------------------------------------

                progress = min(
                    stable_count,
                    STABLE_FRAMES
                )


                cv2.putText(
                    display_frame,
                    f"Hold still: "
                    f"{progress}/{STABLE_FRAMES}",
                    (20, 190),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.65,
                    (0, 255, 0),
                    2
                )


                # --------------------------------------------
                # AUTOMATIC CAPTURE
                # --------------------------------------------

                current_time = time.time()


                if (
                    stable_count >= STABLE_FRAMES
                    and
                    current_time - last_capture_time
                    >= CAPTURE_COOLDOWN
                ):

                    collected_embeddings.append(
                        feature.copy()
                    )


                    save_face_sample(
                        student_id,
                        feature,
                        direction_name
                    )


                    last_capture_time = current_time

                    stable_count = 0


                    print(
                        f"✅ Sample "
                        f"{len(collected_embeddings)}/"
                        f"{TOTAL_SAMPLES} captured "
                        f"[{direction_name}]"
                    )


                    # Move to next direction.
                    direction_index += 1


                    if (
                        direction_index
                        <
                        len(directions)
                    ):

                        current_direction = (
                            directions[
                                direction_index
                            ]
                        )


    # --------------------------------------------------------
    # SHOW WINDOW
    # --------------------------------------------------------

    cv2.imshow(
        "Face Enrollment Scanner",
        display_frame
    )


    key = cv2.waitKey(1) & 0xFF


    if key == ord("q"):

        print()
        print("❌ Enrollment cancelled.")

        camera.release()
        detector.close()
        cv2.destroyAllWindows()

        sys.exit()


# ============================================================
# CLEANUP
# ============================================================

camera.release()

detector.close()

cv2.destroyAllWindows()


# ============================================================
# CREATE FINAL AVERAGE
# ============================================================

final_embedding = np.mean(
    collected_embeddings,
    axis=0
).astype(np.float32)


# ============================================================
# SAVE AVERAGE TO EXISTING STUDENTS TABLE
# ============================================================

connection = sqlite3.connect(
    DATABASE_PATH
)


connection.execute(
    """
    UPDATE students
    SET face_embedding = ?
    WHERE student_id = ?
    """,
    (
        final_embedding.tobytes(),
        student_id
    )
)


connection.commit()

connection.close()


# ============================================================
# CONSISTENCY REPORT
# ============================================================

similarities = []


for i in range(
    len(collected_embeddings)
):

    for j in range(
        i + 1,
        len(collected_embeddings)
    ):

        a = collected_embeddings[i]

        b = collected_embeddings[j]

        denominator = (
            np.linalg.norm(a)
            *
            np.linalg.norm(b)
        )


        if denominator != 0:

            score = float(
                np.dot(a, b)
                /
                denominator
            )

            similarities.append(score)


# ============================================================
# COMPLETE
# ============================================================

print()
print("==========================================")
print("      ENROLLMENT COMPLETE")
print("==========================================")
print()
print(f"Student : {student_id}")
print(f"Name    : {name}")
print()
print(
    f"Face samples stored : "
    f"{len(collected_embeddings)}"
)


if similarities:

    print(
        f"Consistency : "
        f"min={min(similarities):.3f} "
        f"avg={np.mean(similarities):.3f} "
        f"max={max(similarities):.3f}"
    )


print()
print("Embedding : SAVED ✅")
print("Face samples : SAVED ✅")
print()
print("==========================================")
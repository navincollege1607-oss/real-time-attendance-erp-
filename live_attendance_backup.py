import cv2
import sqlite3
import numpy as np
import time
from datetime import datetime

from recognition.face_detector import FaceDetector
from recognition.face_recognizer import FaceRecognizer
from attendance.attendance_manager import AttendanceManager


# ============================================================
# SETTINGS
# ============================================================

DATABASE_PATH = "database/attendance.db"

CAMERA_INDEX = 0

SESSION_NAME = "Data Science"


# ------------------------------------------------------------
# Recognition
# ------------------------------------------------------------

# Number of consecutive good matches required.
REQUIRED_CONFIRMATIONS = 5

# Do NOT lower this just to force recognition.
RECOGNITION_THRESHOLD = 0.55

# Best match must be sufficiently better than
# the second-best student.
RECOGNITION_MARGIN = 0.08


# ------------------------------------------------------------
# Identity persistence
# ------------------------------------------------------------

# If a face disappears for a short time, keep the
# previously confirmed identity visible.
FACE_GRACE_SECONDS = 3.0

# If one detected frame produces a weak score,
# keep the previously confirmed student visible
# for this amount of time.
CONFIRMED_DISPLAY_SECONDS = 4.0


# ------------------------------------------------------------
# Attendance
# ------------------------------------------------------------

# Attendance remains open for 5 minutes after
# lecture starts.
ATTENDANCE_WINDOW_SECONDS = 300


# ============================================================
# LOAD STUDENTS + ALL FACE SAMPLES
# ============================================================

def load_students():

    connection = sqlite3.connect(
        DATABASE_PATH
    )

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

        for embedding_data, sample_type in sample_rows:

            try:

                embedding = np.frombuffer(
                    embedding_data,
                    dtype=np.float32
                )

                if embedding.size == 0:
                    continue

                embedding = embedding.reshape(
                    1,
                    -1
                )

                samples.append(
                    {
                        "embedding": embedding,
                        "sample_type": sample_type
                    }
                )

            except Exception as error:

                print(
                    "Embedding loading error:",
                    error
                )

        # Only students with actual face samples
        # are allowed to participate in recognition.

        if samples:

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
# FIND BEST SCORE FOR A STUDENT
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

        scores.append(
            (
                score,
                sample["sample_type"]
            )
        )

    if not scores:

        return 0.0, None

    # Highest similarity is the best matching
    # enrollment sample.

    scores.sort(
        key=lambda item: item[0],
        reverse=True
    )

    return scores[0]


# ============================================================
# FACE BOX
# ============================================================

def get_face_box(face):

    if isinstance(face, dict):

        box = face.get("box")

    else:

        box = face

    if box is None or len(box) != 4:

        return None

    x, y, w, h = box

    return (
        int(x),
        int(y),
        int(w),
        int(h)
    )


# ============================================================
# DRAW FACE
# ============================================================

def draw_face(
    frame,
    box,
    name,
    student_id,
    score,
    status
):

    x, y, w, h = box

    # Recognized face = green
    # Unknown face = red

    if name is not None:

        color = (
            80,
            255,
            150
        )

    else:

        color = (
            80,
            80,
            255
        )


    # --------------------------------------------------------
    # Corner brackets
    # --------------------------------------------------------

    length = min(
        25,
        max(
            15,
            min(w, h) // 4
        )
    )

    thickness = 2


    # Top-left

    cv2.line(
        frame,
        (x, y),
        (x + length, y),
        color,
        thickness
    )

    cv2.line(
        frame,
        (x, y),
        (x, y + length),
        color,
        thickness
    )


    # Top-right

    cv2.line(
        frame,
        (x + w, y),
        (x + w - length, y),
        color,
        thickness
    )

    cv2.line(
        frame,
        (x + w, y),
        (x + w, y + length),
        color,
        thickness
    )


    # Bottom-left

    cv2.line(
        frame,
        (x, y + h),
        (x + length, y + h),
        color,
        thickness
    )

    cv2.line(
        frame,
        (x, y + h),
        (x, y + h - length),
        color,
        thickness
    )


    # Bottom-right

    cv2.line(
        frame,
        (x + w, y + h),
        (x + w - length, y + h),
        color,
        thickness
    )

    cv2.line(
        frame,
        (x + w, y + h),
        (x + w, y + h - length),
        color,
        thickness
    )


    # --------------------------------------------------------
    # Student name / UNKNOWN
    # --------------------------------------------------------

    if name is not None:

        label = (
            f"{name} | {student_id}"
        )

    else:

        label = "UNKNOWN"


    cv2.putText(
        frame,
        label,
        (
            x,
            max(
                30,
                y - 12
            )
        ),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.58,
        color,
        2
    )


    # --------------------------------------------------------
    # Match score
    # --------------------------------------------------------

    if score is not None:

        cv2.putText(
            frame,
            f"Match: {score:.3f}",
            (
                x,
                y + h + 22
            ),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            color,
            1
        )


    # --------------------------------------------------------
    # Status
    # --------------------------------------------------------

    if status:

        cv2.putText(
            frame,
            status,
            (
                x,
                y + h + 43
            ),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            color,
            2
        )


# ============================================================
# HEADER
# ============================================================

def draw_header(
    frame,
    elapsed
):

    height, width = frame.shape[:2]

    cv2.rectangle(
        frame,
        (0, 0),
        (width, 65),
        (20, 20, 20),
        -1
    )


    cv2.putText(
        frame,
        "REAL-TIME ATTENDANCE",
        (20, 28),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (255, 255, 255),
        2
    )


    cv2.putText(
        frame,
        f"Session: {SESSION_NAME}",
        (20, 52),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        (200, 200, 200),
        1
    )


    remaining = max(
        0,
        ATTENDANCE_WINDOW_SECONDS
        - int(elapsed)
    )

    minutes = remaining // 60

    seconds = remaining % 60


    cv2.putText(
        frame,
        f"Window: {minutes:02d}:{seconds:02d}",
        (
            width - 180,
            30
        ),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.50,
        (255, 255, 255),
        2
    )


    cv2.putText(
        frame,
        "LIVE",
        (
            width - 180,
            52
        ),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        (80, 255, 150),
        1
    )


# ============================================================
# BOTTOM MESSAGE
# ============================================================

def draw_message(
    frame,
    message
):

    height, width = frame.shape[:2]

    cv2.rectangle(
        frame,
        (
            15,
            height - 55
        ),
        (
            width - 15,
            height - 15
        ),
        (20, 20, 20),
        -1
    )


    cv2.putText(
        frame,
        message,
        (
            30,
            height - 28
        ),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.50,
        (255, 255, 255),
        1
    )


# ============================================================
# START SYSTEM
# ============================================================

print()
print("==========================================")
print("       REAL-TIME ATTENDANCE")
print("==========================================")
print()


# ============================================================
# LOAD FACE DETECTOR
# ============================================================

print(
    "Loading face detector..."
)

detector = FaceDetector()


# ============================================================
# LOAD FACE RECOGNIZER
# ============================================================

print(
    "Loading SFace recognizer..."
)

recognizer = FaceRecognizer()


# ============================================================
# LOAD ATTENDANCE MANAGER
# ============================================================

print(
    "Loading attendance manager..."
)

attendance_manager = AttendanceManager()


# ============================================================
# LOAD STUDENTS
# ============================================================

print(
    "Loading face samples..."
)

students = load_students()


print(
    f"Students loaded: {len(students)}"
)


for student in students:

    print(
        f"   {student['student_id']} - "
        f"{student['name']} - "
        f"{len(student['samples'])} samples"
    )


if not students:

    print()
    print("❌ No face samples found.")
    print()

    detector.close()

    exit()


# ============================================================
# LECTURE
# ============================================================

lecture_start_time = datetime.now()


print()
print("==========================================")
print("LECTURE STARTED")
print("==========================================")

print(
    f"Session : {SESSION_NAME}"
)

print(
    f"Start   : "
    f"{lecture_start_time.strftime('%H:%M:%S')}"
)

print(
    "Attendance window: 5 minutes"
)

print(
    "Press Q to quit."
)

print(
    "=========================================="
)

print()


# ============================================================
# CAMERA
# ============================================================

camera = cv2.VideoCapture(
    CAMERA_INDEX
)


if not camera.isOpened():

    print(
        "❌ Camera could not be opened."
    )

    detector.close()

    exit()


print(
    "Camera started."
)


# ============================================================
# RECOGNITION STATE
# ============================================================

candidate_id = None

candidate_count = 0


# ------------------------------------------------------------
# Confirmed identity
# ------------------------------------------------------------

confirmed_student = None

confirmed_score = 0.0

confirmed_sample = None

last_confirmed_time = 0.0


# ------------------------------------------------------------
# Attendance results
# ------------------------------------------------------------

attendance_results = {}


# ============================================================
# MAIN LOOP
# ============================================================

try:

    while True:

        success, frame = camera.read()


        if not success:

            continue


        # ----------------------------------------------------
        # Mirror webcam
        # ----------------------------------------------------

        frame = cv2.flip(
            frame,
            1
        )


        now = time.time()


        # ----------------------------------------------------
        # Attendance elapsed time
        # ----------------------------------------------------

        elapsed = (
            datetime.now()
            - lecture_start_time
        ).total_seconds()


        window_open = (
            elapsed
            <=
            ATTENDANCE_WINDOW_SECONDS
        )


        # ----------------------------------------------------
        # Header
        # ----------------------------------------------------

        draw_header(
            frame,
            elapsed
        )


        # ====================================================
        # FACE DETECTION
        # ====================================================

        faces = detector.detect_faces(
            frame
        )


        # ====================================================
        # NO FACE
        # ====================================================

        if len(faces) == 0:


            # ------------------------------------------------
            # KEEP PREVIOUSLY CONFIRMED STUDENT
            # ------------------------------------------------

            if (
                confirmed_student is not None
                and
                now - last_confirmed_time
                <= FACE_GRACE_SECONDS
            ):

                student_id = (
                    confirmed_student[
                        "student_id"
                    ]
                )


                result = (
                    attendance_results.get(
                        student_id
                    )
                )


                if result is not None:

                    if result["success"]:

                        status = (
                            "PRESENT ✓"
                        )

                    elif (
                        result["message"]
                        ==
                        "Attendance already marked"
                    ):

                        status = (
                            "ALREADY MARKED"
                        )

                    else:

                        status = (
                            result["message"]
                        )

                else:

                    status = (
                        "RECOGNIZED"
                    )


                draw_message(
                    frame,
                    (
                        f"Recognized: "
                        f"{confirmed_student['name']} "
                        f"| {status}"
                    )
                )


            else:

                # ------------------------------------------------
                # Identity really expired.
                # ------------------------------------------------

                confirmed_student = None

                confirmed_score = 0.0

                confirmed_sample = None

                candidate_id = None

                candidate_count = 0


                draw_message(
                    frame,
                    "Please look at the camera"
                )


        # ====================================================
        # FACE FOUND
        # ====================================================

        else:

            # ------------------------------------------------
            # Process first detected face.
            # ------------------------------------------------

            face = faces[0]


            box = get_face_box(
                face
            )


            if box is None:

                draw_message(
                    frame,
                    "Face data error"
                )


            else:

                # ------------------------------------------------
                # ALIGN FACE
                # ------------------------------------------------

                face_image = (
                    recognizer.align_face(
                        frame,
                        face
                    )
                )


                # ------------------------------------------------
                # GENERATE LIVE EMBEDDING
                # ------------------------------------------------

                feature = (
                    recognizer.get_feature(
                        face_image
                    )
                )


                recognized_student = None

                recognized_score = 0.0

                recognized_sample = None


                # ====================================================
                # RECOGNITION
                # ====================================================

                if feature is not None:


                    all_results = []


                    # ------------------------------------------------
                    # Compare against every enrolled student.
                    # ------------------------------------------------

                    for student in students:


                        score, sample_type = (
                            get_student_score(
                                recognizer,
                                feature,
                                student["samples"]
                            )
                        )


                        all_results.append(
                            (
                                score,
                                student,
                                sample_type
                            )
                        )


                    # ------------------------------------------------
                    # Sort highest score first.
                    # ------------------------------------------------

                    all_results.sort(
                        key=lambda item: item[0],
                        reverse=True
                    )


                    if all_results:


                        best_score = (
                            all_results[0][0]
                        )


                        best_student = (
                            all_results[0][1]
                        )


                        best_sample = (
                            all_results[0][2]
                        )


                        # ------------------------------------------------
                        # Second-best student.
                        # ------------------------------------------------

                        if len(all_results) > 1:

                            second_best_score = (
                                all_results[1][0]
                            )

                        else:

                            # Only one enrolled student.
                            second_best_score = -1.0


                        margin = (
                            best_score
                            -
                            second_best_score
                        )


                        # =================================================
                        # ACCEPT MATCH
                        # =================================================

                        if (
                            best_score
                            >=
                            RECOGNITION_THRESHOLD
                            and
                            margin
                            >=
                            RECOGNITION_MARGIN
                        ):

                            recognized_student = (
                                best_student
                            )

                            recognized_score = (
                                best_score
                            )

                            recognized_sample = (
                                best_sample
                            )


                # ====================================================
                # CONFIDENT RECOGNITION
                # ====================================================

                if recognized_student is not None:


                    student_id = (
                        recognized_student[
                            "student_id"
                        ]
                    )


                    # ------------------------------------------------
                    # Same student continues.
                    # ------------------------------------------------

                    if candidate_id == student_id:

                        candidate_count += 1


                    # ------------------------------------------------
                    # New candidate.
                    # ------------------------------------------------

                    else:

                        candidate_id = (
                            student_id
                        )

                        candidate_count = 1


                    # =================================================
                    # CONFIRMATION
                    # =================================================

                    if (
                        candidate_count
                        >=
                        REQUIRED_CONFIRMATIONS
                    ):


                        # ------------------------------------------------
                        # Save confirmed identity.
                        # ------------------------------------------------

                        confirmed_student = (
                            recognized_student
                        )

                        confirmed_score = (
                            recognized_score
                        )

                        confirmed_sample = (
                            recognized_sample
                        )

                        last_confirmed_time = now


                        # =================================================
                        # ATTENDANCE
                        # =================================================

                        if window_open:


                            if (
                                student_id
                                not in
                                attendance_results
                            ):


                                result = (
                                    attendance_manager.mark_present(
                                        student_id,
                                        session=SESSION_NAME,
                                        lecture_start_time=
                                        lecture_start_time
                                    )
                                )


                                attendance_results[
                                    student_id
                                ] = result


                                if result["success"]:

                                    print()
                                    print(
                                        "=========================================="
                                    )
                                    print(
                                        "       ATTENDANCE MARKED"
                                    )
                                    print(
                                        "=========================================="
                                    )
                                    print(
                                        f"Student : "
                                        f"{recognized_student['name']}"
                                    )
                                    print(
                                        f"ID      : "
                                        f"{student_id}"
                                    )
                                    print(
                                        f"Score   : "
                                        f"{recognized_score:.3f}"
                                    )
                                    print(
                                        f"Sample  : "
                                        f"{recognized_sample}"
                                    )
                                    print(
                                        "Result  : "
                                        "Attendance marked"
                                    )
                                    print(
                                        "=========================================="
                                    )


                                elif (
                                    result["message"]
                                    ==
                                    "Attendance already marked"
                                ):

                                    print()
                                    print(
                                        f"ℹ️ "
                                        f"{recognized_student['name']} "
                                        f"attendance already marked."
                                    )


                        # ------------------------------------------------
                        # Attendance result
                        # ------------------------------------------------

                        result = (
                            attendance_results.get(
                                student_id
                            )
                        )


                        if result is not None:

                            if result["success"]:

                                status = (
                                    "PRESENT ✓"
                                )

                            elif (
                                result["message"]
                                ==
                                "Attendance already marked"
                            ):

                                status = (
                                    "ALREADY MARKED"
                                )

                            else:

                                status = (
                                    result["message"]
                                )

                        else:

                            status = (
                                "RECOGNIZED"
                            )


                        # ------------------------------------------------
                        # IMPORTANT:
                        #
                        # The confirmed identity remains visible.
                        # ------------------------------------------------

                        draw_face(
                            frame,
                            box,
                            confirmed_student[
                                "name"
                            ],
                            student_id,
                            confirmed_score,
                            status
                        )


                        draw_message(
                            frame,
                            (
                                f"{confirmed_student['name']} "
                                f"| {student_id} "
                                f"| {status}"
                            )
                        )


                    # =================================================
                    # STILL VERIFYING
                    # =================================================

                    else:


                        draw_face(
                            frame,
                            box,
                            recognized_student[
                                "name"
                            ],
                            student_id,
                            recognized_score,
                            "VERIFYING..."
                        )


                        draw_message(
                            frame,
                            (
                                f"Verifying "
                                f"{recognized_student['name']} "
                                f"({candidate_count}/"
                                f"{REQUIRED_CONFIRMATIONS})"
                            )
                        )


                # ====================================================
                # WEAK / UNKNOWN CURRENT FRAME
                # ====================================================

                else:


                    # ------------------------------------------------
                    # THIS IS THE IMPORTANT FIX.
                    #
                    # If a student was already confirmed, don't
                    # immediately replace that student with UNKNOWN.
                    # ------------------------------------------------

                    if (
                        confirmed_student is not None
                        and
                        now - last_confirmed_time
                        <=
                        CONFIRMED_DISPLAY_SECONDS
                    ):


                        student_id = (
                            confirmed_student[
                                "student_id"
                            ]
                        )


                        result = (
                            attendance_results.get(
                                student_id
                            )
                        )


                        if result is not None:

                            if result["success"]:

                                status = (
                                    "PRESENT ✓"
                                )

                            elif (
                                result["message"]
                                ==
                                "Attendance already marked"
                            ):

                                status = (
                                    "ALREADY MARKED"
                                )

                            else:

                                status = (
                                    result["message"]
                                )

                        else:

                            status = (
                                "RECOGNIZED"
                            )


                        draw_face(
                            frame,
                            box,
                            confirmed_student[
                                "name"
                            ],
                            student_id,
                            confirmed_score,
                            status
                        )


                        draw_message(
                            frame,
                            (
                                f"{confirmed_student['name']} "
                                f"| {student_id} "
                                f"| {status}"
                            )
                        )


                    else:


                        # ------------------------------------------------
                        # No confirmed identity available.
                        # It is safe to display UNKNOWN.
                        # ------------------------------------------------

                        candidate_id = None

                        candidate_count = 0


                        draw_face(
                            frame,
                            box,
                            None,
                            None,
                            None,
                            "NOT RECOGNIZED"
                        )


                        draw_message(
                            frame,
                            "Face detected - not recognized"
                        )


        # ====================================================
        # ATTENDANCE WINDOW CLOSED
        # ====================================================

        if not window_open:

            draw_message(
                frame,
                "Attendance window closed"
            )


        # ====================================================
        # DISPLAY
        # ====================================================

        cv2.imshow(
            "Real-Time Attendance",
            frame
        )


        key = (
            cv2.waitKey(1)
            &
            0xFF
        )


        if key == ord("q"):

            break


finally:

    camera.release()

    detector.close()

    cv2.destroyAllWindows()


print()

print(
    "=========================================="
)

print(
    "       ATTENDANCE SYSTEM STOPPED"
)

print(
    "=========================================="
)
import cv2
import time
import numpy as np
from datetime import datetime

from recognition.face_detector import FaceDetector
from recognition.face_recognizer import FaceRecognizer
from liveness.liveness_detector import LivenessDetector
from database.db import get_db_connection


# ============================================================
# CONFIGURATION
# ============================================================

CAMERA_INDEX = 0

# Identity must be confirmed across several frames.
REQUIRED_CONFIRMATIONS = 5

# Keep the values from the working recognition system.
RECOGNITION_THRESHOLD = 0.55
RECOGNITION_MARGIN = 0.08

# Attendance window for each recognition run.
ATTENDANCE_WINDOW_SECONDS = 300

# A face track can survive temporary detection movement.
TRACK_MAX_DISTANCE = 120

# Remove a track after this many seconds without seeing it.
TRACK_TIMEOUT_SECONDS = 2.0

# Number of faces supported simultaneously.
MAX_FACES = 8


# ============================================================
# SESSION
# ============================================================

SESSION_START = datetime.now()

SESSION_NAME = (
    "Live Recognition "
    + SESSION_START.strftime("%Y-%m-%d %H:%M:%S")
)


# ============================================================
# DATABASE
# ============================================================

def get_students():

    connection = get_db_connection()

    rows = connection.execute(
        """
        SELECT
            student_id,
            name,
            department
        FROM students
        ORDER BY id
        """
    ).fetchall()

    connection.close()

    students = []

    for row in rows:

        students.append(
            {
                "student_id": row["student_id"],
                "name": row["name"],
                "department": row["department"]
            }
        )

    return students


def get_student_samples(student_id):

    connection = get_db_connection()

    rows = connection.execute(
        """
        SELECT
            embedding,
            sample_type
        FROM face_samples
        WHERE student_id = ?
        ORDER BY id
        """,
        (student_id,)
    ).fetchall()

    connection.close()

    samples = []

    for row in rows:

        try:

            embedding = np.frombuffer(
                row["embedding"],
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
                    "sample_type": row["sample_type"]
                }
            )

        except Exception as error:

            print(
                "Invalid face sample:",
                student_id,
                error
            )

    return samples


def mark_attendance(
    student_id,
    score
):

    connection = get_db_connection()

    today = datetime.now().strftime(
        "%Y-%m-%d"
    )

    current_time = datetime.now().strftime(
        "%H:%M:%S"
    )

    # --------------------------------------------------------
    # IMPORTANT:
    #
    # Same student + same recognition session
    # = only one attendance record.
    #
    # Same student + NEW recognition session
    # = new attendance record.
    # --------------------------------------------------------

    existing = connection.execute(
        """
        SELECT id
        FROM attendance
        WHERE student_id = ?
        AND date = ?
        AND session = ?
        """,
        (
            student_id,
            today,
            SESSION_NAME
        )
    ).fetchone()

    if existing:

        connection.close()

        return False

    connection.execute(
        """
        INSERT INTO attendance
        (
            student_id,
            date,
            time,
            status,
            session
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            student_id,
            today,
            current_time,
            "Present",
            SESSION_NAME
        )
    )

    connection.commit()

    connection.close()

    return True


# ============================================================
# LOAD STUDENTS WITH FACE SAMPLES
# ============================================================

def load_student_data():

    students = get_students()

    student_data = []

    for student in students:

        samples = get_student_samples(
            student["student_id"]
        )

        if not samples:

            print(
                "Skipping:",
                student["student_id"],
                "- no face samples"
            )

            continue

        student["samples"] = samples

        student_data.append(
            student
        )

    return student_data


# ============================================================
# RECOGNITION
# ============================================================

def recognize_face(
    frame,
    face,
    recognizer,
    students
):

    aligned_face = recognizer.align_face(
        frame,
        face
    )

    if aligned_face is None:

        return None

    feature = recognizer.get_feature(
        aligned_face
    )

    if feature is None:

        return None

    best_student = None
    best_score = -1.0

    second_best_score = -1.0
    best_sample_type = None

    # --------------------------------------------------------
    # Compare against EVERY registered student.
    # --------------------------------------------------------

    for student in students:

        student_best_score = -1.0
        student_best_sample = None

        for sample in student["samples"]:

            score = recognizer.compare(
                feature,
                sample["embedding"]
            )

            if score > student_best_score:

                student_best_score = score

                student_best_sample = (
                    sample["sample_type"]
                )

        if student_best_score > best_score:

            second_best_score = best_score

            best_score = student_best_score

            best_student = student

            best_sample_type = (
                student_best_sample
            )

        elif student_best_score > second_best_score:

            second_best_score = (
                student_best_score
            )

    if best_student is None:

        return None

    # --------------------------------------------------------
    # Recognition threshold.
    # --------------------------------------------------------

    if best_score < RECOGNITION_THRESHOLD:

        return None

    # --------------------------------------------------------
    # Recognition margin.
    #
    # This prevents a face from being accepted when two
    # students have almost identical similarity scores.
    # --------------------------------------------------------

    if second_best_score >= 0:

        margin = (
            best_score
            - second_best_score
        )

        if margin < RECOGNITION_MARGIN:

            return None

    else:

        margin = best_score

    return {
        "student": best_student,
        "score": best_score,
        "margin": margin,
        "sample_type": best_sample_type
    }


# ============================================================
# FACE BOX
# ============================================================

def get_face_box(face):

    if isinstance(face, dict):

        box = face.get("box")

    else:

        box = face

    if box is None:

        return None

    if len(box) != 4:

        return None

    x, y, w, h = box

    return (
        int(x),
        int(y),
        int(w),
        int(h)
    )


# ============================================================
# FACE CENTER
# ============================================================

def get_face_center(face):

    box = get_face_box(face)

    if box is None:

        return None

    x, y, w, h = box

    return (
        x + w // 2,
        y + h // 2
    )


# ============================================================
# DISTANCE BETWEEN TWO CENTERS
# ============================================================

def center_distance(
    center1,
    center2
):

    if center1 is None or center2 is None:

        return 999999

    return float(
        np.sqrt(
            (
                center1[0]
                - center2[0]
            ) ** 2
            +
            (
                center1[1]
                - center2[1]
            ) ** 2
        )
    )


# ============================================================
# CROP FACE FOR INDIVIDUAL LIVENESS
# ============================================================

def crop_face(
    frame,
    face
):

    box = get_face_box(face)

    if box is None:

        return None

    x, y, w, h = box

    height, width = frame.shape[:2]

    # Add padding around face.
    padding_x = int(w * 0.35)
    padding_y = int(h * 0.45)

    left = max(
        0,
        x - padding_x
    )

    top = max(
        0,
        y - padding_y
    )

    right = min(
        width,
        x + w + padding_x
    )

    bottom = min(
        height,
        y + h + padding_y
    )

    if right <= left or bottom <= top:

        return None

    return frame[
        top:bottom,
        left:right
    ].copy()


# ============================================================
# DRAW CORNER BOX
# ============================================================

def draw_corners(
    frame,
    box,
    color
):

    x, y, w, h = box

    length = min(
        28,
        max(
            15,
            min(w, h) // 4
        )
    )

    thickness = 2

    # Top left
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

    # Top right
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

    # Bottom left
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

    # Bottom right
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


# ============================================================
# DRAW FACE
# ============================================================

def draw_face(
    frame,
    track
):

    box = track["box"]

    student = track.get(
        "student"
    )

    score = track.get(
        "score"
    )

    status = track.get(
        "status",
        "UNKNOWN"
    )

    confirmed = track.get(
        "confirmed",
        False
    )

    liveness_verified = track.get(
        "liveness_verified",
        False
    )

    # --------------------------------------------------------
    # Color
    # --------------------------------------------------------

    if confirmed:

        color = (
            80,
            230,
            120
        )

    elif liveness_verified:

        color = (
            0,
            220,
            255
        )

    else:

        color = (
            80,
            80,
            255
        )

    draw_corners(
        frame,
        box,
        color
    )

    x, y, w, h = box

    # --------------------------------------------------------
    # Name
    # --------------------------------------------------------

    if student is not None:

        name = student["name"]

        student_id = student[
            "student_id"
        ]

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
                y - 15
            )
        ),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.58,
        color,
        2
    )

    # --------------------------------------------------------
    # Status
    # --------------------------------------------------------

    status_y = y + h + 22

    cv2.putText(
        frame,
        status,
        (
            x,
            status_y
        ),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        color,
        1
    )

    # --------------------------------------------------------
    # Score
    # --------------------------------------------------------

    if score is not None:

        cv2.putText(
            frame,
            f"Match: {score:.3f}",
            (
                x,
                status_y + 20
            ),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.43,
            color,
            1
        )


# ============================================================
# HEADER
# ============================================================

def draw_header(
    frame,
    elapsed,
    face_count
):

    height, width = frame.shape[:2]

    # Header.
    cv2.rectangle(
        frame,
        (0, 0),
        (width, 78),
        (
            15,
            20,
            28
        ),
        -1
    )

    # Title.
    cv2.putText(
        frame,
        "REAL-TIME ATTENDANCE",
        (20, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (
            255,
            255,
            255
        ),
        2
    )

    # Session.
    cv2.putText(
        frame,
        "MULTI-FACE RECOGNITION",
        (20, 56),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.40,
        (
            190,
            200,
            205
        ),
        1
    )

    # Remaining time.
    remaining = max(
        0,
        ATTENDANCE_WINDOW_SECONDS
        - int(elapsed)
    )

    minutes = remaining // 60
    seconds = remaining % 60

    cv2.putText(
        frame,
        f"{minutes:02d}:{seconds:02d}",
        (
            width - 125,
            35
        ),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.62,
        (
            255,
            255,
            255
        ),
        2
    )

    cv2.putText(
        frame,
        f"FACES: {face_count}",
        (
            width - 125,
            60
        ),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.40,
        (
            120,
            240,
            180
        ),
        1
    )


# ============================================================
# BOTTOM STATUS
# ============================================================

def draw_status(
    frame,
    message
):

    height, width = frame.shape[:2]

    y = height - 58

    cv2.rectangle(
        frame,
        (15, y),
        (
            width - 15,
            height - 15
        ),
        (
            15,
            20,
            28
        ),
        -1
    )

    cv2.putText(
        frame,
        message,
        (
            30,
            height - 30
        ),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        (
            255,
            255,
            255
        ),
        1
    )


# ============================================================
# CREATE NEW TRACK
# ============================================================

def create_track(
    track_id,
    face,
    now
):

    box = get_face_box(face)

    center = get_face_center(face)

    return {
        "id": track_id,
        "box": box,
        "center": center,

        "student": None,
        "score": None,

        "candidate_id": None,
        "candidate_count": 0,

        "confirmed": False,
        "confirmed_at": 0,

        "attendance_marked": False,

        "last_seen": now,

        "liveness_verified": False,
        "liveness_message": "VERIFYING",

        "liveness_detector": (
            LivenessDetector()
        ),

        "status": "VERIFYING LIVENESS"
    }


# ============================================================
# UPDATE FACE TRACKS
# ============================================================

def update_tracks(
    tracks,
    faces,
    now,
    next_track_id
):

    # --------------------------------------------------------
    # Limit maximum simultaneous faces.
    # --------------------------------------------------------

    faces = faces[
        :MAX_FACES
    ]

    if not tracks:

        for face in faces:

            track = create_track(
                next_track_id,
                face,
                now
            )

            tracks[
                next_track_id
            ] = track

            next_track_id += 1

        return tracks, next_track_id

    # --------------------------------------------------------
    # Build current centers.
    # --------------------------------------------------------

    current = []

    for face in faces:

        center = get_face_center(
            face
        )

        box = get_face_box(
            face
        )

        if center is None or box is None:

            continue

        current.append(
            {
                "face": face,
                "center": center,
                "box": box,
                "matched": False
            }
        )

    # --------------------------------------------------------
    # Match existing tracks to faces.
    #
    # Nearest-center matching keeps each person's state
    # separate while they move around the camera.
    # --------------------------------------------------------

    candidates = []

    for track_id, track in tracks.items():

        for item in current:

            distance = center_distance(
                track["center"],
                item["center"]
            )

            candidates.append(
                (
                    distance,
                    track_id,
                    item
                )
            )

    candidates.sort(
        key=lambda item: item[0]
    )

    matched_tracks = set()

    for (
        distance,
        track_id,
        item
    ) in candidates:

        if distance > TRACK_MAX_DISTANCE:

            continue

        if track_id in matched_tracks:

            continue

        if item["matched"]:

            continue

        track = tracks[
            track_id
        ]

        track["box"] = item["box"]

        track["center"] = item[
            "center"
        ]

        track["last_seen"] = now

        item["matched"] = True

        matched_tracks.add(
            track_id
        )

    # --------------------------------------------------------
    # Create tracks for new faces.
    # --------------------------------------------------------

    for item in current:

        if item["matched"]:

            continue

        track = create_track(
            next_track_id,
            item["face"],
            now
        )

        tracks[
            next_track_id
        ] = track

        item["matched"] = True

        next_track_id += 1

    # --------------------------------------------------------
    # Remove old tracks.
    # --------------------------------------------------------

    expired = []

    for track_id, track in tracks.items():

        if (
            now
            - track["last_seen"]
            >
            TRACK_TIMEOUT_SECONDS
        ):

            expired.append(
                track_id
            )

    for track_id in expired:

        track = tracks[
            track_id
        ]

        try:

            track[
                "liveness_detector"
            ].close()

        except Exception:

            pass

        del tracks[
            track_id
        ]

    return tracks, next_track_id


# ============================================================
# FIND FACE FOR TRACK
# ============================================================

def find_face_for_track(
    track,
    faces
):

    best_face = None
    best_distance = 999999

    track_center = track[
        "center"
    ]

    for face in faces:

        center = get_face_center(
            face
        )

        distance = center_distance(
            track_center,
            center
        )

        if distance < best_distance:

            best_distance = distance
            best_face = face

    if (
        best_face is not None
        and
        best_distance <= TRACK_MAX_DISTANCE
    ):

        return best_face

    return None


# ============================================================
# MAIN
# ============================================================

def main():

    print()
    print("=" * 70)
    print("        REAL-TIME ATTENDANCE SYSTEM")
    print("        MULTI-FACE RECOGNITION")
    print("=" * 70)
    print()

    print(
        "Session:",
        SESSION_NAME
    )

    print()

    # --------------------------------------------------------
    # Load detector.
    # --------------------------------------------------------

    print(
        "Loading face detector..."
    )

    detector = FaceDetector()

    print(
        "Face detector ready."
    )

    # --------------------------------------------------------
    # Load recognizer.
    # --------------------------------------------------------

    print(
        "Loading SFace recognizer..."
    )

    recognizer = FaceRecognizer()

    print(
        "SFace recognizer ready."
    )

    # --------------------------------------------------------
    # Load students.
    # --------------------------------------------------------

    print(
        "Loading registered students..."
    )

    students = load_student_data()

    print(
        f"Loaded {len(students)} student(s) "
        "with face samples."
    )

    for student in students:

        print(
            f"  {student['student_id']} - "
            f"{student['name']} - "
            f"{len(student['samples'])} samples"
        )

    if not students:

        print()
        print(
            "No registered face samples found."
        )

        detector.close()
        return

    # --------------------------------------------------------
    # Open camera.
    # --------------------------------------------------------

    camera = cv2.VideoCapture(
        CAMERA_INDEX
    )

    camera.set(
        cv2.CAP_PROP_FRAME_WIDTH,
        1280
    )

    camera.set(
        cv2.CAP_PROP_FRAME_HEIGHT,
        720
    )

    if not camera.isOpened():

        print(
            "Could not open webcam."
        )

        detector.close()
        return

    print()
    print(
        "Camera started."
    )

    print(
        "Multiple faces are supported."
    )

    print(
        "Press Q to exit."
    )

    print()

    # --------------------------------------------------------
    # Recognition session timer.
    # --------------------------------------------------------

    lecture_start = time.time()

    tracks = {}

    next_track_id = 1

    total_marked = 0

    # --------------------------------------------------------
    # Main loop.
    # --------------------------------------------------------

    try:

        while True:

            success, frame = camera.read()

            if not success:

                continue

            # ------------------------------------------------
            # Mirror camera.
            # ------------------------------------------------

            frame = cv2.flip(
                frame,
                1
            )

            now = time.time()

            elapsed = (
                now
                - lecture_start
            )

            window_open = (
                elapsed
                <= ATTENDANCE_WINDOW_SECONDS
            )

            # ------------------------------------------------
            # Detect all faces.
            # ------------------------------------------------

            faces = detector.detect_faces(
                frame
            )

            # ------------------------------------------------
            # Update independent tracks.
            # ------------------------------------------------

            (
                tracks,
                next_track_id
            ) = update_tracks(
                tracks,
                faces,
                now,
                next_track_id
            )

            # ------------------------------------------------
            # Header.
            # ------------------------------------------------

            draw_header(
                frame,
                elapsed,
                len(faces)
            )

            # ------------------------------------------------
            # Attendance window closed.
            # ------------------------------------------------

            if not window_open:

                for track in tracks.values():

                    track[
                        "status"
                    ] = (
                        "ATTENDANCE WINDOW CLOSED"
                    )

                    draw_face(
                        frame,
                        track
                    )

                draw_status(
                    frame,
                    "ATTENDANCE WINDOW CLOSED"
                )

                cv2.imshow(
                    "Real-Time Attendance | Multi-Face",
                    frame
                )

                key = (
                    cv2.waitKey(1)
                    & 0xFF
                )

                if key == ord("q"):

                    break

                continue

            # ------------------------------------------------
            # No faces.
            # ------------------------------------------------

            if len(faces) == 0:

                draw_status(
                    frame,
                    "NO FACE DETECTED"
                )

            # ------------------------------------------------
            # Process every tracked face independently.
            # ------------------------------------------------

            for track_id, track in list(
                tracks.items()
            ):

                face = find_face_for_track(
                    track,
                    faces
                )

                if face is None:

                    continue

                # ============================================
                # INDIVIDUAL LIVENESS
                # ============================================

                face_crop = crop_face(
                    frame,
                    face
                )

                if face_crop is None:

                    track[
                        "status"
                    ] = (
                        "FACE PROCESSING ERROR"
                    )

                    draw_face(
                        frame,
                        track
                    )

                    continue

                try:

                    live_result = (
                        track[
                            "liveness_detector"
                        ].process_frame(
                            face_crop
                        )
                    )

                except Exception as error:

                    print(
                        "Liveness error:",
                        error
                    )

                    live_result = {
                        "live": False,
                        "message":
                            "LIVENESS ERROR"
                    }

                live = live_result.get(
                    "live",
                    False
                )

                track[
                    "liveness_verified"
                ] = live

                track[
                    "liveness_message"
                ] = live_result.get(
                    "message",
                    "VERIFYING"
                )

                # ============================================
                # LIVENESS NOT VERIFIED
                # ============================================

                if not live:

                    track[
                        "candidate_id"
                    ] = None

                    track[
                        "candidate_count"
                    ] = 0

                    track[
                        "confirmed"
                    ] = False

                    track[
                        "student"
                    ] = None

                    track[
                        "score"
                    ] = None

                    track[
                        "status"
                    ] = (
                        "LIVE CHECK: "
                        + track[
                            "liveness_message"
                        ]
                    )

                    draw_face(
                        frame,
                        track
                    )

                    continue

                # ============================================
                # FACE RECOGNITION
                # ============================================

                recognition = recognize_face(
                    frame,
                    face,
                    recognizer,
                    students
                )

                if recognition is None:

                    track[
                        "candidate_id"
                    ] = None

                    track[
                        "candidate_count"
                    ] = 0

                    track[
                        "status"
                    ] = (
                        "IDENTITY NOT FOUND"
                    )

                    draw_face(
                        frame,
                        track
                    )

                    continue

                # ============================================
                # MATCH FOUND
                # ============================================

                student = recognition[
                    "student"
                ]

                score = recognition[
                    "score"
                ]

                student_id = student[
                    "student_id"
                ]

                track[
                    "student"
                ] = student

                track[
                    "score"
                ] = score

                # ============================================
                # INDEPENDENT CONFIRMATION
                # ============================================

                if (
                    track[
                        "candidate_id"
                    ]
                    ==
                    student_id
                ):

                    track[
                        "candidate_count"
                    ] += 1

                else:

                    track[
                        "candidate_id"
                    ] = student_id

                    track[
                        "candidate_count"
                    ] = 1

                # ============================================
                # CONFIRMED
                # ============================================

                if (
                    track[
                        "candidate_count"
                    ]
                    >=
                    REQUIRED_CONFIRMATIONS
                ):

                    track[
                        "confirmed"
                    ] = True

                    track[
                        "confirmed_at"
                    ] = now

                    track[
                        "status"
                    ] = (
                        "PRESENT"
                    )

                    # ----------------------------------------
                    # Mark attendance exactly once for this
                    # student during THIS recognition session.
                    # ----------------------------------------

                    if not track[
                        "attendance_marked"
                    ]:

                        marked = mark_attendance(
                            student_id,
                            score
                        )

                        if marked:

                            track[
                                "attendance_marked"
                            ] = True

                            total_marked += 1

                            print()
                            print(
                                "=" * 60
                            )

                            print(
                                "ATTENDANCE MARKED"
                            )

                            print(
                                "Student :",
                                student["name"]
                            )

                            print(
                                "ID      :",
                                student_id
                            )

                            print(
                                "Time    :",
                                datetime.now().strftime(
                                    "%H:%M:%S"
                                )
                            )

                            print(
                                "Score   :",
                                f"{score:.4f}"
                            )

                            print(
                                "Session :",
                                SESSION_NAME
                            )

                            print(
                                "=" * 60
                            )

                        else:

                            # This should normally only happen if
                            # the same session record already exists.
                            track[
                                "attendance_marked"
                            ] = True

                    draw_face(
                        frame,
                        track
                    )

                # ============================================
                # STILL VERIFYING
                # ============================================

                else:

                    track[
                        "confirmed"
                    ] = False

                    track[
                        "status"
                    ] = (
                        "VERIFYING "
                        f"{track['candidate_count']}/"
                        f"{REQUIRED_CONFIRMATIONS}"
                    )

                    draw_face(
                        frame,
                        track
                    )

            # ------------------------------------------------
            # Global status.
            # ------------------------------------------------

            confirmed_count = sum(
                1
                for track in tracks.values()
                if track["confirmed"]
            )

            if len(faces) == 0:

                status_message = (
                    "Waiting for faces..."
                )

            elif confirmed_count > 0:

                status_message = (
                    f"{confirmed_count} "
                    "student(s) confirmed"
                    f" | Attendance marked: "
                    f"{total_marked}"
                )

            else:

                status_message = (
                    f"{len(faces)} face(s) detected "
                    "| Verifying independently"
                )

            draw_status(
                frame,
                status_message
            )

            # ------------------------------------------------
            # Footer.
            # ------------------------------------------------

            cv2.putText(
                frame,
                "Q = Exit",
                (
                    25,
                    frame.shape[0] - 78
                ),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.42,
                (
                    200,
                    205,
                    210
                ),
                1
            )

            # ------------------------------------------------
            # Display.
            # ------------------------------------------------

            cv2.imshow(
                "Real-Time Attendance | Multi-Face",
                frame
            )

            key = (
                cv2.waitKey(1)
                & 0xFF
            )

            if key == ord("q"):

                break

    finally:

        camera.release()

        cv2.destroyAllWindows()

        # Close all individual liveness detectors.
        for track in tracks.values():

            try:

                track[
                    "liveness_detector"
                ].close()

            except Exception:

                pass

        detector.close()

        print()
        print("=" * 60)
        print("ATTENDANCE SYSTEM STOPPED")
        print(
            "Attendance marked in this run:",
            total_marked
        )
        print(
            "Session:",
            SESSION_NAME
        )
        print("=" * 60)


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    main()
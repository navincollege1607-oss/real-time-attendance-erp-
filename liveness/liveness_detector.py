import os
import time
import math

import cv2
import numpy as np
import mediapipe as mp


class LivenessDetector:

    # MediaPipe Face Mesh landmark indexes
    # Used for approximate eye aspect ratio (EAR)
    LEFT_EYE = [
        362, 385, 387, 263, 373, 380
    ]

    RIGHT_EYE = [
        33, 160, 158, 133, 153, 144
    ]

    # Nose / face points for movement estimation
    NOSE_TIP = 1
    FOREHEAD = 10
    CHIN = 152
    LEFT_CHEEK = 234
    RIGHT_CHEEK = 454

    # Liveness parameters
    BLINK_THRESHOLD = 0.21
    BLINK_OPEN_THRESHOLD = 0.25


    REQUIRED_BLINKS = 1

    MOVEMENT_THRESHOLD = 0.035
    REQUIRED_MOVEMENT = True

    MAX_HISTORY = 30

    def __init__(self, model_path=None):

        project_root = os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))
        )

        if model_path is None:
            model_path = os.path.join(
                project_root,
                "face_landmarker.task"
            )

        if not os.path.exists(model_path):
            raise FileNotFoundError(
                f"Face Landmarker model not found:\n{model_path}"
            )

        BaseOptions = mp.tasks.BaseOptions
        FaceLandmarker = mp.tasks.vision.FaceLandmarker
        FaceLandmarkerOptions = mp.tasks.vision.FaceLandmarkerOptions
        VisionRunningMode = mp.tasks.vision.RunningMode

        options = FaceLandmarkerOptions(
            base_options=BaseOptions(
                model_asset_path=model_path
            ),
            running_mode=VisionRunningMode.IMAGE,
            num_faces=1,
            min_face_detection_confidence=0.5,
            min_face_presence_confidence=0.5,
            min_tracking_confidence=0.5,
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=False
        )

        self.landmarker = FaceLandmarker.create_from_options(
            options
        )

        self.blink_count = 0
        self.eye_closed = False

        self.position_history = []

        self.movement_detected = False

        self.started_at = time.time()

        self.last_ear = None

        print("Face Landmarker loaded.")
        print("Liveness detector ready.")

    # ---------------------------------------------------------
    # Basic geometry
    # ---------------------------------------------------------

    @staticmethod
    def distance(point1, point2):

        return math.sqrt(
            (point1[0] - point2[0]) ** 2 +
            (point1[1] - point2[1]) ** 2
        )

    # ---------------------------------------------------------
    # Eye Aspect Ratio
    # ---------------------------------------------------------

    def calculate_eye_aspect_ratio(
        self,
        landmarks,
        indexes
    ):

        points = []

        for index in indexes:

            landmark = landmarks[index]

            points.append(
                (
                    float(landmark.x),
                    float(landmark.y)
                )
            )

        # Standard EAR calculation
        vertical_1 = self.distance(
            points[1],
            points[5]
        )

        vertical_2 = self.distance(
            points[2],
            points[4]
        )

        horizontal = self.distance(
            points[0],
            points[3]
        )

        if horizontal <= 0:
            return 0.0

        ear = (
            vertical_1 +
            vertical_2
        ) / (2.0 * horizontal)

        return ear

    # ---------------------------------------------------------
    # Blink detection
    # ---------------------------------------------------------

    def detect_blink(self, landmarks):

        left_ear = self.calculate_eye_aspect_ratio(
            landmarks,
            self.LEFT_EYE
        )

        right_ear = self.calculate_eye_aspect_ratio(
            landmarks,
            self.RIGHT_EYE
        )

        ear = (
            left_ear +
            right_ear
        ) / 2.0

        blink_event = False

        # Eye closed
        if ear < self.BLINK_THRESHOLD:

            self.eye_closed = True

        # Eye opened again -> blink completed
        elif (
            self.eye_closed
            and ear > self.BLINK_OPEN_THRESHOLD
        ):

            self.eye_closed = False
            self.blink_count += 1
            blink_event = True

        self.last_ear = ear

        return {
            "ear": ear,
            "blink": blink_event,
            "blink_count": self.blink_count
        }

    # ---------------------------------------------------------
    # Face movement detection
    # ---------------------------------------------------------

    def detect_movement(self, landmarks):

        nose = landmarks[self.NOSE_TIP]

        x = float(nose.x)
        y = float(nose.y)

        self.position_history.append(
            (x, y)
        )

        if len(self.position_history) > self.MAX_HISTORY:

            self.position_history.pop(0)

        if len(self.position_history) < 8:

            return False

        xs = [
            position[0]
            for position in self.position_history
        ]

        ys = [
            position[1]
            for position in self.position_history
        ]

        movement_x = max(xs) - min(xs)
        movement_y = max(ys) - min(ys)

        movement = math.sqrt(
            movement_x ** 2 +
            movement_y ** 2
        )

        if movement >= self.MOVEMENT_THRESHOLD:

            self.movement_detected = True

        return self.movement_detected

    # ---------------------------------------------------------
    # Process webcam frame
    # ---------------------------------------------------------

    def process_frame(self, frame):

        if frame is None:

            return {
                "live": False,
                "blink": False,
                "blink_count": self.blink_count,
                "movement": False,
                "ear": 0.0,
                "message": "Invalid frame"
            }

        try:

            rgb = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2RGB
            )

            mp_image = mp.Image(
                image_format=mp.ImageFormat.SRGB,
                data=rgb
            )

            result = self.landmarker.detect(
                mp_image
            )

            if not result.face_landmarks:

                return {
                    "live": False,
                    "blink": False,
                    "blink_count": self.blink_count,
                    "movement": self.movement_detected,
                    "ear": self.last_ear or 0.0,
                    "message": "No face detected"
                }

            landmarks = result.face_landmarks[0]

            blink_result = self.detect_blink(
                landmarks
            )

            movement = self.detect_movement(
                landmarks
            )

            blink_ok = (
                self.blink_count >=
                self.REQUIRED_BLINKS
            )

            movement_ok = (
                self.movement_detected
            )

            live = (
                blink_ok
                and movement_ok
            )

            if live:

                message = "LIVE PERSON VERIFIED"

            elif not blink_ok:

                message = "PLEASE BLINK"

            elif not movement_ok:

                message = "PLEASE MOVE YOUR HEAD"

            else:

                message = "VERIFYING..."

            return {
                "live": live,
                "blink": blink_result["blink"],
                "blink_count": self.blink_count,
                "movement": movement,
                "ear": blink_result["ear"],
                "message": message
            }

        except Exception as error:

            print(
                "Liveness processing error:",
                error
            )

            return {
                "live": False,
                "blink": False,
                "blink_count": self.blink_count,
                "movement": self.movement_detected,
                "ear": self.last_ear or 0.0,
                "message": "Liveness error"
            }

    # ---------------------------------------------------------
    # Reset
    # ---------------------------------------------------------

    def reset(self):

        self.blink_count = 0

        self.eye_closed = False

        self.position_history = []

        self.movement_detected = False

        self.started_at = time.time()

        self.last_ear = None

    # ---------------------------------------------------------
    # Close
    # ---------------------------------------------------------

    def close(self):

        if self.landmarker is not None:

            self.landmarker.close()

            self.landmarker = None
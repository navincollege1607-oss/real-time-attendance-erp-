import os
import cv2
import numpy as np
import time

from recognition.face_detector import FaceDetector
from recognition.face_recognizer import FaceRecognizer
from database.face_samples import (
    delete_student_samples,
    save_face_sample
)


class FaceEnrollment:
    """
    Handles automatic multi-angle face enrollment.

    Required enrollment poses:
        FRONT
        LEFT
        RIGHT
        UP
        DOWN

    Additional samples can be captured for stronger recognition.
    """

    POSES = [
        "FRONT",
        "LEFT",
        "RIGHT",
        "UP",
        "DOWN",
    ]

    STABLE_FRAMES = 8
    CAPTURE_COOLDOWN = 1.0

    # Maximum movement allowed between stable frames.
    CONSISTENCY_THRESHOLD = 0.30

    def __init__(self):
        self.detector = FaceDetector()
        self.recognizer = FaceRecognizer()

        self.current_pose_index = 0

        self.stable_count = 0
        self.last_capture_time = 0

        self.samples = []

        self.finished = False

        print("✅ Face enrollment system ready.")

    def get_current_pose(self):
        if self.current_pose_index >= len(self.POSES):
            return None

        return self.POSES[self.current_pose_index]

    def is_finished(self):
        return self.finished

    def reset(self):
        self.current_pose_index = 0
        self.stable_count = 0
        self.last_capture_time = 0
        self.samples = []
        self.finished = False

    def _get_face_center(self, box):
        x, y, w, h = box

        return np.array(
            [
                x + w / 2.0,
                y + h / 2.0
            ],
            dtype=np.float32
        )

    def _get_face_size(self, box):
        _, _, w, h = box

        return max(float(w), float(h))

    def _is_face_good_size(self, box, frame):
        _, _, w, h = box

        frame_height, frame_width = frame.shape[:2]

        face_ratio = max(w, h) / float(
            min(frame_width, frame_height)
        )

        # Face should occupy a reasonable portion of the camera.
        return 0.15 <= face_ratio <= 0.75

    def _extract_feature(self, frame, face):
        aligned_face = self.recognizer.align_face(
            frame,
            face
        )

        if aligned_face is None:
            return None

        feature = self.recognizer.get_feature(
            aligned_face
        )

        return feature

    def process_frame(self, frame):
        """
        Process one webcam frame.

        Returns:
            {
                "status": ...,
                "pose": ...,
                "progress": ...,
                "face_detected": ...,
                "captured": ...,
                "finished": ...
            }
        """

        if frame is None:
            return {
                "status": "NO_FRAME",
                "pose": self.get_current_pose(),
                "progress": 0,
                "face_detected": False,
                "captured": False,
                "finished": self.finished
            }

        if self.finished:
            return {
                "status": "COMPLETE",
                "pose": None,
                "progress": 100,
                "face_detected": True,
                "captured": False,
                "finished": True
            }

        faces = self.detector.detect_faces(frame)

        # Exactly one face is required.
        if len(faces) == 0:
            self.stable_count = 0

            return {
                "status": "NO_FACE",
                "pose": self.get_current_pose(),
                "progress": self._progress(),
                "face_detected": False,
                "captured": False,
                "finished": False
            }

        if len(faces) > 1:
            self.stable_count = 0

            return {
                "status": "MULTIPLE_FACES",
                "pose": self.get_current_pose(),
                "progress": self._progress(),
                "face_detected": True,
                "captured": False,
                "finished": False
            }

        face = faces[0]

        box = face.get("box")

        if box is None:
            self.stable_count = 0

            return {
                "status": "INVALID_FACE",
                "pose": self.get_current_pose(),
                "progress": self._progress(),
                "face_detected": False,
                "captured": False,
                "finished": False
            }

        if not self._is_face_good_size(box, frame):
            self.stable_count = 0

            return {
                "status": "MOVE_CLOSER_OR_FARTHER",
                "pose": self.get_current_pose(),
                "progress": self._progress(),
                "face_detected": True,
                "captured": False,
                "finished": False
            }

        # Face is detected and has acceptable size.
        self.stable_count += 1

        progress = min(
            100,
            int(
                self.stable_count
                / self.STABLE_FRAMES
                * 100
            )
        )

        # Wait until face has remained stable.
        if self.stable_count < self.STABLE_FRAMES:
            return {
                "status": "HOLD_STILL",
                "pose": self.get_current_pose(),
                "progress": progress,
                "face_detected": True,
                "captured": False,
                "finished": False
            }

        # Cooldown prevents duplicate captures.
        now = time.time()

        if (
            now - self.last_capture_time
            < self.CAPTURE_COOLDOWN
        ):
            return {
                "status": "READY",
                "pose": self.get_current_pose(),
                "progress": 100,
                "face_detected": True,
                "captured": False,
                "finished": False
            }

        # Generate SFace embedding using aligned face.
        feature = self._extract_feature(
            frame,
            face
        )

        if feature is None:
            self.stable_count = 0

            return {
                "status": "ALIGNMENT_FAILED",
                "pose": self.get_current_pose(),
                "progress": 0,
                "face_detected": True,
                "captured": False,
                "finished": False
            }

        pose = self.get_current_pose()

        self.samples.append(
            {
                "pose": pose,
                "embedding": feature
            }
        )

        self.last_capture_time = now

        print(
            f"✅ Captured enrollment sample: {pose}"
        )

        # Move to next pose.
        self.current_pose_index += 1
        self.stable_count = 0

        if self.current_pose_index >= len(self.POSES):
            self.finished = True

            return {
                "status": "COMPLETE",
                "pose": None,
                "progress": 100,
                "face_detected": True,
                "captured": True,
                "finished": True
            }

        return {
            "status": "CAPTURED",
            "pose": self.get_current_pose(),
            "progress": 0,
            "face_detected": True,
            "captured": True,
            "finished": False
        }

    def _progress(self):
        if len(self.POSES) == 0:
            return 100

        return int(
            self.current_pose_index
            / len(self.POSES)
            * 100
        )

    def save(self, student_id):
        """
        Save all captured embeddings to face_samples.
        """

        if not student_id:
            raise ValueError(
                "Student ID is required."
            )

        if not self.samples:
            raise ValueError(
                "No face samples captured."
            )

        # Remove previous samples for this student.
        delete_student_samples(student_id)

        saved = 0

        for sample in self.samples:
            embedding = sample["embedding"]
            pose = sample["pose"]

            save_face_sample(
                student_id,
                embedding,
                pose
            )

            saved += 1

        print(
            f"✅ Saved {saved} face samples "
            f"for {student_id}"
        )

        return saved

    def close(self):
        if self.detector is not None:
            self.detector.close()
            self.detector = None

        print("✅ Face enrollment resources released.")
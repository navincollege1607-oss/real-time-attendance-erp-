import cv2
import os
import numpy as np


class FaceRecognizer:

    def __init__(self, model_path=None):

        if model_path is None:

            project_root = os.path.dirname(
                os.path.dirname(
                    os.path.abspath(__file__)
                )
            )

            model_path = os.path.join(
                project_root,
                "face_recognition_sface_2021dec.onnx"
            )

        if not os.path.exists(model_path):

            raise FileNotFoundError(
                f"SFace model not found:\n{model_path}"
            )

        self.recognizer = cv2.FaceRecognizerSF.create(
            model_path,
            ""
        )

        print("SFace recognizer loaded.")


    # ========================================================
    # GET FACE BOX
    # ========================================================

    def get_box(self, face):

        if isinstance(face, dict):

            box = face.get("box")

            if box is None or len(box) != 4:
                return None

            return tuple(
                int(v)
                for v in box
            )

        if isinstance(face, (tuple, list)):

            if len(face) == 4:

                return tuple(
                    int(v)
                    for v in face
                )

            if len(face) == 2:

                first = face[0]

                if (
                    isinstance(first, (tuple, list))
                    and len(first) == 4
                ):

                    return tuple(
                        int(v)
                        for v in first
                    )

        return None


    # ========================================================
    # GET KEYPOINTS
    # ========================================================

    def get_keypoints(self, face, image):

        if not isinstance(face, dict):
            return None

        keypoints = face.get("keypoints")

        if not keypoints:
            return None

        height, width = image.shape[:2]

        points = []

        for point in keypoints:

            if len(point) < 2:
                continue

            px = float(point[0])
            py = float(point[1])

            # MediaPipe normally gives normalized coordinates.
            if (
                0.0 <= px <= 1.0
                and
                0.0 <= py <= 1.0
            ):

                px *= width
                py *= height

            points.append(
                (px, py)
            )

        return points


    # ========================================================
    # ALIGN FACE
    # ========================================================

    def align_face(self, image, face):

        try:

            if image is None:
                return None

            box = self.get_box(face)

            if box is None:
                return None

            x, y, w, h = box

            height, width = image.shape[:2]

            # Keep box inside image.

            x = max(
                0,
                min(x, width - 1)
            )

            y = max(
                0,
                min(y, height - 1)
            )

            w = max(
                1,
                min(w, width - x)
            )

            h = max(
                1,
                min(h, height - y)
            )


            # =================================================
            # USE MEDIA PIPE KEYPOINTS
            # =================================================

            points = self.get_keypoints(
                face,
                image
            )


            if points is None or len(points) < 4:

                # Fallback when keypoints are unavailable.

                face_box = np.array(
                    [
                        x,
                        y,
                        w,
                        h
                    ],
                    dtype=np.float32
                )

                aligned = self.recognizer.alignCrop(
                    image,
                    face_box
                )

                return aligned


            # =================================================
            # KEYPOINT ORDER
            #
            # 0 = right eye
            # 1 = left eye
            # 2 = nose
            # 3 = mouth center
            # =================================================

            right_eye = np.array(
                points[0],
                dtype=np.float32
            )

            left_eye = np.array(
                points[1],
                dtype=np.float32
            )

            nose = np.array(
                points[2],
                dtype=np.float32
            )

            mouth_center = np.array(
                points[3],
                dtype=np.float32
            )


            # =================================================
            # EYE DIRECTION
            # =================================================

            eye_vector = (
                left_eye - right_eye
            )

            eye_distance = np.linalg.norm(
                eye_vector
            )

            if eye_distance < 1.0:
                return None


            eye_direction = (
                eye_vector / eye_distance
            )


            # =================================================
            # ESTIMATE MOUTH CORNERS
            # =================================================

            mouth_half_width = (
                eye_distance * 0.35
            )

            right_mouth = (
                mouth_center
                -
                eye_direction * mouth_half_width
            )

            left_mouth = (
                mouth_center
                +
                eye_direction * mouth_half_width
            )


            # =================================================
            # SFACE ALIGNMENT DATA
            # =================================================

            face_data = np.array(
                [
                    x,
                    y,
                    w,
                    h,

                    right_eye[0],
                    right_eye[1],

                    left_eye[0],
                    left_eye[1],

                    nose[0],
                    nose[1],

                    right_mouth[0],
                    right_mouth[1],

                    left_mouth[0],
                    left_mouth[1]
                ],
                dtype=np.float32
            )


            aligned_face = (
                self.recognizer.alignCrop(
                    image,
                    face_data
                )
            )


            if aligned_face is None:
                return None

            if aligned_face.size == 0:
                return None

            return aligned_face


        except Exception as error:

            print(
                "Face alignment error:",
                error
            )

            return None


    # ========================================================
    # GENERATE EMBEDDING
    # ========================================================

    def get_feature(self, face_image):

        if face_image is None:
            return None

        try:

            face_image = cv2.resize(
                face_image,
                (112, 112),
                interpolation=cv2.INTER_AREA
            )

            if face_image.dtype != np.uint8:

                face_image = np.clip(
                    face_image,
                    0,
                    255
                ).astype(
                    np.uint8
                )

            feature = self.recognizer.feature(
                face_image
            )

            if feature is None:
                return None

            feature = np.asarray(
                feature,
                dtype=np.float32
            )

            feature = feature.reshape(
                1,
                -1
            )

            return feature


        except Exception as error:

            print(
                "Feature generation error:",
                error
            )

            return None


    # ========================================================
    # COMPARE TWO EMBEDDINGS
    # ========================================================

    def compare(
        self,
        feature1,
        feature2
    ):

        if feature1 is None:
            return 0.0

        if feature2 is None:
            return 0.0

        try:

            feature1 = np.asarray(
                feature1,
                dtype=np.float32
            ).reshape(
                1,
                -1
            )

            feature2 = np.asarray(
                feature2,
                dtype=np.float32
            ).reshape(
                1,
                -1
            )

            score = self.recognizer.match(
                feature1,
                feature2,
                cv2.FaceRecognizerSF_FR_COSINE
            )

            return float(score)


        except Exception as error:

            print(
                "Face comparison error:",
                error
            )

            return 0.0
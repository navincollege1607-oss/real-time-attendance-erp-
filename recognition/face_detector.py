import cv2
import mediapipe as mp
import os


class FaceDetector:

    def __init__(self):

        # ====================================================
        # FIND PROJECT ROOT
        # ====================================================

        project_root = os.path.dirname(
            os.path.dirname(
                os.path.abspath(__file__)
            )
        )

        model_path = os.path.join(
            project_root,
            "blaze_face_short_range.tflite"
        )


        # ====================================================
        # CHECK MODEL
        # ====================================================

        if not os.path.exists(model_path):

            raise FileNotFoundError(
                f"❌ Face detection model not found:\n"
                f"{model_path}"
            )


        # ====================================================
        # MEDIAPIPE
        # ====================================================

        BaseOptions = mp.tasks.BaseOptions

        FaceDetectorClass = (
            mp.tasks.vision.FaceDetector
        )

        FaceDetectorOptions = (
            mp.tasks.vision.FaceDetectorOptions
        )


        options = FaceDetectorOptions(

            base_options=BaseOptions(
                model_asset_path=model_path
            ),

            min_detection_confidence=0.5
        )


        self.detector = (
            FaceDetectorClass.create_from_options(
                options
            )
        )


        print(
            "✅ MediaPipe face detector loaded."
        )


    # ========================================================
    # DETECT FACES
    # ========================================================

    def detect_faces(self, frame):

        if frame is None:

            return []


        height, width = frame.shape[:2]


        # ----------------------------------------------------
        # OpenCV BGR → RGB
        # ----------------------------------------------------

        rgb_frame = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB
        )


        # ----------------------------------------------------
        # MediaPipe image
        # ----------------------------------------------------

        mp_image = mp.Image(

            image_format=(
                mp.ImageFormat.SRGB
            ),

            data=rgb_frame
        )


        # ----------------------------------------------------
        # Detect
        # ----------------------------------------------------

        result = self.detector.detect(
            mp_image
        )


        faces = []


        # ====================================================
        # PROCESS DETECTIONS
        # ====================================================

        for detection in result.detections:

            box = detection.bounding_box


            x = int(
                box.origin_x
            )

            y = int(
                box.origin_y
            )

            w = int(
                box.width
            )

            h = int(
                box.height
            )


            # ------------------------------------------------
            # Keep coordinates inside frame
            # ------------------------------------------------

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
            # KEYPOINTS
            # =================================================

            keypoints = []


            if detection.keypoints:

                for keypoint in detection.keypoints:

                    keypoints.append(
                        (
                            float(keypoint.x),
                            float(keypoint.y)
                        )
                    )


            # =================================================
            # FACE OBJECT
            # =================================================

            faces.append(

                {
                    "box": (
                        x,
                        y,
                        w,
                        h
                    ),

                    "keypoints": keypoints
                }

            )


        return faces


    # ========================================================
    # CLOSE
    # ========================================================

    def close(self):

        if self.detector is not None:

            self.detector.close()

            self.detector = None
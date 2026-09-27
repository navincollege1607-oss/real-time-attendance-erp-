import cv2

from recognition.face_detector import FaceDetector


print()
print("======================================")
print("        FACE DETECTION TEST")
print("======================================")
print()


# ============================================================
# LOAD DETECTOR
# ============================================================

detector = FaceDetector()

print("✅ Detector loaded.")
print()


# ============================================================
# CAMERA
# ============================================================

camera = cv2.VideoCapture(0)

if not camera.isOpened():

    print("❌ Camera could not be opened.")

    detector.close()

    exit()


print("✅ Camera opened.")
print("Show your face to the camera.")
print("Press Q to close.")
print()


# ============================================================
# MAIN LOOP
# ============================================================

while True:

    success, frame = camera.read()

    if not success:

        print("❌ Could not read camera frame.")

        continue


    # Mirror camera
    frame = cv2.flip(
        frame,
        1
    )


    # ========================================================
    # DETECT FACES
    # ========================================================

    faces = detector.detect_faces(
        frame
    )


    # ========================================================
    # DISPLAY DETECTIONS
    # ========================================================

    for face in faces:

        # IMPORTANT:
        # FaceDetector returns a dictionary:
        #
        # {
        #     "box": (x, y, w, h),
        #     "keypoints": [...]
        # }
        #

        box = face.get("box")

        if box is None:

            continue


        x, y, w, h = box


        x = int(x)
        y = int(y)
        w = int(w)
        h = int(h)


        # ----------------------------------------------------
        # Draw face corners
        # ----------------------------------------------------

        length = 25
        thickness = 2

        color = (
            0,
            255,
            0
        )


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


        # ----------------------------------------------------
        # Label
        # ----------------------------------------------------

        cv2.putText(
            frame,
            "FACE DETECTED",
            (
                x,
                max(
                    30,
                    y - 10
                )
            ),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            color,
            2
        )


    # ========================================================
    # FACE COUNT
    # ========================================================

    cv2.putText(
        frame,
        f"Faces detected: {len(faces)}",
        (20, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (
            255,
            255,
            255
        ),
        2
    )


    # ========================================================
    # SHOW CAMERA
    # ========================================================

    cv2.imshow(
        "Face Detection Test",
        frame
    )


    # ========================================================
    # QUIT
    # ========================================================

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
print("======================================")
print("       FACE DETECTION TEST COMPLETE")
print("======================================")
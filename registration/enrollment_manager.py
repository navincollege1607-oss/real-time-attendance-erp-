from registration.face_enrollment import FaceEnrollment


class EnrollmentManager:

    def __init__(self):
        self.sessions = {}

    def start(self, session_id):

        enrollment = FaceEnrollment()

        self.sessions[session_id] = enrollment

        return enrollment

    def get(self, session_id):

        return self.sessions.get(
            session_id
        )

    def remove(self, session_id):

        enrollment = self.sessions.pop(
            session_id,
            None
        )

        if enrollment:
            enrollment.close()


enrollment_manager = EnrollmentManager()
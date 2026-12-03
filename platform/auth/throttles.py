from shared.throttles import OptionalScopedRateThrottle


class FaceLoginRateThrottle(OptionalScopedRateThrottle):
    scope = "face_login"


class FaceEnrollRateThrottle(OptionalScopedRateThrottle):
    scope = "face_enroll"


class LoginRateThrottle(OptionalScopedRateThrottle):
    scope = "login"


class PasswordResetRateThrottle(OptionalScopedRateThrottle):
    scope = "password_reset"

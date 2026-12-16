class ApiError(Exception):
    """Base class. The exception handler turns it into a JSON response."""

    status_code = 500
    default_message = "Server error"

    def __init__(self, message=None):
        super().__init__(message or self.default_message)


class InvalidImageError(ApiError):
    status_code = 400
    default_message = "The file is not a valid image"


class NoPlateFoundError(ApiError):
    status_code = 422
    default_message = "No plate number could be read. Retake the photo or try another one."


class OcrUnavailableError(ApiError):
    status_code = 503
    default_message = "OCR engine is not available"
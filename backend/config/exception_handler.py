from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

from plates.exceptions import ApiError


def api_exception_handler(exc, context):
    # our own errors: each one carries its status code
    if isinstance(exc, ApiError):
        return Response({"message": str(exc)}, status=exc.status_code)

    # serializer validation errors
    if isinstance(exc, ValidationError):
        return Response(
            {"message": "Validation failed", "errors": exc.detail},
            status=400,
        )

    # everything else DRF knows about (404, 405, 415...), normalized to "message"
    response = exception_handler(exc, context)
    if response is not None and isinstance(response.data, dict) and "detail" in response.data:
        response.data = {"message": str(response.data["detail"])}
    return response
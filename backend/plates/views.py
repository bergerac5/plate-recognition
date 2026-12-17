from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .pagination import ScanPagination
from .selectors import scan_get, scan_list
from .serializers import (
    PlateUpdateSerializer,
    ScanDeleteResponseSerializer,
    ScanDetailResponseSerializer,
    ScanFilterSerializer,
    ScanInputSerializer,
    ScanListResponseSerializer,
    ScanOutputSerializer,
)

from drf_spectacular.utils import (
    extend_schema,
    OpenApiParameter,
    OpenApiResponse,
)

from .services import scan_create, scan_delete, scan_update_plate


def _out(scan, request):
    return ScanOutputSerializer(scan, context={"request": request}).data


class ScanListCreateApi(APIView):
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        operation_id="list_plate_scans",
        summary="List plate scans",
        description="""
        Retrieve a paginated list of plate scan records.

        Supports searching, filtering by correction status,
        filtering by date range, and ordering.

        Pagination is controlled using page and page_size.
        """,
        parameters=[
            OpenApiParameter(
                name="search",
                type=str,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Search by recognized or original plate text.",
            ),
            OpenApiParameter(
                name="corrected",
                type=str,
                location=OpenApiParameter.QUERY,
                enum=["true", "false"],
                required=False,
                description="Filter scans by whether the plate number was corrected.",
            ),
            OpenApiParameter(
                name="date_from",
                type=str,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Filter scans created on or after this date (YYYY-MM-DD).",
            ),
            OpenApiParameter(
                name="date_to",
                type=str,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Filter scans created on or before this date (YYYY-MM-DD).",
            ),
            OpenApiParameter(
                name="ordering",
                type=str,
                location=OpenApiParameter.QUERY,
                enum=["newest", "oldest"],
                required=False,
                description="Order scans by creation date. Defaults to newest.",
            ),
            OpenApiParameter(
                name="page",
                type=int,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Page number. Defaults to 1.",
            ),
            OpenApiParameter(
                name="page_size",
                type=int,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Number of records per page. Maximum: 50.",
            ),
        ],
        responses={
            200: ScanListResponseSerializer,
            400: OpenApiResponse(description="Invalid query parameters"),
        },
        tags=["Plate Scans"],
    )
    def get(self, request):
        filters = ScanFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)

        paginator = ScanPagination()
        page = paginator.paginate_queryset(
            scan_list(**filters.validated_data),
            request,
            view=self,
        )

        data = ScanOutputSerializer(
            page,
            many=True,
            context={"request": request},
        ).data

        return paginator.get_paginated_response(data)

    @extend_schema(
        operation_id="create_plate_scan",
        summary="Create a plate scan",
        description="""
        Upload a vehicle image for license plate recognition.

        The system processes the uploaded image using OCR
        and attempts to extract the license plate number.

        Supported formats: JPG, JPEG, PNG, BMP.
        Maximum image size: 8 MB.
        """,
        request=ScanInputSerializer,
        responses={
            201: ScanDetailResponseSerializer,
            400: OpenApiResponse(description="Invalid image or validation error"),
        },
        tags=["Plate Scans"],
    )
    def post(self, request):
        serializer = ScanInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        scan = scan_create(
            image=serializer.validated_data["image"]
        )

        return Response(
            {
                "message": "Plate scan detected successfully",
                "plate_number": scan.plate_number,
                "data": _out(scan, request),
            },
            status=status.HTTP_201_CREATED,
        )


class ScanDetailApi(APIView):
    @extend_schema(
        operation_id="retrieve_plate_scan",
        summary="Retrieve a plate scan",
        description="""
        Retrieve the details of a specific plate scan using its ID.

        The response includes the uploaded image, original OCR text,
        recognized plate number, correction status, and creation date.
        """,
        responses={
            200: OpenApiResponse(
                description="Plate scan retrieved successfully."
            ),
            404: OpenApiResponse(
                description="Plate scan with the specified ID was not found."
            ),
        },
        tags=["Plate Scans"],
    )
    def get(self, request, scan_id):
        scan = scan_get(scan_id=scan_id)
        return Response({
            "message": "Scan retrieved successfully",
            "plate_number": scan.plate_number,
            "data": _out(scan, request),
        })


    @extend_schema(
        operation_id="update_plate_number",
        summary="Correct a plate number",
        description="""
        Correct the recognized license plate number for an existing scan.

        The supplied plate number is validated, converted to uppercase,
        and saved.

        The system also updates the is_corrected field based on
        whether the corrected value differs from the original OCR text.
        """,
        request=PlateUpdateSerializer,
        responses={
            200: ScanDetailResponseSerializer,
        400: OpenApiResponse(description="Invalid plate number"),
        404: OpenApiResponse(description="Scan not found"),
        },
        tags=["Plate Scans"],
    )
    def patch(self, request, scan_id):
        scan = scan_get(scan_id=scan_id)
        serializer = PlateUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        scan = scan_update_plate(scan=scan, **serializer.validated_data)
        return Response({
            "message": "Plate number updated successfully",
            "plate_number": scan.plate_number,
            "data": _out(scan, request),
        })


    @extend_schema(
        operation_id="delete_plate_scan",
        summary="Delete a plate scan",
        description="""
        Delete an existing plate scan using its ID.

        This operation removes the scan record and its
        associated uploaded image from storage.

        This action cannot be undone.
        """,
        responses={
            200: ScanDeleteResponseSerializer,
            404: OpenApiResponse(description="Scan not found"),
        },
        tags=["Plate Scans"],
    )
    def delete(self, request, scan_id):
        scan = scan_get(scan_id=scan_id)
        plate_number = scan.plate_number
        scan_delete(scan=scan)
        return Response({"message": "Scan deleted successfully", "plate_number": plate_number})
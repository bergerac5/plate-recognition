from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .pagination import ScanPagination
from .selectors import scan_get, scan_list
from .serializers import (
    PlateUpdateSerializer,
    ScanFilterSerializer,
    ScanInputSerializer,
    ScanOutputSerializer,
)
from .services import scan_create, scan_delete, scan_update_plate


def _out(scan, request):
    return ScanOutputSerializer(scan, context={"request": request}).data


class ScanListCreateApi(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        filters = ScanFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)

        paginator = ScanPagination()
        page = paginator.paginate_queryset(
            scan_list(**filters.validated_data), request, view=self
        )
        data = ScanOutputSerializer(page, many=True, context={"request": request}).data
        return paginator.get_paginated_response(data)

    def post(self, request):
        serializer = ScanInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        scan = scan_create(image=serializer.validated_data["image"])
        return Response(
            {
                "message": "Plate scan detected successfully",
                "plate_number": scan.plate_number,
                "data": _out(scan, request),
            },
            status=status.HTTP_201_CREATED,
        )


class ScanDetailApi(APIView):
    def get(self, request, scan_id):
        scan = scan_get(scan_id=scan_id)
        return Response({
            "message": "Scan retrieved successfully",
            "plate_number": scan.plate_number,
            "data": _out(scan, request),
        })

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

    def delete(self, request, scan_id):
        scan = scan_get(scan_id=scan_id)
        plate_number = scan.plate_number
        scan_delete(scan=scan)
        return Response({"message": "Scan deleted successfully", "plate_number": plate_number})
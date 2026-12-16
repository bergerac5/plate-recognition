from django.urls import path

from .views import ScanDetailApi, ScanListCreateApi

urlpatterns = [
    path("", ScanListCreateApi.as_view(), name="scan-list-create"),
    path("<int:scan_id>/", ScanDetailApi.as_view(), name="scan-detail"),
]
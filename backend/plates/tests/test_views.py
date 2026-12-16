import io
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APITestCase

from plates.models import PlateScan

def fake_image():
    buf = io.BytesIO()
    Image.new("RGB", (200, 80), "white").save(buf, format="JPEG")
    return SimpleUploadedFile("plate.jpg", buf.getvalue(), content_type="image/jpeg")


class PlateApiTests(APITestCase):
    url = "/api/v1/plates/"

    @patch("plates.services.recognize_plate", return_value=("RAB 123 C", 91.0))
    def test_scan_and_correct(self, _ocr):
        res = self.client.post(self.url, {"image": fake_image()}, format="multipart")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["plate_number"], "RAB 123 C")

        scan_id = res.json()["id"]
        res = self.client.patch(f"{self.url}{scan_id}/", {"plate_number": "rad 456 b"}, format="json")
        self.assertEqual(res.json()["plate_number"], "RAD 456 B")
        self.assertTrue(res.json()["is_corrected"])

    @patch("plates.services.recognize_plate", return_value=("", 0.0))
    def test_no_text_returns_422(self, _ocr):
        res = self.client.post(self.url, {"image": fake_image()}, format="multipart")
        self.assertEqual(res.status_code, 422)

    def test_non_image_returns_400(self):
        bad = SimpleUploadedFile("x.txt", b"hello", content_type="text/plain")
        res = self.client.post(self.url, {"image": bad}, format="multipart")
        self.assertEqual(res.status_code, 400)

class ScanListTests(APITestCase):
    url = "/api/plates/"

    def setUp(self):
        for i in range(25):
            PlateScan.objects.create(
                image=f"plates/t{i}.jpg",
                raw_text=f"RAB {100 + i} C",
                plate_number=f"RAB {100 + i} C",
                confidence=50 + i,
                is_corrected=(i % 5 == 0),
            )

    def test_pagination(self):
        body = self.client.get(self.url, {"page_size": 10, "page": 3}).json()
        self.assertEqual(body["count"], 25)
        self.assertEqual(body["total_pages"], 3)
        self.assertEqual(len(body["data"]), 5)

    def test_search_ignores_spaces(self):
        body = self.client.get(self.url, {"search": "RAB110C"}).json()
        self.assertEqual(body["count"], 1)

    def test_corrected_and_confidence(self):
        body = self.client.get(self.url, {"corrected": "true", "min_confidence": 60}).json()
        self.assertEqual(body["count"], 3)

    def test_bad_date_range(self):
        res = self.client.get(self.url, {"date_from": "2026-12-20", "date_to": "2026-12-01"})
        self.assertEqual(res.status_code, 400)

    def test_invalid_page(self):
        self.assertEqual(self.client.get(self.url, {"page": 99}).status_code, 404)
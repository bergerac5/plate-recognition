from django.db import transaction

from .exceptions import NoPlateFoundError
from .models import PlateScan
from .ocr import recognize_plate


def scan_create(*, image) -> PlateScan:
    data = image.read()
    image.seek(0)
    text, confidence = recognize_plate(data)
    if not text:
        raise NoPlateFoundError("No plate number could be read. Retake the photo or try another one.")
    return PlateScan.objects.create(
        image=image, raw_text=text, plate_number=text, confidence=confidence
    )


@transaction.atomic
def scan_update_plate(*, scan: PlateScan, plate_number: str) -> PlateScan:
    scan.plate_number = " ".join(plate_number.upper().split())
    scan.is_corrected = scan.plate_number != scan.raw_text
    scan.save(update_fields=["plate_number", "is_corrected"])
    return scan


def scan_delete(*, scan: PlateScan) -> None:
    scan.image.delete(save=False)
    scan.delete()
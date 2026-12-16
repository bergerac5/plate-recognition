from django.db import models

# Create your models here.
class PlateScan(models.Model):
    image = models.ImageField(upload_to="plates/%Y/%m/")
    raw_text = models.CharField(max_length=100, blank=True)      # what OCR returned
    plate_number = models.CharField(max_length=20, blank=True)   # what the user sees/edits
    is_corrected = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.plate_number or f"Scan {self.pk}"

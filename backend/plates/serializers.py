from rest_framework import serializers

from .models import PlateScan

MAX_IMAGE_MB = 8
ALLOWED_EXTENSIONS = (".jpg", ".jpeg", ".png", ".bmp")
ALLOWED_FORMATS = {"JPEG", "PNG", "BMP"}  # what Pillow detects from the file content
FORMAT_MESSAGE = "Improper file format. Only JPG, JPEG, PNG and BMP images are allowed."

ORDERING_CHOICES = ["newest", "oldest"]


class ScanInputSerializer(serializers.Serializer):
    image = serializers.ImageField(
        error_messages={
            "required": "Please upload an image file.",
            "invalid": FORMAT_MESSAGE,
            "empty": "The uploaded file is empty.",
        }
    )

    def validate_image(self, value):
        if value.size > MAX_IMAGE_MB * 1024 * 1024:
            raise serializers.ValidationError(f"Image must be under {MAX_IMAGE_MB} MB.")

        if not value.name.lower().endswith(ALLOWED_EXTENSIONS):
            raise serializers.ValidationError(FORMAT_MESSAGE)

        if value.image.format not in ALLOWED_FORMATS:
            raise serializers.ValidationError(FORMAT_MESSAGE)

        return value


class PlateUpdateSerializer(serializers.Serializer):
    plate_number = serializers.RegexField(
        r"^[A-Za-z0-9 \-]{1,20}$",
        error_messages={"invalid": "Use only letters, numbers, spaces and dashes"},
    )


class ScanOutputSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlateScan
        fields = [
            "id", "image", "raw_text", "plate_number",
            "is_corrected", "created_at",
        ]


class ScanFilterSerializer(serializers.Serializer):
    search = serializers.CharField(required=False, allow_blank=True, max_length=20)
    corrected = serializers.ChoiceField(choices=["true", "false"], required=False)
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)
    ordering = serializers.ChoiceField(choices=ORDERING_CHOICES, default="newest")

    def validate(self, attrs):
        start, end = attrs.get("date_from"), attrs.get("date_to")
        if start and end and start > end:
            raise serializers.ValidationError("'From' date must not be after 'To' date")
        if "corrected" in attrs:
            attrs["corrected"] = attrs["corrected"] == "true"
        return attrs
    
class ScanDetailResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    plate_number = serializers.CharField()
    data = ScanOutputSerializer()


class ScanListResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    count = serializers.IntegerField()
    page = serializers.IntegerField()
    page_size = serializers.IntegerField()
    total_pages = serializers.IntegerField()
    next = serializers.BooleanField()
    previous = serializers.BooleanField()
    data = ScanOutputSerializer(many=True)


class ScanDeleteResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    plate_number = serializers.CharField()
# Plate Recognition Django API

Django REST API for uploading vehicle plate images, extracting registration numbers with OpenCV and Tesseract OCR, and managing plate scans in PostgreSQL.

## Features

- Plate image upload and validation
- OCR plate detection
- Search, filtering, ordering, and pagination
- Scan retrieval, correction, and deletion
- PostgreSQL storage and local media file storage

## Technology

- Django 6.1
- Django REST Framework
- PostgreSQL
- OpenCV
- Tesseract OCR
- Pillow
- django-cors-headers
- python-dotenv

## Project Structure

```text
backend/
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── exception_handler.py
├── plates/
│   ├── migrations/
│   ├── tests/
│   ├── models.py
│   ├── ocr.py
│   ├── selectors.py
│   ├── serializers.py
│   ├── services.py
│   ├── views.py
│   └── urls.py
├── media/
├── manage.py
├── requirements.txt
└── .env.example
```

## Requirements

- Python 3.12+
- PostgreSQL
- Tesseract OCR

## Setup

```powershell
cd backend
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create a PostgreSQL database:

```sql
CREATE DATABASE plate_reader;
```

Copy the environment example:

```powershell
Copy-Item .env.example .env
```

Configure `backend/.env`:

```dotenv
DB_HOST=localhost
DB_PORT=5432
DB_NAME=plate_reader
DB_USER=postgres
DB_PASSWORD=your_password
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
```

`TESSERACT_CMD` can be blank when Tesseract is available on `PATH`.

Apply migrations and start the server:

```powershell
python manage.py migrate
python manage.py runserver
```

API: `http://127.0.0.1:8000/api/plates/`  
Admin: `http://127.0.0.1:8000/admin/`

## API

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/plates/` | List scans |
| `POST` | `/api/plates/` | Upload and recognize an image |
| `GET` | `/api/plates/{id}/` | Retrieve a scan |
| `PATCH` | `/api/plates/{id}/` | Correct a plate number |
| `DELETE` | `/api/plates/{id}/` | Delete a scan and image |

Upload an image:

```powershell
curl.exe -F "image=@..\test-images\plate.jpg" http://127.0.0.1:8000/api/plates/
```

Supported formats are JPG, JPEG, PNG, and BMP. Maximum upload size is 8 MB.

Filter scans:

```text
/api/plates/?page=1&page_size=10&search=RAB&corrected=true&min_confidence=60&ordering=newest
```

Available filters:

- `search`
- `corrected=true|false`
- `min_confidence`
- `date_from=YYYY-MM-DD`
- `date_to=YYYY-MM-DD`
- `ordering=newest|oldest|confidence_high|confidence_low`
- `page`
- `page_size`

Update a plate:

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/plates/1/" `
  -Method Patch `
  -ContentType "application/json" `
  -Body '{"plate_number":"RAB 123 C"}'
```

## OCR

The backend:

1. Validates and decodes the image.
2. Detects plate-shaped regions with OpenCV.
3. Tests multiple image thresholds and Tesseract modes.
4. Scores and ranks recognized text.
5. Stores raw OCR text and the editable plate number.

OCR accuracy is not guaranteed. Users can correct recognized results.

## Database Model

`PlateScan` stores:

- Original image
- Raw OCR text
- Visible/corrected plate number
- OCR confidence
- Correction status
- Creation timestamp

Uploaded images are saved under `media/plates/YYYY/MM/`.

## Testing

```powershell
python manage.py test
python manage.py check
```

## Troubleshooting

- **PostgreSQL connection error:** Verify database credentials and that PostgreSQL is running.
- **Tesseract not found:** Install Tesseract and set `TESSERACT_CMD`.
- **CORS error:** Add the frontend origin to `CORS_ALLOWED_ORIGINS`.
- **Upload rejected:** Use JPG, JPEG, PNG, or BMP and stay below 8 MB.

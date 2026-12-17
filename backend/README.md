# Plate Recognition Django API

The Django REST API for the Plate Recognition project validates vehicle plate images, recognizes registration numbers with OpenCV and Tesseract OCR, and stores scan records in PostgreSQL.

The API is consumed by the React frontend in `../frontend/`. It is not a standalone image-processing demo: it provides scan creation, history, filtering, correction, retrieval, and deletion.

## Technology

- Python 3.12+
- Django 6.1
- Django REST Framework
- drf-spectacular
- PostgreSQL
- OpenCV
- Tesseract OCR
- Pillow
- django-cors-headers
- python-dotenv

## Features

- Upload and validate JPG, JPEG, PNG, and BMP images
- Detect plate-shaped regions and recognize text
- Store raw OCR text and the user-visible plate number
- Track whether a plate number was corrected
- Search, filter, order, and paginate scan history
- Retrieve, update, and delete individual scans
- Generate an OpenAPI 3.0 schema and Swagger/ReDoc documentation

## Project Structure

```text
backend/
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── exception_handler.py
│   └── wsgi.py
├── plates/
│   ├── migrations/
│   ├── tests/
│   ├── models.py
│   ├── ocr.py
│   ├── pagination.py
│   ├── selectors.py
│   ├── serializers.py
│   ├── services.py
│   ├── exceptions.py
│   ├── views.py
│   └── urls.py
├── media/
├── .env.example
├── manage.py
├── requirements.txt
└── schema.yml
```

## Prerequisites

- Python 3.12 or newer
- PostgreSQL
- Tesseract OCR
- A PostgreSQL database named `plate_reader`, or your own equivalent database name

On Windows, Tesseract is commonly installed at:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

## Setup

From the repository root:

```powershell
cd backend
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Create the PostgreSQL database:

```sql
CREATE DATABASE plate_reader;
```

Create and configure the environment file:

```powershell
Copy-Item .env.example .env
```

Configure `backend/.env`:

```dotenv
DB_HOST=localhost
DB_PORT=5432
DB_NAME=plate_reader
DB_USER=your_postgres_username
DB_PASSWORD=your_postgres_password
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
```

`TESSERACT_CMD` may be blank when Tesseract is available on `PATH`.

Apply migrations and start Django:

```powershell
python manage.py migrate
python manage.py runserver
```

## Service URLs

| Service | URL |
|---|---|
| Plate API | `http://127.0.0.1:8000/api/plates/` |
| Swagger UI | `http://127.0.0.1:8000/api/docs/` |
| ReDoc | `http://127.0.0.1:8000/api/redoc/` |
| OpenAPI schema | `http://127.0.0.1:8000/api/schema/` |
| Django admin | `http://127.0.0.1:8000/admin/` |

The static OpenAPI document is also stored in `backend/schema.yml`.

## API

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/plates/` | List scans with pagination and filters |
| `POST` | `/api/plates/` | Upload and recognize an image |
| `GET` | `/api/plates/{id}/` | Retrieve a scan |
| `PATCH` | `/api/plates/{id}/` | Correct a plate number |
| `DELETE` | `/api/plates/{id}/` | Delete a scan and its image |

### Upload an image

```powershell
curl.exe -F "image=@..\test-images\plate.jpg" http://127.0.0.1:8000/api/plates/
```

Supported formats are JPG, JPEG, PNG, and BMP. The maximum upload size is 8 MB.

A successful upload returns HTTP `201` with the detected plate number and a nested `data` object containing the scan.

### List and filter scans

```text
/api/plates/?page=1&page_size=10&search=RAB&corrected=true&ordering=newest
```

| Parameter | Values | Description |
|---|---|---|
| `search` | text | Searches visible and raw OCR plate text |
| `corrected` | `true`, `false` | Filters by correction status |
| `date_from` | `YYYY-MM-DD` | Includes scans created on or after the date |
| `date_to` | `YYYY-MM-DD` | Includes scans created on or before the date |
| `ordering` | `newest`, `oldest` | Orders by creation timestamp |
| `page` | integer | Page number |
| `page_size` | integer, maximum 50 | Records per page |

The list response contains `count`, `page`, `page_size`, `total_pages`, `next`, `previous`, and `data`.

### Correct a plate

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/plates/1/" `
  -Method Patch `
  -ContentType "application/json" `
  -Body '{"plate_number":"RAB 123 C"}'
```

Plate numbers may contain letters, numbers, spaces, and dashes, with a maximum length of 20 characters. The API normalizes the saved value to uppercase and marks it corrected when it differs from the raw OCR text.

## OCR Behavior

The OCR pipeline:

1. Validates the image format and size.
2. Decodes and scales large images.
3. Detects plate-shaped regions with OpenCV.
4. Tries thresholding and Tesseract OCR modes.
5. Scores and ranks recognized text.
6. Stores the raw OCR text and the editable plate number.

OCR accuracy is not guaranteed. Users can correct recognized results from the API or the frontend.

## Database Model

`PlateScan` stores:

- Original uploaded image
- Raw OCR text
- Visible/corrected plate number
- Correction status
- Creation timestamp

Uploaded images are saved under `media/plates/YYYY/MM/`.

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `DB_HOST` | Yes | PostgreSQL host |
| `DB_PORT` | Yes | PostgreSQL port |
| `DB_NAME` | Yes | PostgreSQL database name |
| `DB_USER` | Yes | PostgreSQL user |
| `DB_PASSWORD` | Yes | PostgreSQL password |
| `TESSERACT_CMD` | No | Full path to the Tesseract executable |

## Testing

Run the Django checks and test suite:

```powershell
python manage.py check
python manage.py test
python manage.py makemigrations --check --dry-run
```

Validate and regenerate the OpenAPI document:

```powershell
python manage.py spectacular --file schema.yml --validate
```

## Troubleshooting

- **PostgreSQL connection error:** Verify PostgreSQL is running and every `DB_*` environment variable is correct.
- **Tesseract not found:** Install Tesseract and set `TESSERACT_CMD`, or add Tesseract to `PATH`.
- **CORS error:** Add the frontend origin to `CORS_ALLOWED_ORIGINS` in `config/settings.py`.
- **Upload rejected:** Use JPG, JPEG, PNG, or BMP and keep the file under 8 MB.
- **Invalid API response:** Verify the frontend is using `http://127.0.0.1:8000/api` and Django is running.

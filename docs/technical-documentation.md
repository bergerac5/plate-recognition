# Plate Recognition Technical Documentation

## Contents

1. [What the system does](#1-what-the-system-does)
2. [How the system is designed](#2-how-the-system-is-designed)
3. [How the architecture works](#3-how-the-architecture-works)
4. [How components communicate](#4-how-components-communicate)
5. [Installation and configuration](#5-installation-and-configuration)
6. [API usage](#6-api-usage)
7. [Troubleshooting](#7-troubleshooting)
8. [Database design](#8-database-design)
9. [OCR processing](#9-ocr-processing)
10. [Error handling](#10-error-handling)
11. [Security and deployment](#11-security-and-deployment)

## 1. What the System Does

Plate Recognition is a full-stack application for vehicle registration plate recognition.

Users can:

- Open a camera or upload a JPG, JPEG, PNG, or BMP image.
- Send the image to the Django REST API.
- Detect the plate region and extract registration text using OpenCV and Tesseract OCR.
- Store the source image and OCR result in PostgreSQL.
- Review the OCR text and manually correct it.
- Search, filter, sort, paginate, copy, edit, or delete saved scans.

The system does not guarantee OCR accuracy. It is designed to support manual review and correction of recognition results.

## 2. How the System Is Designed

The system uses a client-server architecture:

- **Frontend:** React application that provides the user interface and maintains UI state with Redux Toolkit.
- **Backend:** Django and Django REST Framework API with drf-spectacular for OpenAPI documentation.
- **OCR engine:** OpenCV finds candidate plate regions and Tesseract converts image text to characters.
- **Database:** PostgreSQL stores scan metadata and plate values.
- **Storage:** Django local media storage stores uploaded source images.

Each Django operation follows a separation of responsibilities:

- Views accept HTTP requests and return HTTP responses.
- Serializers validate input and define output fields.
- Services perform scan creation, correction, and deletion operations.
- Selectors perform database queries and filtering.
- The OCR module performs image analysis and text recognition.
- The exception handler converts application errors into JSON responses.

## 3. How the Architecture Works

```text
Browser / React frontend
        |
        | Camera image or uploaded file
        v
Redux scan workflow
        |
        | HTTP multipart or JSON request
        v
Django REST API
        |
        +--> Serializers validate the request
        +--> OCR service processes the image
        +--> PostgreSQL stores scan records
        +--> Media storage stores source images
        |
        | JSON response
        v
React Redux state and UI
```

The frontend and backend communicate independently. The frontend calls the API using `VITE_API_URL`, while the backend does not directly render the React interface.

## 4. How Components Communicate

### Frontend to backend

The frontend uses the Fetch API through `frontend/src/api/plates.js`.

| Operation | HTTP method | Request type |
|---|---|---|
| Create scan | `POST` | `multipart/form-data` |
| List scans | `GET` | URL query parameters |
| Retrieve scan | `GET` | URL path parameter |
| Correct scan | `PATCH` | `application/json` |
| Delete scan | `DELETE` | URL path parameter |

The API response is parsed and validated in the frontend with Zod schemas.

### Backend processing

For a scan request:

1. Django routes the request to `ScanListCreateApi`.
2. `ScanInputSerializer` validates the image.
3. `scan_create()` sends the image bytes to `recognize_plate()`.
4. Tesseract produces the plate text.
5. `PlateScan.objects.create()` saves the scan.
6. `ScanOutputSerializer` returns the stored fields.

For a list request:

1. `ScanFilterSerializer` validates query parameters.
2. `scan_list()` builds the database query.
3. `ScanPagination` prepares the requested page.
4. `ScanOutputSerializer` serializes each scan.
5. Django REST Framework returns JSON.

### Backend to database and storage

- PostgreSQL stores metadata and plate text.
- Django media storage stores the uploaded image under `media/plates/YYYY/MM/`.
- API image fields return media URLs that point to the stored source image.

## 5. Installation and Configuration

### Prerequisites

- Python 3.12 or newer
- PostgreSQL
- Tesseract OCR
- Node.js 20 or newer
- npm

### Backend setup

```powershell
cd backend
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Create a PostgreSQL database:

```sql
CREATE DATABASE plate_reader;
```

Copy the environment template:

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

`TESSERACT_CMD` may be blank if Tesseract is available on `PATH`.

Apply migrations and start Django:

```powershell
python manage.py migrate
python manage.py runserver
```

### Frontend setup

```powershell
cd frontend
npm ci
```

Create `frontend/.env`:

```dotenv
VITE_API_URL=http://127.0.0.1:8000/api
```

Start Vite:

```powershell
npm run dev
```

Restart Vite after changing `VITE_API_URL`.

## 6. API Usage

Base URL:

```text
http://127.0.0.1:8000
```

Development documentation routes:

| Resource | URL |
|---|---|
| Swagger UI | `http://127.0.0.1:8000/api/docs/` |
| ReDoc | `http://127.0.0.1:8000/api/redoc/` |
| OpenAPI 3.0 JSON schema | `http://127.0.0.1:8000/api/schema/` |

The repository also contains `backend/schema.yml`, generated with:

```powershell
python manage.py spectacular --file schema.yml --validate
```

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/plates/` | List paginated scans |
| `POST` | `/api/plates/` | Upload and recognize an image |
| `GET` | `/api/plates/{scan_id}/` | Retrieve a scan |
| `PATCH` | `/api/plates/{scan_id}/` | Correct a plate number |
| `DELETE` | `/api/plates/{scan_id}/` | Delete a scan |

Create a scan:

```powershell
curl.exe -F "image=@test-images\plate.jpg" http://127.0.0.1:8000/api/plates/
```

Supported image formats:

- JPG
- JPEG
- PNG
- BMP

Maximum image size: 8 MB.

List and filter:

```text
GET /api/plates/?page=1&page_size=10&search=RAB&corrected=true&ordering=newest
```

Available parameters:

- `search`
- `corrected=true|false`
- `date_from=YYYY-MM-DD`
- `date_to=YYYY-MM-DD`
- `ordering=newest|oldest`
- `page`
- `page_size`

Update a scan:

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/plates/1/" `
  -Method Patch `
  -ContentType "application/json" `
  -Body '{"plate_number":"RAB 123 C"}'
```

Delete a scan:

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/plates/1/" `
  -Method Delete
```

## 7. Troubleshooting

### Backend will not start

- Confirm PostgreSQL is running.
- Confirm `backend/.env` exists.
- Verify database host, port, name, username, and password.
- Run `python manage.py check`.
- Apply migrations with `python manage.py migrate`.

### Frontend cannot reach the API

- Confirm Django is running on port 8000.
- Confirm `VITE_API_URL=http://127.0.0.1:8000/api`.
- Restart Vite after changing `.env`.
- Add the frontend origin to `CORS_ALLOWED_ORIGINS`.

### Tesseract was not found

- Install Tesseract OCR.
- Set `TESSERACT_CMD` to the exact executable path.
- Restart Django after changing `.env`.
- On Linux or macOS, confirm Tesseract is available on `PATH`.

### OCR cannot recognize a plate

- Check that the plate is visible and well lit.
- Remove motion blur or strong glare.
- Retry with a closer and less-compressed image.
- Use JPG, JPEG, PNG, or BMP and remain below 8 MB.
- OCR may still require manual correction.

### Uploads are rejected

- Confirm the field name is `image`.
- Use a supported extension.
- Use a valid image with a supported Pillow format.
- Confirm the file is no larger than 8 MB.

### PostgreSQL connection errors

- Confirm the database exists.
- Confirm PostgreSQL accepts local TCP or configured host connections.
- Verify credentials.
- Check `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD`.

### Camera is unavailable

- Allow camera permission in the browser.
- Use HTTPS or `localhost`.
- Verify that the browser supports `getUserMedia`.

### React Router routes return 404 after deployment

- Configure the static host to return `index.html` for unknown application routes.
- Set `VITE_API_URL` to the deployed API URL before building the frontend.

## 8. Database Design

### PlateScan

| Field | Django type | Description |
|---|---|---|
| `id` | `BigAutoField` | Primary key |
| `image` | `ImageField` | Original upload under `plates/%Y/%m/` |
| `raw_text` | `CharField(100)` | Original text returned by OCR |
| `plate_number` | `CharField(20)` | User-visible plate number |
| `is_corrected` | `BooleanField` | Indicates that plate text differs from OCR |
| `created_at` | `DateTimeField` | Automatic creation timestamp |

The model defaults to newest-first ordering:

```python
ordering = ["-created_at"]
```

## API Base and Routes

Base URL:

```text
http://127.0.0.1:8000
```

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/plates/` | List scans |
| `POST` | `/api/plates/` | Create a scan |
| `GET` | `/api/plates/{scan_id}/` | Retrieve a scan |
| `PATCH` | `/api/plates/{scan_id}/` | Correct a plate number |
| `DELETE` | `/api/plates/{scan_id}/` | Delete a scan |
| `GET` | `/admin/` | Django administration |

## Scan Creation Flow

1. The frontend sends an image as `multipart/form-data`.
2. `ScanInputSerializer` validates the image field.
3. The backend verifies the extension and Pillow format.
4. The backend verifies the file size is no larger than 8 MB.
5. `scan_create()` reads the image bytes and invokes `recognize_plate()`.
6. OCR candidates are evaluated.
7. A `422` response is returned when no suitable plate text is found.
8. A successful result creates a `PlateScan` record.
9. The API stores the original image and returns the OCR result.

Create request:

```http
POST /api/plates/
Content-Type: multipart/form-data
```

Multipart field:

```text
image=<image file>
```

Successful response shape:

```json
{
  "message": "Plate scan detected successfully",
  "plate_number": "RAB 123 C",
  "data": {
    "id": 1,
    "image": "http://127.0.0.1:8000/media/plates/2026/12/example.jpg",
    "raw_text": "RAB 123 C",
    "plate_number": "RAB 123 C",
    "is_corrected": false,
    "created_at": "2026-12-16T12:00:00Z"
  }
}
```

HTTP status:

- `201 Created` after successful recognition.
- `400 Bad Request` for invalid input.
- `422 Unprocessable Entity` when OCR finds no plate.
- `503 Service Unavailable` when Tesseract is unavailable.

## Image Validation

Accepted extensions:

- `.jpg`
- `.jpeg`
- `.png`
- `.bmp`

Accepted Pillow formats:

- `JPEG`
- `PNG`
- `BMP`

The backend performs both filename-extension validation and actual image-format validation.

Validation constants:

| Constraint | Value |
|---|---|
| Maximum size | 8 MB |
| Maximum plate text length | 20 characters |
| Maximum raw OCR text length | 100 characters |

## 9. OCR Processing

The recognition pipeline is implemented in `backend/plates/ocr.py`.

### Processing stages

1. Decode image bytes using OpenCV.
2. Reject invalid image data.
3. Resize images wider than 1600 pixels.
4. Apply grayscale conversion, bilateral filtering, edge detection, and contour analysis.
5. Locate plate-shaped four-sided contours and straighten them with perspective correction.
6. Select up to three distinct confirmed or fallback candidate plate regions.
7. Try a structured character reader for each candidate and the complete image.
8. When structured reading does not identify a plate, generate five generic variants:
   - CLAHE grayscale
   - OTSU threshold
   - Adaptive Gaussian threshold
   - Inverted OTSU threshold
   - Blue-channel image
9. Run Tesseract PSM modes 7, 8, and 6 on each generic variant.
10. Restrict OCR output to uppercase letters and digits.
11. Normalize and score recognized text, then reject results shorter than three alphanumeric characters.

### Candidate ranking

The backend combines Tesseract with pattern plausibility:

- Character length contributes to the result score.
- Mixed letters and digits contribute to the result score.
- Recognized layouts receive bonus points.
- Structured readings that agree on a result may return before generic scanning finishes.

Known formats include:

- Rwanda-style examples: `RAB 123 C`, `RC 972 J`, `RDF 896 K`
- UK-style: `AB12 CDE`
- General: `ABC 1234`, `AB 1234`, `ABC 123`

OCR output is heuristic and may be incorrect. The application stores both the raw OCR result and the editable plate number.

## List and Filtering API

List endpoint:

```http
GET /api/plates/
```

Query parameters:

| Parameter | Type | Description |
|---|---|---|
| `page` | integer | Page number |
| `page_size` | integer | Records per page; 1–50 |
| `search` | string | Plate text search with spaces ignored |
| `corrected` | string | `true` or `false` |
| `date_from` | ISO date | Earliest scan date |
| `date_to` | ISO date | Latest scan date |
| `ordering` | string | Result ordering |

Ordering values:

- `newest`
- `oldest`


Paginated response:

```json
{
  "message": "Plate scans retrieved successfully",
  "count": 25,
  "page": 1,
  "page_size": 10,
  "total_pages": 3,
  "next": true,
  "previous": false,
  "data": []
}
```

Default page size is 10 and the maximum is 50.

## Update Flow

The update endpoint validates:

- Maximum length of 20 characters.
- Letters, numbers, spaces, and dashes only.
- No unsupported characters.

Request:

```http
PATCH /api/plates/{scan_id}/
Content-Type: application/json
```

```json
{
  "plate_number": "RAB 123 C"
}
```

The backend:

1. Uppercases the plate number.
2. Collapses repeated whitespace.
3. Compares the result with `raw_text`.
4. Sets `is_corrected` to `true` if the values differ.
5. Saves the plate number and correction status.

## Delete Flow

The delete endpoint:

1. Retrieves the scan.
2. Deletes the source image file.
3. Deletes the database record.

If the source image is missing or already deleted, the database record is still removed because image deletion is not the transaction's only responsibility.

## 10. Error Handling

The custom exception handler normalizes application and validation errors.

### Application errors

| Status | Condition |
|---|---|
| `400` | Invalid image or invalid API data |
| `404` | Scan ID was not found |
| `422` | OCR could not find a usable plate number |
| `503` | Tesseract is unavailable |

### Validation response

```json
{
  "message": "Validation failed",
  "errors": {
    "image": ["Please upload an image file."]
  }
}
```

DRF `detail` errors are converted into a consistent `message` field.

## 11. Security and Deployment

The current development configuration requires the following production changes:

- Replace the hard-coded Django `SECRET_KEY`.
- Set `DEBUG=False`.
- Configure `ALLOWED_HOSTS`.
- Restrict `CORS_ALLOWED_ORIGINS`.
- Enforce HTTPS.
- Store database credentials in environment variables or a secret manager.
- Restrict Django admin access.
- Add authentication and authorization if the API is made public.
- Enforce upload limits at Django and the web/proxy server.
- Use a restricted persistent media storage provider.
- Scan or quarantine uploaded images when required by the deployment environment.
- Configure logging and monitoring.

## Media Storage

Development settings:

```python
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
```

Uploads use:

```text
media/plates/YYYY/MM/
```

Django development URL configuration serves media files only for development. Production deployments should use a dedicated static/media server or object storage.

## Testing

Run backend tests from `backend/`:

```powershell
python manage.py test
```

Run Django system checks:

```powershell
python manage.py check
```

Test coverage includes:

- Successful scan and correction
- Missing OCR text
- Invalid uploaded files
- Pagination
- Search behavior
- Correction filtering
- Invalid date ranges
- Invalid page numbers

OCR creation tests mock `plates.services.recognize_plate`, allowing API tests to run without a Tesseract result.

## Development Commands

| Command | Purpose |
|---|---|
| `python manage.py runserver` | Start the development API |
| `python manage.py migrate` | Apply migrations |
| `python manage.py makemigrations` | Create migrations |
| `python manage.py test` | Run tests |
| `python manage.py check` | Validate Django configuration |
| `python manage.py shell` | Open Django shell |

## Deployment Considerations

Before production deployment:

1. Replace all development secrets.
2. Configure production database credentials.
3. Set `DEBUG=False`.
4. Configure allowed hosts and CORS origins.
5. Install Tesseract OCR on the application host.
6. Configure persistent database storage.
7. Configure persistent media storage.
8. Use a production WSGI or ASGI server.
9. Use a reverse proxy for HTTPS and request limits.
10. Configure static and media serving.
11. Configure database and application backups.
12. Add health checks and structured application logs.

## Known Limitations

- OCR accuracy depends on image quality and regional plate style.
- Plate detection depends on visible, plate-shaped four-sided contours.
- CORS and Django settings are currently oriented toward local development.
- No authentication or authorization is implemented for the API.
- Uploaded media uses local Django storage.
- Django's development server and media handling are not suitable for production use.

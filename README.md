# Plate Recognition

Plate Recognition is a full-stack web application that detects a vehicle registration plate in an image, extracts the text with OCR, stores it in PostgreSQL, and allows the result to be corrected or deleted.

## Features

- Capture or upload a JPG, JPEG, PNG, or BMP plate image
- Detect plate regions with OpenCV and recognize text with Tesseract OCR
- Store source images and OCR data
- Search, filter, paginate, copy, edit, and delete scans
- Mark user-corrected plate numbers separately from OCR output

## Technology

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite 8, Redux Toolkit, React Router, Zod |
| Backend | Django 6.1, Django REST Framework |
| Database | PostgreSQL |
| Image and OCR | Pillow, OpenCV, Tesseract OCR |

## Project Structure

```text
plate-recognition/
├── backend/
│   ├── config/                 # Django project settings and root URLs
│   ├── plates/                 # Scan model, OCR, API, services, and tests
│   ├── media/plates/           # Uploaded plate images
│   ├── manage.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── api/                # REST API calls
│   │   ├── components/         # Reusable UI components
│   │   ├── hooks/              # Camera hook
│   │   ├── pages/              # Scan, history, and edit pages
│   │   ├── schemas/            # Zod response and form schemas
│   │   ├── store/              # Redux Toolkit slices
│   │   ├── styles/             # Shared CSS
│   │   └── utils/              # Image utilities
│   ├── package.json
│   └── vite.config.js
├── docs/
│   └── technical-documentation.md
├── test-images/
└── frontend/README.md
```

## Screenshots

Place screenshots in `docs/screenshots/` and add them here:

```markdown
![Scanner](docs/screenshots/scanner.png)
![Plate history](docs/screenshots/history.png)
![Edit plate](docs/screenshots/edit.png)
```

## Prerequisites

- Python 3.12 or newer
- PostgreSQL
- Node.js 20 or newer
- npm
- Tesseract OCR
- A modern browser with camera support

A common Windows Tesseract installation path is:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
```

## Backend Setup

From the repository root:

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

Create the environment file:

```powershell
Copy-Item .env.example .env
```

Update `backend/.env`:

```dotenv
DB_HOST=localhost
DB_PORT=5432
DB_NAME=plate_reader
DB_USER=your_postgres_username
DB_PASSWORD=your_postgres_password
TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
```

`TESSERACT_CMD` may be left blank when `tesseract` is available on `PATH`.

Apply migrations and optionally create an admin account:

```powershell
python manage.py migrate
python manage.py createsuperuser
```

Start Django:

```powershell
python manage.py runserver
```

The API is available at `http://127.0.0.1:8000/api/plates/`. Django admin is at `http://127.0.0.1:8000/admin/`.

## Frontend Setup

In a separate terminal:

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

Open `http://localhost:5173`. Restart Vite after changing `.env`.

## Development Commands

### Frontend

| Command | Purpose |
|---|---|
| `npm run dev` | Start the development server |
| `npm run build` | Create `frontend/dist/` |
| `npm run preview` | Preview the production build |
| `npm run lint` | Run ESLint |

### Backend

| Command | Purpose |
|---|---|
| `python manage.py runserver` | Start Django |
| `python manage.py migrate` | Apply database migrations |
| `python manage.py makemigrations` | Create migrations |
| `python manage.py test` | Run backend tests |
| `python manage.py createsuperuser` | Create an admin account |

## API Reference

Base URL: `http://127.0.0.1:8000/api/plates/`

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/plates/` | Upload an image and create a scan |
| `GET` | `/api/plates/` | List paginated and filtered scans |
| `GET` | `/api/plates/{id}/` | Retrieve a scan |
| `PATCH` | `/api/plates/{id}/` | Correct a plate number |
| `DELETE` | `/api/plates/{id}/` | Delete a scan |

Create a scan:

```powershell
curl.exe -F "image=@test-images\plate.jpg" http://127.0.0.1:8000/api/plates/
```

The upload field is `image`. Images must be JPG, JPEG, PNG, or BMP and must be no larger than 8 MB.

Example filtered request:

```text
GET /api/plates/?page=1&page_size=10&search=RAB&corrected=true&min_confidence=60&ordering=newest
```

Supported filters: `search`, `corrected` (`true` or `false`), `min_confidence`, `date_from`, `date_to`, `ordering`, `page`, and `page_size`.

Ordering choices are `newest`, `oldest`, `confidence_high`, and `confidence_low`.

Update a plate:

```powershell
Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/plates/1/" `
  -Method Patch `
  -ContentType "application/json" `
  -Body '{"plate_number":"RAB 123 C"}'
```

Plate numbers accept letters, numbers, spaces, and dashes, up to 20 characters.

## OCR Behavior

The backend:

1. Validates the image type and size.
2. Decodes and scales large images for faster processing.
3. Uses OpenCV to detect plate-shaped regions.
4. Tests several threshold and Tesseract segmentation modes.
5. Scores each result by OCR confidence and known plate formats.
6. Stores both the raw OCR result and the user-visible/corrected value.

OCR output is not guaranteed to be accurate. Low-confidence results should be reviewed.

## Environment Variables

### Backend

| Variable | Required | Description |
|---|---|---|
| `DB_HOST` | Yes | PostgreSQL host |
| `DB_PORT` | Yes | PostgreSQL port |
| `DB_NAME` | Yes | PostgreSQL database name |
| `DB_USER` | Yes | PostgreSQL user |
| `DB_PASSWORD` | Yes | PostgreSQL password |
| `TESSERACT_CMD` | No | Full path to Tesseract |

### Frontend

| Variable | Required | Description |
|---|---|---|
| `VITE_API_URL` | Yes | API base URL, normally `http://127.0.0.1:8000/api` |

## Testing

Backend tests:

```powershell
cd backend
python manage.py test
```

Frontend lint and build:

```powershell
cd frontend
npm run lint
npm run build
```

## Production Notes

Before deployment:

- Replace the Django `SECRET_KEY` and read it from the environment
- Set `DEBUG=False`
- Configure `ALLOWED_HOSTS`
- Configure CORS for the deployed frontend origin
- Use a managed PostgreSQL database or secure server
- Use persistent storage for `backend/media/`
- Configure static and media file hosting
- Restrict Django admin access
- Install and verify Tesseract on the backend host
- Configure SPA fallback routing for React Router

## Troubleshooting

### Cannot reach the backend

- Confirm Django is running on port 8000
- Confirm `VITE_API_URL` is correct
- Restart Vite after an environment change
- Check CORS configuration

### Tesseract not found

- Install Tesseract OCR
- Set `TESSERACT_CMD` in `backend/.env`
- Restart Django

### PostgreSQL connection error

- Confirm PostgreSQL is running
- Confirm the database exists
- Verify all database variables in `backend/.env`

### Camera does not open

- Allow browser camera permission
- Use HTTPS or `localhost`
- Use a browser that supports `getUserMedia`

## License

No license file is currently included. Add a license before publishing or distributing the project.

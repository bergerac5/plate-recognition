# Plate Recognition Frontend

This directory contains the React frontend for the Plate Recognition application.

## Technology

- React 19
- Vite 8
- React Router 7
- Redux Toolkit and React Redux
- Zod
- ESLint

## Routes

| Route | Page | Purpose |
|---|---|---|
| `/` | Scan | Capture or upload an image |
| `/history` | All plates | Search, filter, copy, edit, and delete scans |
| `/plates/:id/edit` | Edit | Review or correct a stored scan |

## Frontend Structure

```text
frontend/
├── public/
│   ├── favicon.svg
│   └── icons.svg
├── src/
│   ├── api/plates.js          # REST requests and Zod parsing
│   ├── assets/                 # Images and SVG assets
│   ├── components/
│   │   ├── css/
│   │   ├── CameraCapture.jsx
│   │   ├── ImagePreview.jsx
│   │   ├── ImageUpload.jsx
│   │   ├── Pagination.jsx
│   │   ├── PencilIcon.jsx
│   │   ├── PlateResult.jsx
│   │   ├── ScanFilters.jsx
│   │   └── Toast.jsx
│   ├── hooks/useCamera.js
│   ├── pages/
│   │   ├── css/
│   │   ├── ScanPage.jsx
│   │   ├── DataPage.jsx
│   │   └── EditPage.jsx
│   ├── schemas/plate.js
│   ├── store/
│   │   ├── index.js
│   │   ├── scanSlice.js
│   │   ├── historySlice.js
│   │   ├── editSlice.js
│   │   └── toastSlice.js
│   ├── styles/
│   │   ├── base.css
│   │   ├── buttons.css
│   │   └── forms.css
│   ├── utils/image.js
│   ├── App.jsx
│   ├── App.css
│   └── main.jsx
├── .env
├── package.json
├── package-lock.json
└── vite.config.js
```

## Setup

Requirements:

- Node.js 20 or newer
- npm
- The Django backend running on `http://127.0.0.1:8000`

Install dependencies:

```powershell
cd frontend
npm ci
```

Create `.env`:

```dotenv
VITE_API_URL=http://127.0.0.1:8000/api
```

Start development mode:

```powershell
npm run dev
```

Open `http://localhost:5173`. Restart Vite after changing `.env`.

## Scripts

| Command | Purpose |
|---|---|
| `npm run dev` | Run the Vite development server |
| `npm run build` | Create a production build in `dist/` |
| `npm run preview` | Preview the production build locally |
| `npm run lint` | Check source files with ESLint |

## State Management

Redux Toolkit is configured in `src/store/index.js` with four slices:

- `scan`: scan preview, OCR result, loading, and saving
- `history`: list data, pagination, filters, loading, and deletion
- `edit`: selected scan, editing, saving, and deletion
- `toast`: success and error notifications

## API Integration

REST calls are centralized in `src/api/plates.js`. API responses are validated with Zod schemas from `src/schemas/plate.js`.

The frontend supports:

- `POST /plates/` for image upload and OCR
- `GET /plates/` for paginated and filtered history
- `GET /plates/:id/` for editing
- `PATCH /plates/:id/` for corrected plate text
- `DELETE /plates/:id/` for removal

Trailing slashes are removed from `VITE_API_URL` before requests are assembled.

## Camera and Image Behavior

- Camera access is requested through `src/hooks/useCamera.js`
- Camera permission must be granted by the browser
- Camera access works best on `localhost` or HTTPS
- The scan workflow stores a preview and OCR result
- Browser clipboard access is used for copying plate numbers
- Image uploads must meet the backend's 8 MB and format restrictions

## Validation

Plate numbers are normalized to uppercase and limited to letters, numbers, spaces, dashes, and 20 characters.

Unexpected API response shapes are rejected and reported in the browser console.

## Build and Deploy

```powershell
npm run build
```

Deploy the generated `dist/` directory to a static host. Configure the host to serve `index.html` for React Router routes such as `/history` and `/plates/:id/edit`.

Set `VITE_API_URL` to the deployed API URL before building.

## Troubleshooting

- **Cannot reach backend:** Verify Django is running and `VITE_API_URL` is correct.
- **Camera unavailable:** Allow browser camera permission and use HTTPS or `localhost`.
- **Deployed route returns 404:** Configure SPA fallback routing to `index.html`.
- **Environment change ignored:** Restart `npm run dev`.

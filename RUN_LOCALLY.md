# Run Digital Well-Being Locally

This project runs locally on Windows with no cloud services. Everything up to
(but not including) live smartwatch integration is available:

- FastAPI backend + SQLite
- Windows process/game monitor and PySide6 desktop app
- React web dashboard
- Gaming sessions, analytics, health/lifestyle records, and reports
- Stress estimation with transparent fallback plus optional scikit-learn training
- Physiological mock/import providers and persisted alerts/reminders

Live watch hardware integration is intentionally not implemented. See
[`WATCH_INTEGRATION.md`](WATCH_INTEGRATION.md) for the remaining steps.

## Prerequisites

- Windows
- Python 3.10+ (a project venv may already exist as `venv/`)
- Node.js 18+ and npm
- Optional: IGDB/RAWG credentials for online game classification

## 1. Install dependencies

From `D:\Digital-Well-Being`:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Then install the frontend packages:

```powershell
cd D:\Digital-Well-Being\Frontend
npm install
cd D:\Digital-Well-Being
```

If you only need the backend/dashboard and want to skip heavy ML or GUI
packages, the API still works with fallbacks: stress estimation uses a
transparent proxy, CSV reports work, and PDF/Excel exports report a missing
dependency.

## 2. Configure environment (optional)

Copy `Backend/.env.example` to `Backend/.env` and fill values if you want online
game lookup:

```env
TWITCH_CLIENT_ID=your_twitch_client_id
TWITCH_CLIENT_SECRET=your_twitch_client_secret
RAWG_API_KEY=            # optional
```

The backend works without these; unknown games stay unclassified online.
`Backend/.env` and `*.db` files are excluded from Git.

## 3. Start the backend (Terminal 1)

```powershell
cd D:\Digital-Well-Being
.\venv\Scripts\Activate.ps1
python -m uvicorn Backend.main:app --host 127.0.0.1 --port 8000
```

- API: http://127.0.0.1:8000
- Health check: http://127.0.0.1:8000/health
- Swagger docs: http://127.0.0.1:8000/docs

The SQLite database (`Backend/well_being.db`) and all tables are created or
migrated automatically on startup. To use a different database file, set
`WELL_BEING_DB` before starting the backend.

## 4. Start the frontend (Terminal 2)

```powershell
cd D:\Digital-Well-Being\Frontend
npm run dev
```

- Dashboard: http://127.0.0.1:5173

The Vite dev server proxies `/api` and `/health` to the backend on port 8000.
Start the backend first. For a production build use `npm run build` and serve
`Frontend/dist` with any static server (or `npm run preview`).

## 5. Run the Windows monitor

### Desktop app (recommended)

Requires `PySide6` from `requirements.txt`:

```powershell
cd D:\Digital-Well-Being
.\venv\Scripts\Activate.ps1
python -m Windows.desktop_app
```

The desktop app starts/stops monitoring, shows live sessions and resource
samples, generates desktop break reminders, and writes alerts to the shared
database so the dashboard can display them under **Alerts & Reminders**.

### Command-line monitor

```powershell
python -m Windows.main --once
python -m Windows.main --loop --interval 30
python -m Windows.main --once --offline
```

The monitor classifies games, tracks sessions in SQLite, and can post process
samples to the backend API.

## 6. Common API workflows

All calls below assume the backend is running. Use Swagger UI at `/docs` to try
them interactively.

### Physiological data (no live watch)

```powershell
# List available providers
Invoke-RestMethod http://127.0.0.1:8000/api/physiology/providers

# Generate synthetic readings for development
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/physiology/sync -ContentType "application/json" -Body '{"provider":"mock"}'

# Import a local CSV/JSON export
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/physiology/sync -ContentType "application/json" -Body '{"provider":"import","options":{"source_path":"Backend/integrations/physiology/samples/heart_rate_export.csv"}}'
```

Sample exports live in `Backend/integrations/physiology/samples/`.

### Stress estimation and ML training

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/stress/current
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/stress/estimate
Invoke-RestMethod http://127.0.0.1:8000/api/stress/model-status
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/stress/train
```

Training requires `scikit-learn`. Without a trained artifact, estimates use a
transparent proxy and are labelled as such.

### Health & lifestyle

Use the **Health & Lifestyle** page in either UI, or the API:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health/overview
Invoke-RestMethod http://127.0.0.1:8000/api/health/trends?days=7
```

Sleep, steps, and water records are entered manually; water for a day without
records is estimated from previous actual entries and is never saved as actual.

### Alerts and reminders

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/alerts
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/alerts/evaluate
```

Configure limits in **Settings** or with `PUT /api/settings`. Keys used by alert
evaluation are `notifications_enabled`, `daily_gaming_limit_minutes`,
`break_reminder_enabled`, `break_reminder_minutes`, `high_stress_alerts`, and
`stress_threshold`. Desktop reminders are also persisted to `/api/alerts`.

### Reports

Generate and export from the **Reports** page, or via API:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/reports/generate -ContentType "application/json" -Body '{}'
Invoke-WebRequest "http://127.0.0.1:8000/api/reports/<report-id>/export?format=csv" -OutFile report.csv
```

Supported formats: `csv`, `excel`/`xlsx`, and `pdf` (PDF/Excel need `reportlab`
and `openpyxl`).

## Quick verification

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

Expected: `{"status":"ok"}`

Backend checks can also be run without a server:

```powershell
.\venv\Scripts\python.exe -m compileall -q Backend Windows
cd Frontend; npm run build
```

## Notes

- Stress values and vendor stress scores are well-being indicators only, not
  medical diagnoses or clinically validated measurements.
- All data stays in the local SQLite database (`Backend/well_being.db`).
- Live smartwatch hardware integration is the next phase and is not part of
  this local setup. Follow [`WATCH_INTEGRATION.md`](WATCH_INTEGRATION.md).

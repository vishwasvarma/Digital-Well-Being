# Run Digital Well-Being Locally

This project runs locally on Windows (no cloud services). It includes a FastAPI backend, a React dashboard, and an optional Windows monitor.

## Prerequisites

- Windows
- Python 3.10+ (project venv already present as `venv/` if set up)
- Node.js 18+ and npm
- (Optional) IGDB/RAWG API credentials for online game classification

## 1. Configure environment (optional)

Copy `Backend/.env.example` to `Backend/.env` and fill values if you want online game lookup:

```env
TWITCH_CLIENT_ID=your_twitch_client_id
TWITCH_CLIENT_SECRET=your_twitch_client_secret
RAWG_API_KEY=            # optional
```

The backend works without these; unknown games will remain unclassified online.

## 2. Start the backend (Terminal 1)

From the repo root (`D:\Digital-Well-Being`):

```powershell
.\venv\Scripts\Activate.ps1
python -m uvicorn Backend.main:app --host 127.0.0.1 --port 8000
```

- API: http://127.0.0.1:8000
- Health check: http://127.0.0.1:8000/health
- Swagger docs: http://127.0.0.1:8000/docs

The SQLite database (`Backend/well_being.db`) is created/updated automatically on startup.

## 3. Start the frontend (Terminal 2)

```powershell
cd D:\Digital-Well-Being\Frontend
npm install
npm run dev
```

- Dashboard: http://127.0.0.1:5173

The Vite dev server proxies `/api` and `/health` to `http://127.0.0.1:8000`.

## 4. (Optional) Run the Windows monitor (Terminal 3)

The monitor collects Windows process/game-session data. Run from repo root with the venv active:

```powershell
.\venv\Scripts\Activate.ps1
python -m Windows.main --once
```

Useful modes:

```powershell
# Continuous monitoring (every 30s)
python -m Windows.main --loop --interval 30

# Offline mode (no IGDB/RAWG calls)
python -m Windows.main --once --offline
```

## 5. Optional ML/report dependencies

The base venv may not include ML/export packages. Install them if needed:

```powershell
.\venv\Scripts\Activate.ps1
python -m pip install scikit-learn reportlab openpyxl
```

- Without `scikit-learn`: stress estimation still works via the transparent proxy fallback; `/api/stress/train` reports missing dependency.
- Without `reportlab`/`openpyxl`: CSV report export works; PDF/Excel export returns an unavailable-dependency error.

## Quick verification

With the backend running:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

Expected response: `{"status":"ok"}`

## Notes

- Stress values are estimated indicators for digital well-being support only, not medical diagnoses.
- Physiological data supports mock/import providers; live smartwatch hardware integration is deferred.
- Run backend before frontend for API-backed dashboard data.

# Backend and Database - Phase 5 (Completed Today)

## What was built today

Phase 5 (FastAPI Backend and SQLite Database) is complete.

### New backend modules

- Backend/main.py - FastAPI application entry point with lifespan database
  initialization and router registration.
- Backend/database.py - SQLAlchemy engine, session factory, and database
  bootstrap.
- Backend/models.py - SQLAlchemy ORM models for the backend tables.
- Backend/schemas.py - Pydantic v2 request/response schemas.
- Backend/routes/ - FastAPI routers for processes, games, sessions,
  analytics, reports, settings, and physiology.
- Backend/services/ - analytics, stress, report, and launcher services.
- Backend/integrations/physiology/ - physiological provider contract with
  mock and import implementations.

### Database tables

- process_records - process monitoring samples with indexes on process and
  timestamp.
- games - identified games with indexes and unique executable constraint.
- physiological_records - wearable/physiological measurements.
- stress_records - estimated stress values.
- user_settings - user preferences.
- notifications - notification records.
- gaming_sessions and game_identification_cache were reused from earlier
  phases.

### Implemented API endpoints

- POST /api/processes, GET /api/processes
- GET /api/games, POST /api/games/classify
- GET /api/sessions, POST /api/sessions, GET /api/sessions/{session_id}
- GET /api/analytics/overview, GET /api/analytics/daily, GET /api/analytics/weekly
- GET /api/stress/history
- GET /api/reports, POST /api/reports/generate
- GET /api/settings, PUT /api/settings
- POST /api/physiology/records, GET /api/physiology/records
- GET /health

### Verification

- FastAPI app imports successfully.
- SQLite schema initializes automatically on startup.
- All endpoints exercised successfully through FastAPI TestClient.
- All backend files compile successfully.

### Running the backend

    cd D:\Digital-Well-Being

    .\venv\Scripts\Activate.ps1

    python -m Backend.main

    # or

    python -m uvicorn Backend.main:app --host 127.0.0.1 --port 8000

### Notes

- The backend stores data in Backend/well_being.db.
- The Windows API client (Windows/api_client.py) now calls the FastAPI backend.
- Stress estimation currently uses a Phase 5 heuristic until the ML model lands.

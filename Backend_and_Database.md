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

# Physiological-Data Architecture - Phase 6 (Completed)

Live smartwatch hardware integration is intentionally deferred. Phase 6 delivers
the provider-based pipeline that accepts mock or imported measurements and uses
one hardware-independent schema.

### Provider contract

`Backend/integrations/physiology/base.py` defines `PhysiologicalDataProvider`

with the required lifecycle methods:

- `connect()` - prepare the source and return availability.
- `get_available_metrics()` - list the canonical metrics the source supports.
- `fetch_records(start_time, end_time)` - return canonical records in a window.

### Providers

- `MockPhysiologicalProvider` (mock) - deterministic synthetic heart rate, HRV
  and vendor stress readings for development and tests.
- `ImportPhysiologicalProvider` (import) - reads local CSV or JSON exports,
  accepts header aliases, and skips rows with missing metric/value/timestamp
  instead of inventing data.

`registry.py` exposes `create_provider()` and `describe_providers()`.

### Canonical data format

`records.py` defines `PhysiologicalRecord` with: provider, device, metric type,
value, unit, UTC timestamp, data quality, clinical-validation flag, original
metric name and source metadata. Known metrics are normalized (heart rate, HRV,
vendor stress score, SpO2, skin temperature, respiratory rate, activity steps).

Vendor stress values are stored as `vendor_stress_score` and are always marked
`is_clinically_validated = false`; they never feed the stress estimator.

### Storage and API

- `physiological_records` gained `device`, `data_quality`,
  `is_clinically_validated` and `original_metric_name`; `init_db()` adds these
  columns to existing SQLite databases in place.
- New endpoints:
  - `GET /api/physiology/providers`
  - `GET /api/physiology/providers/{name}/metrics`
  - `POST /api/physiology/sync` (connect + fetch + persist + derive stress)
  - `POST /api/physiology/records`, `GET /api/physiology/records` (updated)
- Repeated imports are de-duplicated by provider, metric, value and timestamp.

### Sample exports

`Backend/integrations/physiology/samples/` contains example CSV and JSON files
usable with the import provider.

### Verification

- Mock sync, CSV import, JSON import and manual record creation all tested
  through the FastAPI TestClient against a temporary SQLite database.
- Import re-sync is idempotent (second run stores zero duplicates).
- Existing-database column migration verified against a copy of well_being.db.

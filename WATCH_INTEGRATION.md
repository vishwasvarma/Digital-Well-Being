# Watch Integration — Remaining Steps

This document describes what still needs to be done for **live smartwatch
integration**. It is intentionally not implemented yet. Everything before this
phase (Windows monitoring, game classification, session tracking, SQLite,
FastAPI, React dashboard, desktop app, health/lifestyle records, ML stress
estimation, notifications, and reports) is complete and runnable — see
[`RUN_LOCALLY.md`](RUN_LOCALLY.md).

The current backend already accepts physiological data from two *software*
providers:

- `mock` — synthetic data for development and tests
- `import` — local CSV/JSON exports

Both produce the same canonical record format. A live watch provider should
follow that contract instead of introducing a separate data path.

## 1. Confirm what the watch can actually expose

Target device: **boAt Xtend**, companion app **boAt Wave**.

Before writing code, verify one of these data-access routes:

1. Official boAt API or SDK with documented heart rate/HRV/activity access.
2. Supported data export from boAt Wave (CSV/JSON) that can be read locally.
3. A supported health platform (for example Health Connect or Google Fit) that
   actually receives data from this watch model.

Record the exact fields, units, timestamp semantics, sample rate, authentication
method, rate limits, and terms of use. Do not assume vendor stress scores are
clinically validated. If no supported route exists, stop here and keep using the
import provider; do not scrape or reverse-engineer a private API.

## 2. Decide the canonical mapping

Existing canonical metrics are defined in
`Backend/integrations/physiology/records.py` and include:

- `heart_rate`
- `hrv`
- `vendor_stress_score` (must stay `is_clinically_validated = false`)
- `spo2`, `skin_temperature`, `respiratory_rate`, `activity_steps`

For every watch field:

- map it to one of these metric types, or add a new canonical type in
  `records.py` and update any consumers;
- normalize units (`bpm`, `ms`, `steps`, etc.);
- convert timestamps to UTC;
- carry the original metric name in `original_metric_name`;
- set `data_quality` honestly (`good`, `estimated`, `unknown`, or a new value);
- never invent missing values — skip the row instead.

If a vendor stress score is exposed, store it as `vendor_stress_score` and keep
it out of ML/stress-model training as a label.

## 3. Implement a provider

Create a new provider module under `Backend/integrations/physiology/`, for
example `watch_provider.py`, implementing the contract in `base.py`:

- `connect()` — authenticate/prepare the source and return availability
- `get_available_metrics()` — list canonical metrics the source can supply
- `fetch_records(start_time, end_time)` — return canonical
  `PhysiologicalRecord` objects for the requested window
- `disconnect()` — release the connection

Reuse the record-building and parsing helpers from `import_provider.py` where
possible. Keep credentials out of source code.

## 4. Register the provider

Add the new class to `Backend/integrations/physiology/registry.py`:

- add it to `_PROVIDER_FACTORIES` with its `name` key;
- add it to `_PROVIDER_CATALOG` so `GET /api/physiology/providers` lists it;
- set `hardware_required = True` for this provider.

No new REST endpoint is needed: `POST /api/physiology/sync` already accepts a
`provider` name plus `options` and calls `create_provider()`. The provider's
`__init__` should accept those options (for example `device`, `credentials_ref`,
or a local export path).

## 5. Add configuration and consent

- Put any tokens/device identifiers in `Backend/.env` using a new, clearly
  named variable; add the keys to `Backend/.env.example` with empty values.
- Add a settings flag such as `watch_sync_enabled` (default `false`) and only
  sync when the user opts in.
- Document how to revoke access and delete previously imported records.
- Keep all traffic local; do not expose the backend publicly.

## 6. Schedule synchronization

Decide when to pull data:

- manual sync from the dashboard, and/or
- a periodic worker in the desktop app that calls `/api/physiology/sync`.

Include a bounded backfill window on first connect and incremental windows
after that. Deduplication already happens by provider + metric + value +
timestamp in `physiology_service.py`; verify it with a repeated sync.

Handle offline periods gracefully: keep the last successful sync timestamp in
settings, skip duplicates, and never overwrite manually entered records.

## 7. Wire the user interface

- Dashboard: show watch availability, last sync time, and provider metrics in
  the existing Well-Being/Health pages. Use
  `GET /api/physiology/providers` and `/api/physiology/sync`.
- Settings page: add opt-in, device selection, and sync interval.
- Desktop app: add a status label and a manual "Sync Watch" action if desired.

Do not present vendor stress scores as medical values. Keep the existing
warnings in the UI.

## 8. Verify

Before enabling real hardware:

1. Unit-test the provider with a recorded sample export using the FastAPI
   `TestClient` against a temporary `WELL_BEING_DB`.
2. Confirm `connect()`, `get_available_metrics()`, and `fetch_records()`
   behave correctly for empty, partial, and malformed responses.
3. Sync twice and confirm the second run stores zero duplicates.
4. Confirm stress estimates still work with and without watch data.
5. Confirm reports include the new records but still mark vendor stress as
   unvalidated.
6. Run `python -m compileall -q Backend Windows` and `npm run build`.

Only after those checks pass, test against the physical watch and record the
observed field coverage and any limitations.

## 9. Update documentation

When the phase is complete:

- change the status in `README.md` from pending to implemented;
- add the new provider and configuration keys to `RUN_LOCALLY.md`;
- record the verified device/API details and limitations in this file;
- keep the statement that stress estimates are not medical diagnoses.

## Explicitly out of scope for this phase

- Android application development
- Cloud hosting or paid subscriptions
- Treating vendor stress scores as clinical measurements
- Any live watch code added before data access is confirmed

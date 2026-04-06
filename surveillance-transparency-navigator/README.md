# Surveillance Transparency Navigator

Driver-first route planner that can favor lower-surveillance routes over the fastest path.

## What it actually does now

- Leaflet frontend with mobile-friendly route planner, filters, map selection, import/export, and saved trips.
- FastAPI backend with SQLite by default, OSMnx routing, cached Nominatim geocoding proxy, and graph caching.
- Public report submission creates **pending** sites.
- `verified only` now affects both the map query and route computation.
- `corridor_m` now affects route scoring, not just encountered-site listing.
- `direction_deg` now affects route scoring when a site has a declared facing direction.
- `DELETE /sites/{id}` is a hard delete.
- Admin-only routes use `X-Admin-Key` for import, update, moderation, and delete.
- Basic in-memory rate limiting is enabled.

## Important limits

- This is still a strong prototype, not an internet-scale deployment.
- Default geocoding points at public Nominatim and default tiles point at public OSM tiles. Switch both before public launch.
- There is no full user account system.
- There is no background moderation UI yet; moderation is API-driven.

## Run locally

### Backend

```bash
cd backend
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env
uvicorn app.main:app --reload
```

### Frontend

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

## Test

### Backend tests

```bash
cd backend
pytest
```

### Frontend build

```bash
cd frontend
npm install
npm run build
```

## API behavior changes

- `POST /api/sites` submits a pending public report.
- `POST /api/sites/{id}/moderate` changes `verification_status` and requires `X-Admin-Key`.
- `DELETE /api/sites/{id}` permanently removes the row and requires `X-Admin-Key`.
- `POST /api/routes/compute` accepts `verified_only`.

## Artifact hygiene

The clean artifact excludes `node_modules`, `.pytest_cache`, `dist`, and test databases.

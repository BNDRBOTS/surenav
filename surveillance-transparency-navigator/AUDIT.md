# Audit

## Checked and passed

- Backend Python syntax check passed with `py_compile` across all backend `.py` files.
- Frontend production build passed with `npm run build`.
- Packaging issue fixed by changing Vite scripts to call the Vite JS entrypoint directly.
- Clean artifact prepared without `frontend/node_modules`, `frontend/dist`, `.pytest_cache`, or SQLite test files.

## Fixed in this pass

- Leaflet stack is now documented truthfully.
- `verified_only` is now sent by the frontend route request and enforced by backend route computation.
- `corridor_m` now changes route scoring.
- `direction_deg` now changes route scoring.
- Public reports are always created as `pending`.
- Import, update, moderation, and delete now require `X-Admin-Key`.
- Delete is now a hard delete.
- Saved trips now restore `verifiedOnly` and `includeAlternatives`.
- Map markers and route encounter lists now expose verification status.

## Not fully validated in this environment

- Backend runtime pytest execution was not completed here because the container did not have the Python backend dependencies installed at runtime.
- Internet-scale deployment readiness was not claimed or validated.

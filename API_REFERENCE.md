# ParkirKita API v0.2.0 — KitaMantap (K02)

**Target live documentation:** https://kitamantap.stei.site/api/docs  
**OpenAPI:** https://kitamantap.stei.site/api/openapi.json  
**Base URL:** https://kitamantap.stei.site/api

This release adds ten operations to the original thirteen. The two documentation routes are not counted. Existing routes remain available. Search is implemented via filters on the existing catalog route instead of a redundant `/search` route. The SQLite migration creates only a new `favorites` table; current account, catalog, and report data are preserved.

## Endpoint contract

The paths below include `/api`; when using the base URL above, do not add `/api` again.

| Method | Path | Access | Function |
|---|---|---|---|
| GET | `/api` | Public | Service metadata and docs link |
| GET | `/api/health` | Public | Database health |
| POST | `/api/auth/register` | Public | Create a test account (201) |
| POST | `/api/auth/login` | Public | Return JWT, valid 24 hours |
| GET | `/api/auth/me` | JWT | Own profile |
| PATCH | `/api/auth/me` | JWT | Update display name |
| GET | `/api/auth/me/reports` | JWT | Own reports, limit per category |
| GET | `/api/parking` | Public | Catalog, q, vehicle_type, lat/lon, radius_km, limit |
| GET | `/api/parking/{location_id}` | Public | Detail with estimate |
| GET | `/api/parking/{location_id}/occupancy` | Public | Latest weighted estimate |
| POST | `/api/parking/{location_id}/occupancy-reports` | JWT | Submit observation within 500 m (201) |
| GET | `/api/parking/{location_id}/occupancy-reports` | Public | Recent observations, no user identity |
| GET | `/api/parking/{location_id}/statistics` | Public | Counts and UTC hourly buckets, 1–168 hours |
| POST | `/api/illegal-reports` | JWT | Create suspected illegal parking report (201) |
| GET | `/api/illegal-reports` | Public | Latest 100 reports, optional location_id |
| GET | `/api/illegal-reports/{report_id}` | Public | Detail and vote totals |
| GET | `/api/parking/{location_id}/illegal-reports` | Public | Reports for location |
| POST | `/api/illegal-reports/{report_id}/confirmations` | JWT | Confirm/reject within 500 m (201) |
| GET | `/api/auth/me/favorites` | JWT | Own saved locations |
| POST | `/api/parking/{location_id}/favorites` | JWT | Save location, idempotent |
| DELETE | `/api/parking/{location_id}/favorites` | JWT | Remove location, idempotent |
| GET | `/api/public/parking/nearby` | X-API-Key | Nearby locations for partners |
| GET | `/api/public/parking/{location_id}` | X-API-Key | Partner location detail |

## Authentication and safety

JWT: Register and log in using test credentials. Copy `access_token` into Swagger Authorize → BearerJWT (without the Bearer prefix). PartnerAPIKey accepts the individual key issued privately by KitaMantap, sent as `X-API-Key`. Do not put actual credentials in source, screenshots or registry. Existing partner keys remain unchanged.

401 = missing/invalid credentials; 403 = authorization/proximity rule; 404 = missing resource; 409 = conflict; 422 = validation; 503 = possible gateway rate limiting or service unavailable. Swagger includes typed response schemas and illustrative examples, not live records.

Seeded parking information is demonstration data. Occupancy reports older than six hours are excluded from the weighted current estimate, but remain in history/statistics. Statistics count observations, not vehicle counts or physical occupancy. Client coordinates are not cryptographically verified. Use test-only descriptions and accounts. Favorites are server-side; the mobile app must be updated separately to use them if desired.

## Integration

Partner groups may request individual keys privately. The nearby endpoint takes lat/lon and radius_km (0 < radius <= 20). The detail endpoint accepts location ID. Public catalog is also intentionally readable without a key. Integration with two other groups is not implemented by this backend update.

## Verification

Run `bash scripts/smoke-v2.sh http://127.0.0.1` and `bash scripts/smoke-v2.sh https://kitamantap.stei.site`. Both are read-only and do not create test users or reports. Automated tests use a temporary SQLite database, not production. Run `PYTHONPATH=core-service python -m pytest -q tests` in a separate development environment with dependencies and pytest/httpx installed. Deployment still needs verification on the actual STB.

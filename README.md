# ParkirKita – Core Microservice MVP

**TST × PWAM Tugas Besar / Tugas 2** — Kelompok KitaMantap (K02), ParkirKita core microservice on ARM64 Armbian STB.

**Team:** Tiffany Virya Chu (18224068) and Francis Galton (18224072).

## Domain and scope

Implemented in a single FastAPI core-service (modular bounded-context endpoints) to limit memory usage on 2 GiB STB:

- **Parking Catalog**: parking locations, tariffs, hours, vehicle type, capacity; initial DEMO records.
- **Parking Occupancy**: location report inputs, weighted status (recency half-life 30 minutes × reputation); reports older than six hours discarded.
- **Illegal Parking Reports**: submit suspected illegal fee/parking, confirm or reject with two independent votes from users within 500 metres; reporter reputation changes +5/-5 on finalization.
- **Identity & Access**: register, password login (PBKDF2-HMAC-SHA256), 24-hour JWT.
- **Partner API**: nearby parking occupancy via per-partner `X-API-Key`.

The DDD contexts are logical application modules, not one Docker container each; this is an explicit MVP design decision. Integration to ≥2 other groups is a **Tugas 3** responsibility, not implemented in this repository yet.

**Honesty about data:** three initial parking locations and their fees, capacities, and hours are illustrative demo data, **not verified live parking facilities**. Do not claim these as real availability data. OpenStreetMap/Overpass import, mobile integration, notifications, image storage, and stronger anti-spam/geolocation attestation are not yet implemented. Occupancy is crowdsourced estimation, not a physical sensor reading.

## Architecture

Mobile / partner → HTTPS Cloudflare Tunnel (host `cloudflared` systemd service) → Nginx gateway (container port 80; **STB host port 8083**) → FastAPI core-service (container port 8000) → SQLite bind mount (`/www/parkirkita/data`).

Docker Compose isolated `parkirkita-internal` bridge network. Although the Compose file still contains an **optional** tunnel profile, this K02 deployment uses `cloudflared` directly as a **systemd service on Armbian**; do **not** start the Compose tunnel profile. Previous KatalogKu + MySQL containers are untouched. Host port 8083 avoids existing 8080/8091/8092.

## Setup on STB

ARM64, Docker Engine, Docker Compose v2, internet access, ~500MiB spare RAM.

```bash
cd /www/parkirkita
bash scripts/init-env.sh
# Do not commit or post .env; it has JWT and partner API secrets.
docker compose config --quiet
docker compose up -d --build core-service gateway
docker compose ps
bash scripts/smoke-test.sh
```

Useful checks:

```bash
docker compose logs --tail=50 core-service
curl http://localhost:8083/api/health
curl http://localhost:8083/api/parking
curl http://localhost:8083/openapi.json
```

API docs: `http://<STB_IP>:8083/docs`.

## Endpoint contract

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/api/health` | Public | Liveness and database check |
| GET | `/api/parking` | Public | List/search by lat,lon,radius_km |
| GET | `/api/parking/{id}` | Public | Location details |
| GET | `/api/parking/{id}/occupancy` | Public | Aggregated crowd occupancy |
| POST | `/api/parking/{id}/occupancy-reports` | JWT | Report empty/moderate/full, must claim location ≤500m |
| POST | `/api/illegal-reports` | JWT | Report improper parking/fees |
| GET | `/api/illegal-reports` | Public | List status of reports |
| POST | `/api/illegal-reports/{id}/confirmations` | JWT | Independent confirm/reject vote, proximity check |
| POST | `/api/auth/register` | Public | Create user |
| POST | `/api/auth/login` | Public | Receive JWT |
| GET | `/api/auth/me` | JWT | Current user |
| GET | `/api/public/parking/nearby` | `X-API-Key` | Partner integration endpoint |

Complete validation/schema: `/openapi.json`, human-readable `/docs`, and request examples in `api.http`.

## Obtaining partner access

Ask ParkirKita group for an individual `X-API-Key`. Administrator assigns one entry per partner in private `.env`:

```
PARTNER_API_KEYS=partner-one:<random-key>,partner-two:<another-random-key>
```

Do not expose the keys in GitHub or public documentation. After edits, run `docker compose up -d --force-recreate core-service`.

### Example partner request

```bash
curl -H 'X-API-Key: YOUR_ASSIGNED_KEY' \
  'https://kitamantap.stei.site/api/public/parking/nearby?lat=-6.8915&lon=107.6107&radius_km=3'
```

Without a key the request returns HTTP 401. Other group integration will consume this contract after the public URL is established.

## Cloudflare Tunnel (K02: host-installed systemd service)

The course assistant manages the Cloudflare dashboard and tunnel hostname. The group is **KitaMantap / K02**, and its public hostname is **`kitamantap.stei.site`** (not `.stei.fun`). The assistant provides a private tunnel token; it must never be committed or published. On this STB, `cloudflared` has been installed as a **host systemd service**, rather than deployed as a Docker container.

Required published-application route maintained by the assistant:

| Cloudflare setting | Value |
|---|---|
| Hostname | `kitamantap.stei.site` |
| Path pattern | `^/api(/.*)?$` |
| Origin service | **`http://localhost:8083`** |
| Public base URL | `https://kitamantap.stei.site/api` |

**IMPORTANT:** `http://localhost:80` is *not* the correct origin for this deployment: the host listens on **8083**, while port 80 exists only inside the Docker Nginx container. Using port 80 as origin produces HTTP 502. This change must be made in the course Cloudflare dashboard by the authorized assistant. The existing aaPanel route is unrelated and must not be changed while fixing API routing.

Verify the local API, the service, and the public URL independently:

```bash
systemctl is-active cloudflared
curl -i http://127.0.0.1:8083/api/health
curl -i https://kitamantap.stei.site/api/health
curl -i https://kitamantap.stei.site/api/parking
```

A working public deployment must return HTTP 200 for the public health check and parking list. **Do not claim public deployment is complete until verified.** Only `/api` is mapped by the current Cloudflare route. Local `/docs` and `/openapi.json` do not automatically become public; documentation can instead be supplied using this README and `api.http`, or the authorized assistant can explicitly add approved routes for them.

The STB currently receives internet via Windows ICS. The laptop must stay powered on and sharing internet for the tunnel to remain online; a direct router connection is preferable for reliable availability.

## Docker resource budget

- core-service: 320 MiB RAM, 0.60 CPU
- gateway: 64 MiB RAM, 0.20 CPU
- cloudflared on Armbian host: observed approximately 24 MiB RAM during local inspection; the optional Docker tunnel profile is not in use

Builds may consume additional short-term memory/storage. Check `docker info --format '{{.DockerRootDir}}'` and system partition space before building.

## GitHub publishing checklist

The repository contains **source only**: `.gitignore` excludes `.env`, `data/`, SQLite files and caches. Never upload `/etc/cloudflared/token`, private keys, database data or other local configuration. For GitHub, also include `README.pdf` as a readable report-format copy of this documentation.

## Security and operational cautions

- `.env` and `data/` are excluded by `.gitignore`; no real account/test secrets in repository.
- Passwords are salted PBKDF2 hashes; JWT secret must be random and private.
- Gateway has Nginx IP rate-limiting; when deployed behind Cloudflare, this is coarse and may aggregate requests under one tunnel IP.
- GPS latitude/longitude are claimed by clients, not cryptographically verified; sufficient for demo but not fraud-resistant.
- File/image uploads are not implemented (`photo_url` is an optional reference). Do not submit private images or real user personal data for demo.
- SQLite DB survives container restart in `/www/parkirkita/data`. Back it up while the application is stopped or use SQLite backup API.

## Developer / smoke testing

`bash scripts/smoke-test.sh` exercises read endpoints and an unauthorized partner request. `pytest` local tests cover registration, occupancy, anti-fraud rules, confirmation threshold, and partner API (pytest/httpx not part of production image). See `tests/`.

## Further work

Replace seeded examples with validated parking data (Overpass + contribution flow), enforce stronger location attestation and abuse prevention, add notifications/history/favourites, integrate partner services outside STB per Tugas 3, build PWAM Expo app and testing PDF.

# SmartCity Pollution — Web Application

Real-time, bilingual (Albanian / English) environmental dashboards, an
OpenStreetMap map with coloured zones, and machine-learning forecasts for the
sensor network in **Tirana, Elbasan and Korça**.

* **Backend:** Python 3.12, Django 6.1, Django REST Framework (ASGI/uvicorn)
* **Frontend:** Vue 3 single-page app (refactored from the provided `frontend/`) talking to the REST API
* **ML:** `ml_forecast/` — the provided gradient-boosting forecaster, refactored to read PostgreSQL
* **Real time:** new rows in the database (written by the ingestion service) → forecast worker (polls every `LIVE_DB_POLL_SECONDS`) → Redis → Server-Sent Events → browser
* **Data:** reads the PostgreSQL 16 + TimescaleDB database on the VM (`smart_city_schema`, written by the ingestion service)

This repository is one of **three**, deployed independently:

| Repository | Runs on | Role |
|---|---|---|
| `smart-city-pollution-raspberrypi` | each Pi | reads sensors; POSTs every reading to the ingestion API (HTTP) |
| `smartcity-pollution-ingestion` | VM (port 8000) | the **only writer** of `smart_city_schema` |
| **`smartcity-web`** (this) | VM (port 8080) | dashboards, map, ML forecasts; **only reads** the database |

```
 Raspberry Pi ──HTTP POST :8000──▶ smartcity-pollution-ingestion ──▶ PostgreSQL 16 / TimescaleDB (VM)
  (Tailscale)                                                              │ read-only (smartcity_web)
                                                                           ▼
                     forecast-worker ── polls new rows every 15 s ──▶ Redis pub/sub ──▶ SSE ──▶ browsers
                     (ML on every new hour / reading)                    backend ◀── frontend (nginx) :8080
```

All machines are in one **Tailscale** network. In this README and the
`.env.example` files, **`100.64.12.34` is an example** of the VM's Tailscale IP —
replace it with yours (`tailscale ip -4` on the VM).

---

## 1. What is in the box

| Folder | Contents |
|---|---|
| `backend/` | Django project `smartcity_web` + apps (MVC below), Dockerfile, entrypoint |
| `frontend/` | Vue 3 + Vite app, nginx Dockerfile |
| `ml_forecast/` | ML package `smartcity_ml`, CLI scripts, bundled dataset, **model registry** (`artifacts/`) |
| `config/` | **All configuration**: cities, time windows, colour thresholds, node display names, ML runtime, ML hyper-parameters, nginx |
| `db/init/` | Corrected schema, used **only** by the local demo database |
| `.github/workflows/ci-cd.yml` | test → build images → deploy to the VM |
| `docker-compose.yml` | VM / production stack |
| `docker-compose.local.yml` | Local demo: own database, demo history, reading simulator |

The ingestion service and the Raspberry Pi code are **not** part of this
repository any more; see their own repositories.

### MVC organisation (backend)

| Role | Where |
|---|---|
| **Model** | `apps/monitoring/models.py` — read-only mirrors of `smart_city_schema` tables · `apps/forecasting/models.py` — `ForecastRun`, `ForecastPoint`, `TrainingJob` (schema `webapp`) |
| **Business logic (services)** | `apps/monitoring/services/` (node registry, map state, zones, analytics, operations) · `apps/forecasting/services/` (ML bridge, forecast runs, training, worker) · `apps/realtime/services/` (Redis bus, live-event helpers) · `apps/core/services/` (YAML config, colour classification) |
| **Controller** | `apps/*/api/views.py` (REST endpoints) and `apps/*/api/urls.py` |
| **View** | the Vue SPA in `frontend/src/views/` (pages) and `frontend/src/components/` |

---

## 2. Features

### Public (no login)
* **Home** — animated hero, live KPIs, city cards with AQI rings, a live feed of incoming readings.
* **Map** (`/map`) — OpenStreetMap with:
  * **coloured zones** — green / yellow / orange / red — for **temperature, PM2.5 and PM10**, interpolated from each city's nodes;
  * **time selector:** now, 1 hour ago, 3 h, 6 h, 12 h, 1 day, 2 days, 3 days, last week, last 2 weeks, last month;
  * **at that moment** (snapshot) or **period average** (window) for every time;
  * **measured** or **ML forecast**: for *now*, the forecast +1 h … +72 h; for a past time, what the model *had predicted* for it (compare with the measured layer);
  * live markers that flash when a reading arrives (SSE), node side panel with all values and a 24 h chart.
* **Dashboards** — per-city KPIs; **per-node** charts (one line/bar per node, two nodes per city): trend (24 h / 3 d / 7 d / 30 d), daily mean by node (30 days), daily cycle by hour (14 days); WHO exceedance heat-strip per city, table of all nodes.
* **Forecast** — 72 h forecast per city or node with 80 % / 95 % intervals, 3-day outlook, best window of the next 24 h.
* **Advice** — audience-specific health advice (from the original front-end) for the current AQI and the coming hours.
* **About** — what is measured, how it works, OpenAPI link.

### Staff (login: `/staff/login`)
* **ML forecasts** — generate a forecast now (optionally with another model version), retrain from the database, activate model versions, held-out test metrics (MAE, RMSE, R², interval coverage), inspect any run per node/parameter with intervals, node eligibility and aliases.
* **Node dashboard** — status, completeness, failed payloads, null rates, hourly counts (7 days), latest raw values, recent ingest events — per node.
* **System status** — heartbeat of the forecast worker (database polling, forecast runs).
* Django admin for user management at `/django-admin/`.

Both languages are complete; the choice is remembered in the browser.

---

## 3. Deploy on the VM

### 3.1 Order and prerequisites
1. PostgreSQL 16 + TimescaleDB with `smart_city_schema`, **and the gateway fix**
   `sql/fix-gateway-id.sql` from the ingestion repository applied (without it
   the ingestion service cannot insert any reading).
2. The **ingestion service** running (`curl http://100.64.12.34:8000/health/ready/` → `ok`).
3. Docker Engine with Compose v2 on the VM, and Tailscale up.
4. Then this application.

### 3.2 Database access (once, as the postgres superuser)

```sql
CREATE ROLE smartcity_web LOGIN PASSWORD 'change-me-db-password';
GRANT CONNECT ON DATABASE smartcity TO smartcity_web;
-- sensor data: read only (written by the ingestion service)
GRANT USAGE ON SCHEMA smart_city_schema TO smartcity_web;
GRANT SELECT ON ALL TABLES IN SCHEMA smart_city_schema TO smartcity_web;
ALTER DEFAULT PRIVILEGES IN SCHEMA smart_city_schema GRANT SELECT ON TABLES TO smartcity_web;
-- the application's own schema (auth, forecasts)
CREATE SCHEMA webapp AUTHORIZATION smartcity_web;
```

`pg_hba.conf` must accept the Docker networks (e.g.
`host smartcity smartcity_web 172.16.0.0/12 scram-sha-256`) — the same as for
the ingestion service, which already connects through `host.docker.internal`.

### 3.3 Configure and start

```bash
unzip smartcity-web.zip && cd smartcity-web
```

```bash
cp .env.example .env
```

Edit `.env`:

| Setting | Value |
|---|---|
| `DJANGO_SECRET_KEY`, `DJANGO_SUPERUSER_PASSWORD` | your secrets |
| `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | include your VM Tailscale IP / DNS name |
| `POSTGRES_*` | database and the `smartcity_web` role |
| `APP_BIND_ADDRESS` | `0.0.0.0` for a public site, or the Tailscale IP for tailnet-only |

```bash
docker compose up -d --build
```

Open `http://100.64.12.34:8080` (your IP, port `APP_PORT`). Staff console:
`/staff/login` with `DJANGO_SUPERUSER_USERNAME` / `_PASSWORD`. API docs: `/api/docs/`.

```bash
curl http://localhost:8080/health/ready/
```

### 3.4 Ports
| Port (VM) | Service | Bound to |
|---|---|---|
| `APP_PORT` (8080) | web app + API (nginx) | `APP_BIND_ADDRESS` |
| 8000 | ingestion service (other repository) | its `API_BIND_ADDRESS` |

For HTTPS put a reverse proxy (Caddy, nginx, Traefik) in front of `APP_PORT`
and set `DJANGO_BEHIND_HTTPS_PROXY=true`.

---

## 4. Local demo (no VM needed)

```bash
cp .env.example .env
```

```bash
docker compose -f docker-compose.yml -f docker-compose.local.yml up --build
```

Adds a TimescaleDB with the corrected schema (`db/init/`), **demo history**
and a **simulator** that inserts one reading per node into the demo database
every `SIMULATOR_INTERVAL` seconds (there is no ingestion service locally).
Open <http://localhost:8080>. Ports are published on `127.0.0.1` only.

The forecast worker picks the simulated readings up by polling the database,
exactly as on the VM, and pushes them to the live map. Demo history comes from
`seed_demo_data`: real readings of the legacy network (`ml_forecast/data`,
Feb–Jun 2026) on six demo nodes, shifted to end one hour ago. It only runs with
`DEMO_MODE=true`.

Frontend development with hot reload (backend on port 8000):

```bash
cd frontend && npm install && npm run dev
```

---

## 5. Live updates and the Raspberry Pis

The Pis send every reading by **HTTP POST to the ingestion service** only; that
service stores it in `smart_city_schema`. This application never talks to the
Pis. Its `forecast-worker` polls the database every `LIVE_DB_POLL_SECONDS`
(default 15 s) for rows it has not seen yet, then:
* pushes each one to the browsers (Server-Sent Events: live markers, home feed,
  dashboards refresh);
* treats it as a forecast trigger (see section 6).

So a reading appears on the map at most about `LIVE_DB_POLL_SECONDS` after the
ingestion service stored it.

---

## 6. Machine learning (`ml_forecast/`)

The provided package (HistGradientBoosting + seasonal/persistence baselines,
recursive 72 h forecasts, time-aware validation, release gates, integrity-
checked bundles) was refactored, keeping the algorithms:

| Change | Why |
|---|---|
| `src/` → importable package `smartcity_ml` | used by Django and by the CLI |
| `db_source.py` — reads `environmental_measurements` (+ nodes, locations) into the original 16-column layout, timestamps converted to Europe/Tirane | train and predict from the VM database instead of XLSX/CSV |
| `registry.py` — versioned models in `artifacts/models/<version>/` + `active.json`, atomic activation | retrain without breaking the serving model; roll back from the staff page |
| `service.py` — network forecast with **node aliases** and canonical parameter keys | the bundled model knows legacy IDs (`raspberrypi_korce_1`); the Pis report as `korca_1` |
| a target with too little data is skipped instead of aborting training | e.g. pressure on a young network |
| code identity now covers only the model maths (`smartcity_ml/*` core) | adapters can change without invalidating models |

> **Important:** the `.joblib` in the uploaded ZIP **failed its own integrity
> check** — the code had been edited after training, so its loader refused it.
> A new **bootstrap model** was trained from the bundled
> `sensor_hourly_clean.csv` with the refactored code
> (`artifacts/models/20261125T233809Z-bootstrap`). Retrain from the database
> (staff page → *Retrain from database*) once your nodes have a few weeks of history.

**Performance.** The containers run the model with one math thread
(`OMP_NUM_THREADS=1`): the recursive forecast calls the model thousands of times
on single rows, and multi-threaded OpenMP made a 5 s run take ~10 minutes
(measured, 587 s vs 4.8 s). Keep `OMP_NUM_THREADS=1` when running the CLI too.

**Real time.** The `forecast-worker` re-forecasts the whole network (~5 s):
* when a node's reading (polled from the database) enters a **new hour**,
* at most every `min_interval_seconds` (300) after new readings, debounced 20 s,
* on a schedule (`schedule_minutes`, 60) and on staff request.
Settings: `config/ml/runtime.yaml`. Hyper-parameters: `config/ml/model_config.yaml`.

A node gets a forecast once it has enough recent history (the model checks
≥ 50 % coverage of the last 14 days); the staff page shows why a node is not
eligible (`LOW_OBSERVED_COVERAGE`, `STALE`, `UNKNOWN_SENSOR`).
UV and noise are forecast as raw ADC signals and only shown on staff pages.

CLI (outside Docker):

```bash
python ml_forecast/scripts/train_model.py --source db --days 180
```

```bash
python ml_forecast/scripts/predict.py --source db --output outputs/forecast.csv
```

---

## 7. Configuration (`config/`)

| File | Contents |
|---|---|
| `app.yaml` | cities (centre, zoom, zone radius, name spellings), node status rules, **time windows**, forecast horizons, OSM tile URL, zone cell size |
| `thresholds.yaml` | parameters (labels SQ/EN, units, icons, colours) and **green/yellow/orange/red bands** — PM per European AQI, temperature per thermal comfort |
| `nodes.yaml` | display names, coordinates and city per node name (DB values are used when absent) |
| `ml/runtime.yaml` | node aliases, forecast schedule/debounce, retention, retraining |
| `ml/model_config.yaml` | the ML model configuration (from the provided package) |
| `nginx/default.conf.template` | reverse proxy (SSE-aware) |

The folder is mounted read-only into the containers; YAML changes are picked
up within seconds (restart the frontend after nginx changes).

---

## 8. CI/CD (GitHub Actions)

`.github/workflows/ci-cd.yml`, on every push to `main`:
1. **Tests** — PostgreSQL + TimescaleDB service, Django checks, OpenAPI validation, 28 backend tests (including a real ML forecast and the per-node dashboard endpoints).
2. **Frontend build.**
3. **Images** — `ghcr.io/<owner>/<repo>-backend` and `-frontend`, tagged `sha-<commit>` and `latest`.
4. **Deploy** — joins Tailscale (optional, as in your Pi workflow), copies `docker-compose.yml` and `config/` to the VM, pulls the new images, `docker compose up -d`, waits for `/health/ready/`.

Repository settings → Secrets: `VM_HOST`, `VM_USER`, `VM_SSH_KEY`, optional
`VM_SSH_PORT`, `TAILSCALE_AUTHKEY`. Optional variable `VM_DEPLOY_DIR`
(default `/opt/smartcity-web`). The VM keeps its own `.env` in that directory
(created once from `.env.example`); the pipeline never overwrites it.

---

## 9. API

OpenAPI 3 at `/api/schema/`, Swagger UI `/api/docs/`, ReDoc `/api/redoc/`.

| Endpoint | |
|---|---|
| `GET /api/v1/config/` | cities, parameters, colour bands, time windows |
| `GET /api/v1/overview/` | KPIs and city summaries |
| `GET /api/v1/map/state/?when=1d&mode=window&source=measured` | nodes, cities and GeoJSON zones |
| `GET /api/v1/map/state/?source=forecast&horizon=24` | forecast layer |
| `GET /api/v1/timeseries/?city=tirana&param=pm25&period=7d` | bucketed series (city or `node=`) |
| `GET /api/v1/timeseries/nodes/?param=pm25&period=24h` | one bucketed series per node (Dashboards trend) |
| `GET /api/v1/analytics/{daily,diurnal}/` | daily mean / hour-of-day mean, per city (`cities`) and per node (`nodes`, `node_list`) |
| `GET /api/v1/analytics/exceedances/` | WHO exceedance hours per city and day |
| `GET /api/v1/forecasts/?city=korca&param=pm25` | 72 h forecast with intervals |
| `GET /api/v1/live/stream/` | Server-Sent Events (measurement / forecast / model) |
| `POST /api/v1/auth/login/` | staff JWT |
| `/api/v1/staff/...` | runs, models, training jobs, node health, system status (staff only) |

---

## 10. Tests

```bash
docker compose -f docker-compose.yml -f docker-compose.local.yml exec backend python manage.py test
```

---

## 11. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Page shows **"The service is starting…"** with `HTTP 502` | nginx cannot reach the backend yet (migrations / demo seed run first, ~30 s). The page opens by itself when the API answers. If it stays: `docker compose logs --tail 50 backend frontend` |
| Same page with `HTTP 400` | the host you open is missing in `DJANGO_ALLOWED_HOSTS` |
| Backend: `password authentication failed for user "smartcity_web"` (local demo) | the `db` volume was created earlier with other `POSTGRES_*` values; PostgreSQL applies them only on first start. Reset the demo database: `docker compose -f docker-compose.yml -f docker-compose.local.yml down` then `docker volume rm smartcity-web_pgdata` and start again |
| Same error on the VM | the role/password in PostgreSQL differs from `.env`: `ALTER ROLE smartcity_web PASSWORD '...'` |
| Docker Desktop lists a stopped `ingestion-1` in `smartcity-web` | leftover of the previous version (ingestion was bundled then). Remove it: add `--remove-orphans` to `docker compose ... up -d` |
| Readings stored but not on the map | wait `LIVE_DB_POLL_SECONDS`; `docker compose logs forecast-worker`; on the ingestion side `curl http://<vm>:8000/health/ready/`; is `fix-gateway-id.sql` applied? |
| Leftover `mqtt-listener` / `mosquitto` containers after upgrading | `docker compose up -d --remove-orphans`, then `docker volume rm smartcity-web_mosquitto-data` |

Useful checks:

```bash
curl -i http://localhost:8080/api/v1/config/
```

```bash
curl http://localhost:8080/health/ready/
```

## 12. Notes and limits
* OpenStreetMap's public tile servers have a [usage policy](https://operations.osmfoundation.org/policies/tiles/); for heavy traffic set your own tile server in `config/app.yaml`.
* Zones are interpolated from the few nodes of each city and fade with distance; nothing is painted farther than `zone_max_distance_m` from a node.
* Icons are bundled at build time (no runtime download); fonts load from Google Fonts and fall back to system fonts offline.
* The web application only **reads** sensor tables; all writes go through the ingestion service.
* nginx resolves the backend through Docker DNS on every request, so redeploying the backend alone never leaves the site answering 502.

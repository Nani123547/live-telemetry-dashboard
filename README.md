---
title: Live Telemetry Dashboard
sdk: docker
app_port: 7860
license: mit
---

# Live Telemetry Dashboard
A real-time synthetic sensor dashboard that makes data quality as visible as the charts.

**By Koteswararao Kanaparthi · Software Engineer · ML, data and cloud systems**

- **Live demo:** https://live-telemetry-dashboard.onrender.com/ (free hosting, so the first load after idle may be slow)
- **Recorded replay:** choose **Recorded replay** in the **Data source** menu
- **GitHub:** [Nani123547](https://github.com/Nani123547)

## Screenshots

### Overview
Connection status, stream controls and headline quality metrics.

![Dashboard overview with stream controls, devices online, pass rate and rejected readings](docs/screenshots/overview.png)

### Sensor signals
Fleet averages for temperature, vibration and pressure, built from validated readings only.

![Temperature, vibration and pressure charts](docs/screenshots/sensor-signals.png)

### Data quality and stream activity
Rejections by reason, alongside connection and simulation events.

![Rejection counts by reason and the stream activity log](docs/screenshots/data-quality.png)

## Features
- Temperature, vibration and pressure simulation: 300 devices by default, configurable from 1 to 1,000. This is a configuration limit, not a throughput claim.
- WebSocket controls to start, stop and resize an isolated per-browser simulation. Closing the connection discards its in-memory state.
- Pandas and NumPy checks reject missing/malformed, out-of-range, duplicate and late readings **before** aggregation. Rejection counters use that priority, so each rejected row is counted once.
- Three Chart.js fleet-average charts retain 60 ticks and update at approximately one-second intervals. "Accepted this tick" is an observed batch count, not a benchmark.
- Online means at least one **accepted** report in the previous five seconds. A fifth of devices intentionally goes quiet for 12 ticks every 45 running ticks. Stopping all reports ages the online count to zero.
- Connection status, exponential-backoff reconnects and automatic recorded replay after eight seconds of unavailability. Select **Live simulation** to retry from replay. A new connection starts a new session.
- A reproducible, bundled 60-frame synthetic recording works without a backend on GitHub Pages. Replay is clearly labeled; it includes a stopped stream and loops with counter resets.
- All browser dependencies are local. No paid APIs, API keys, broker, database, external fonts or CDN requests at runtime.

## Tech stack
Python 3.12, FastAPI, Uvicorn, WebSocket, Pandas, NumPy, vanilla HTML/CSS/JavaScript, Chart.js 4.4.9, pytest, Ruff, Docker, GitHub Actions.

## Architecture
```mermaid
flowchart LR
  Browser["Browser controls"] -->|WebSocket JSON| Session["Per-connection simulator"]
  Session --> Raw["Synthetic batches + injected faults"]
  Raw --> Gate["Pandas / NumPy quality gates"]
  Gate -->|accepted| Aggregate["Averages + online TTL"]
  Gate -->|rejected counts| Aggregate
  Aggregate -->|one frame per tick| UI["Chart.js + quality panel"]
  Sample["Bundled sample.json"] -->|replay, no backend| UI
```
Each device has one sensor type. Limits: temperature −40–125 °C; vibration 0–50 mm/s; pressure 80–1,200 kPa. Late means older than 10 seconds or more than 2 seconds in the future. Duplicate detection remembers the last 100,000 well-formed event IDs per session, including IDs from rejected events. These are illustrative rules, not a real sensor specification.

## Run locally
Install Python 3.12 first. From this repository on Windows:
```powershell
pwsh -NoProfile -ExecutionPolicy Bypass -File .\run.ps1
```
The first run creates `.venv` and installs packages, so it needs internet. Later runs work fully offline. Open **http://127.0.0.1:7860**. Stop with **Ctrl+C**.

On macOS/Linux, from this repository:
```bash
python3.12 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 7860
```
Static replay only, on any platform with Python:
```bash
python -m http.server 8080 --directory web
```
Open **http://127.0.0.1:8080/?mode=replay**. Use HTTP, not a double-clicked `file://` page.

### Two-minute demo
1. Open the local live app. Point out the connection badge, three charts and rejection counters.
2. Set 600 devices and click **Apply**. Read the observed counters without calling them a load benchmark.
3. Click **Stop stream**. The socket keeps sending status ticks; within about five seconds, online reaches zero. Click **Start stream**.
4. Choose **Recorded replay**. Explain that these are recorded synthetic frames, not live data.

### Tests and checks
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
node --check web/app.js
```
On Linux/macOS, use `.venv/bin/python` instead. Node is optional and used only for the JavaScript syntax check, not to run the app. Tests cover seeded simulation, injected faults, rule boundaries/priority, bounded deduplication, accounting, online expiry, sample reproducibility, static assets, WebSocket controls, invalid messages and client isolation.

Regenerate the recorded sample with `python scripts/record_sample.py` using your virtual-environment Python. This executes 60 time-stepped simulation ticks without waiting a minute; it is not a measured real-time load test.

## Deployment
**Preferred free live host: Render Free (Docker).** GitHub Pages hosts the static replay. Hugging Face Spaces are optional only if your account already has free Docker eligibility; this project does not require HF.

### Render Free — live WebSocket backend
1. Push this repo to public GitHub (`main`).
2. [Render](https://dashboard.render.com) → **New → Web Service** → connect the repo.
3. Runtime **Docker**, instance **Free**, health check path `/health`.
4. Or use Blueprint with included `render.yaml`. Container listens on **7860**.
5. Copy the `https://…onrender.com` URL; open `/health`, then the dashboard.

Free tier may spin down after ~15 minutes idle and wake slowly. Sessions are in-memory only. No API keys required. Do not add paid plans for this portfolio demo. Quotas/policies can change—confirm Free is still available in the UI.

### GitHub Pages — static replay (no Python)
1. Repo **Settings → Pages → Source → GitHub Actions**.
2. **Actions → Deploy replay to Pages → Run workflow** on `main`.
3. Open the Pages URL with `?mode=replay`.

Publishes only `web/`. Not a live WebSocket backend. Render auto-deploys from GitHub when enabled.

### Optional: Hugging Face Docker Space
Only if your account can create Docker Spaces at no cost. Port **7860**, `/health`, no secrets. Otherwise skip HF and use Render + Pages.

Provider refs: [Render Free](https://render.com/docs/free), [Pages workflows](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages), [HF Docker](https://huggingface.co/docs/hub/spaces-sdks-docker).

## Project structure
```text
app/                  FastAPI endpoint, simulator, validator, session aggregation
web/                  Dashboard, recorded sample, vendored Chart.js and its license
tests/                pytest unit and WebSocket integration tests
docs/screenshots/         README images
scripts/record_sample.py  Reproducible synthetic sample exporter
.github/workflows/    Tests and static Pages deployment
Dockerfile            Docker Space / Render container, port 7860
render.yaml           Optional Render Free Blueprint
run.ps1               One-command Windows setup and launch
requirements*.txt     Pinned direct Python dependencies
_local/               Private learning/deployment notes; ignored, never published
```

## Scope and honest limitations
All data is **fully synthetic**. This project does not use, resemble or claim access to any employer's systems, devices or data. It does not include ML inference, AWS integration, Kubernetes orchestration or a running Kafka broker.

There is no persistence, authentication, global shared fleet, alert delivery or production observability. Pandas work runs in the server event loop; many simultaneous sessions need profiling, admission limits and a separate producer. The current bounds do not prove production scale. Event IDs and dedupe state reset on reconnect. Fleet averages can hide individual anomalies.

At scale, I would split simulation/ingestion from delivery: producers → Kafka raw topic → validation consumers → accepted and rejected topics → windowed aggregates → WebSocket fan-out. Partitioning by device preserves per-device order; durable offset/checkpoint management and idempotent writes would be needed. That is a proposed evolution, **not something implemented here**.

MIT license. Chart.js retains its separate MIT notice in `web/vendor/Chart.js.LICENSE`.

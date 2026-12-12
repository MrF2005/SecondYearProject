# Interlink North

![Interlink North logo](frontend/public/images/interlinknorth-logo-flowing-ribbons.svg)

**SCC200 Group 8-2 — Lancaster University (2025/26).**
An integrated transport planner for the Lancaster / Preston / Blackpool /
Morecambe corridor that stitches together live bus GPS, live rail
movements, weather, and highway signage into a single map and journey
planner.

---

## What it does

- **Plan a journey** across bus, rail, or both — free-text origin and
  destination resolve against a 4,500+ stop NaPTAN index and a
  Dijkstra router that picks the fastest multi-modal path.
- **Watch it happen live** — bus positions stream in over SIRI-VM
  (SSE-pushed to the client, no polling gap) and train movements come
  straight off the Network Rail TRUST + TD feeds.
- **Departure boards** for every regional rail station with on-time
  / delayed / cancelled markers straight from live data.
- **Reliability view** — 7 days of movement history aggregated per
  hour-of-day so you can see which services usually run late.
- **Weather + road signage overlaid** on the map so you can see whether
  the M6 southbound is blocked before you plan a trip.
- **Accessibility-first UI** — colour-blind-safe palette, large touch
  targets on mobile, screen-reader labels, scheduled ("leave later") as
  well as "leave now" queries.

## Screenshots

Screenshots are captured from the running app on the Lancaster campus
network.

| View | Location |
| --- | --- |
| Journey planner | `frontend/public/images/screens/plan.png` |
| Live map (bus + rail) | `frontend/public/images/screens/live-map.png` |
| Departures board | `frontend/public/images/screens/departures.png` |
| Reliability dashboard | `frontend/public/images/screens/reliability.png` |

*(Screenshot files are produced on demand by the presentation team —
the live feeds need Lancaster VPN access so they can't be reproduced
off-campus.)*

## Feature matrix

| Feature | Backend service | Frontend view |
| --- | --- | --- |
| Free-text journey planning | `services/journey_planner.py` | [PlanJourneyView.jsx](frontend/src/components/PlanJourneyView.jsx) |
| Multi-modal routing (Dijkstra) | `live_data/graph.py` | same as above |
| Live bus GPS stream (SSE) | `routes/feed_routes.py::bus_positions_stream` | [LiveMapView.jsx](frontend/src/components/LiveMapView.jsx) |
| TRUST movements (0001–0008) | `live_data/feeds/stomp_listener.py` | `LiveMapView.jsx` |
| TD C-class berth stepping | `live_data/parsers/td.py` | `LiveMapView.jsx` |
| TD S-class signalling state | `routes/rail_routes.py::signal_state` | (data-only endpoint) |
| Departure boards | `services/rail_service.py::get_departures` | [DeparturesBoardView.jsx](frontend/src/components/DeparturesBoardView.jsx) |
| 7-day reliability history | `live_data/history.py` | *(dashboard under review)* |
| Weather + road VMS | `live_data/feeds/{weather,road}_poller.py` | [AlertsView.jsx](frontend/src/components/AlertsView.jsx) |
| Account + saved journeys | `services/account_service.py` | [ProfileView.jsx](frontend/src/components/ProfileView.jsx) |

## Architecture at a glance

```
┌──────────────────────────────────────────────────────────────────┐
│                       React + Vite SPA                           │
│   PlanJourneyView  │  LiveMapView  │  DeparturesBoardView  │ …  │
└────────────┬──────────────────┬───────────────────┬──────────────┘
             │ fetch             │ EventSource       │ fetch
┌────────────▼──────────────────▼───────────────────▼──────────────┐
│                     Flask 3.1 backend                            │
│   Blueprints: bus / rail / accounts / feeds / accessibility      │
│   Rate-limit (flask-limiter) • CSP (flask-talisman) • Compress   │
│   In-memory DataStore (TTL-evicted) + SQLite history.db          │
└────────────┬──────────────┬──────────────┬───────────────────────┘
             │ STOMP         │ HTTP poll    │ SQLite WAL
             ▼              ▼              ▼
   TRAIN_MVT_ALL_TOC   /bus/live/{noc}   history.db (7-day rolling)
   TD_ALL_SIG_AREA      /rail/departures
   VSTP_ALL             /weather, /road/vms
   TSR_ALL_ROUTE
```

- **Feeds**: `live_data/feeds/*` — each runs as its own background
  thread; STOMP for push, HTTP poller for pull.
- **Parsers**: `live_data/parsers/*` — one module per feed type;
  normalise into the dataclasses in `live_data/models.py`.
- **Store**: `live_data/store.py` — thread-safe in-memory map with
  per-feed TTLs; the HTTP layer reads snapshots from here.
- **Planner**: `services/journey_planner.py` — Dijkstra over the
  combined bus + rail graph.
- **Talisman + rate-limit** sit in `backend/app.py` and
  `backend/extensions.py`.

## Quickstart

Live feeds require **Lancaster University VPN** or a saved snapshot from
a teammate. The app boots without them and serves static data instead.

### Lab machine / demo quickstart

On a locked-down lab box (Python 3.12 present, no Node): clone and run
the one-shot launcher. It creates the venv, installs backend deps, writes
a `.env` with a random `SECRET_KEY` on first run, and starts Flask on
`0.0.0.0:5001` serving the prebuilt SPA out of `frontend/dist/`.

```bash
git clone https://github.com/noahsmeacock-bit/scc200project.git
cd scc200project
./scripts/lab-run.sh      # then open http://localhost:5001/
```

If Podman is available, you can run the same stack in a container
instead — create `backend/.env` first (the compose file references it
via `env_file`):

```bash
cp backend/.env.example backend/.env      # then edit SECRET_KEY
podman compose up --build
```

### Prerequisites

- Python 3.12
- Node 20.19+ (needed for Vitest 4 / jsdom 26)
- `.env` file with at least `SECRET_KEY=<any random string>`

### Backend

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env    # then edit SECRET_KEY
python app.py           # binds 0.0.0.0:5001
```

### Frontend (dev)

```bash
cd frontend
npm install
npm run dev             # Vite dev server with /api proxy to localhost:5001
```

### Production build

```bash
cd backend && PRODUCTION=true python app.py
```

Flask serves the built SPA straight out of `frontend/dist/`, which is
the mode used by the Docker image. `frontend/dist/` is committed so the
lab demo doesn't need Node; if you change anything under `frontend/src/`,
re-run `npm run build` and commit the updated `frontend/dist/` alongside
your source change — CI does not rebuild it.

### Tests

```bash
# Backend
cd backend && python -m pytest tests/ -v          # 44 tests
# Frontend
cd frontend && npm test                           # 51 tests
```

## Docs and policies

- [docs/SECURITY_SELF_ASSESSMENT.md](docs/SECURITY_SELF_ASSESSMENT.md) —
  14-principle NCSC Software Security Code of Practice self-assessment.
- [SECURITY.md](SECURITY.md) — vulnerability disclosure policy.
- [SUPPORT.md](SUPPORT.md) — support lifecycle.
- [INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md) — incident playbook.
- [CHANGELOG.md](CHANGELOG.md) — release notes.
- [ACCESSIBILITY_GUIDE.md](ACCESSIBILITY_GUIDE.md) — accessibility
  design decisions.
- [docs/AI_USAGE.md](docs/AI_USAGE.md) — AI-assistance provenance log.

## Team (SCC200 Group 8)

Lancaster University — 2025/26. Contributors are listed in the GitHub
repository. Specific feature ownership is recorded in commit history;
use `git log` / `git blame` to attribute individual changes.

## AI assistance disclosure

Some documentation and test scaffolding in this repository was drafted
with the assistance of Anthropic's Claude models (Sonnet 4.6 and Opus
4.7). Every AI-assisted file carries a `AI-assisted` header comment on
the first line listing the model and date, and every contribution was
reviewed and edited by a human author before merging. See
[docs/AI_USAGE.md](docs/AI_USAGE.md) for a file-by-file log.

## Licence

See [LICENSE](LICENSE).

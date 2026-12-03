# Evently Dashboard

Evently's developer dashboard for incoming events, webhook endpoints, delivery attempts, and publishing test events.

## Run locally

Use Node.js `20.19+` on Node 20, or `22.12+` on Node 22 and newer.

```bash
cd frontend
npm ci
npm run dev
```

Open the local address printed by Vite. On first use the dashboard opens in Demo mode with linked sample data and simulated operations. Use the mode selector to switch to Live. Theme, date format, timezone, table density, and mode are browser-local preferences.

## Connect the Live API

The default development proxy sends `/api/*` to `http://localhost:8000`. The sidebar's API Docs link opens FastAPI's Swagger UI through the same proxy.

Copy `.env.example` to `.env.local` to override configuration. Set `API_PROXY_TARGET` to change the development proxy target. Set `VITE_API_BASE_URL` to use a browser-accessible API URL directly. For production builds, set that URL before building or configure the deployment gateway to route `/api/*` to FastAPI and `/openapi.json` to the Swagger schema. Serve `index.html` for dashboard routes such as `/events/123` and `/deliveries/456`. A separate API origin needs CORS for the dashboard origin.

Start the local database and API from the repository root.

```bash
docker compose up -d db
uv run alembic upgrade head
uv run --with uvicorn uvicorn main:app --port 8000
```

The API queues deliveries when you publish an event. Run the delivery worker in a separate terminal from the repository root.

```bash
uv run python worker.py
```

In Live mode, the dashboard shows event history, delivery details and attempt history, and lets you register endpoints and publish events. Follow the event link in Playground to watch its deliveries. Live delivery views refresh while deliveries are pending or scheduled for retry. API errors stay visible in Live mode. Overview aggregates and endpoint listing still require additional APIs. The API requirements document the current worker defects that can leave deliveries pending. [API requirements](../API_REQUIREMENTS.md)

## Verify and build

```bash
npm run typecheck
npm run build
npm run preview
```

The production build is written to `dist/`.

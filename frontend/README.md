# CyberRange — Frontend

React + TypeScript + Vite + Tailwind CSS (v3). Talks to the CyberRange FastAPI backend through `src/api/`. Pages still use mock data until each integration phase lands (see `src/data/README.md`).

## Run
    npm install
    npm run dev      # http://localhost:5173
    npm run build
    npm test         # unit tests (mocked fetch)

## Connecting to the backend
Start the FastAPI server (`uvicorn app.main:app --port 8000`). In development the browser calls
`/api/v1/...` on the Vite origin and Vite proxies it to `VITE_BACKEND_URL` (default
`http://localhost:8000`), so the backend needs no CORS setup. Copy `.env.example` to `.env` to
change it. In production set `VITE_API_BASE_URL` to the full API URL.

Integration tests run the real client against a live backend. Use a throwaway database only:

    CR_API_URL=http://localhost:8000/api/v1 npm test

## API layer (src/api)
- client.ts  — the only code that calls fetch: bearer header, JSON, timeout, error mapping
- errors.ts  — ApiError (kind, status, fieldErrors, userMessage)
- types.ts   — TypeScript shapes of the backend responses
- health.ts  — health-check service

## Structure
- src/components  — AppLayout (sidebar + top bar), ui.tsx (shared components)
- src/context     — ThemeContext (light/dark/system, persisted), ToastContext
- src/pages       — one file per screen group
- src/data/mock.ts — mock data; replace with API calls (see `TODO` comments)

## Backend hooks to wire later
Login/Register (Auth.tsx), lab start/stop + terminal (Labs.tsx), CTF flag validation (CTF.tsx, must be server-side).

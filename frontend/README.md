# CyberRange — Frontend

React + TypeScript + Vite + Tailwind CSS (v3). Mock data only; no backend yet.

## Run
    npm install
    npm run dev      # http://localhost:5173
    npm run build

## Structure
- src/components  — AppLayout (sidebar + top bar), ui.tsx (shared components)
- src/context     — ThemeContext (light/dark/system, persisted), ToastContext
- src/pages       — one file per screen group
- src/data/mock.ts — mock data; replace with API calls (see `TODO` comments)

## Backend hooks to wire later
Login/Register (Auth.tsx), lab start/stop + terminal (Labs.tsx), CTF flag validation (CTF.tsx, must be server-side).

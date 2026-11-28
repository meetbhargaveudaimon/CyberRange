/**
 * Where the backend lives.
 *
 * Development: leave VITE_API_BASE_URL unset. Requests go to the relative path "/api/v1",
 * and the Vite dev server forwards them to the backend (see vite.config.ts). The browser
 * only ever talks to its own origin, so the backend needs no CORS setup.
 *
 * Production: set VITE_API_BASE_URL to the full backend URL (for example
 * "https://api.example.com/api/v1"), or serve frontend and backend from one domain.
 */
export const API_BASE_URL: string = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/+$/, '');

/** A request that takes longer than this is cancelled and reported as a network error. */
export const REQUEST_TIMEOUT_MS = 15_000;

/**
 * Where the access token lives: in a variable (memory) and mirrored to sessionStorage.
 *
 * - Memory is what the API client reads on every request.
 * - sessionStorage survives a page reload but is cleared when the tab closes. It is the only
 *   place the token is persisted. localStorage is deliberately not used.
 * - Every storage call is wrapped in try/catch because sessionStorage can be unavailable
 *   (private windows, blocked site data).
 * The token is never logged.
 */
const KEY = 'cr-access-token';

let memoryToken: string | null = null;
let loadedFromStorage = false;

export function getToken(): string | null {
  if (!loadedFromStorage) {
    loadedFromStorage = true;
    try {
      memoryToken = sessionStorage.getItem(KEY);
    } catch {
      memoryToken = null;
    }
  }
  return memoryToken;
}

export function setToken(token: string): void {
  memoryToken = token;
  loadedFromStorage = true;
  try {
    sessionStorage.setItem(KEY, token);
  } catch {
    /* keep the memory copy; the session just will not survive a reload */
  }
}

export function clearToken(): void {
  memoryToken = null;
  loadedFromStorage = true;
  try {
    sessionStorage.removeItem(KEY);
  } catch {
    /* nothing to clear */
  }
}

/** Test helper: forget the in-memory copy so the next getToken() re-reads sessionStorage (simulates a reload). */
export function resetSessionForTests(): void {
  memoryToken = null;
  loadedFromStorage = false;
}

/**
 * One error type for every failed request, so pages never parse raw responses.
 *
 * FastAPI reports errors in three shapes:
 *   { "detail": "Invalid email or password" }                      (HTTPException with a message)
 *   { "detail": [ { "loc": ["body","password"], "msg": "…" } ] }   (422 validation errors)
 *   { "detail": { "status": "unhealthy", … } }                      (HTTPException with an object)
 * parseErrorBody() turns all three into a message plus per-field errors for forms.
 */

export type ApiErrorKind =
  | 'network' // server unreachable, timed out, or sent something that is not JSON
  | 'unauthorized' // 401: missing, invalid or expired token, or wrong credentials
  | 'forbidden' // 403: signed in but not allowed (wrong role, inactive account)
  | 'not_found' // 404
  | 'conflict' // 409: for example an email that is already registered
  | 'validation' // 400/422: the request data was rejected
  | 'server' // 5xx
  | 'unknown';

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  /** HTTP status, or 0 when no response arrived. */
  readonly status: number;
  /** Field name to message, for example { password: "String should have at least 8 characters" }. */
  readonly fieldErrors: Record<string, string>;
  /** The server's own message when it sent one. */
  readonly detail: string | null;

  constructor(kind: ApiErrorKind, status: number, detail: string | null, fieldErrors: Record<string, string> = {}) {
    super(detail ?? defaultMessage(kind));
    this.name = 'ApiError';
    this.kind = kind;
    this.status = status;
    this.detail = detail;
    this.fieldErrors = fieldErrors;
  }

  /** Text that is safe to show a learner. Prefers the server's message for 4xx errors. */
  get userMessage(): string {
    if (this.kind === 'validation') return 'Please check the highlighted fields.';
    if (this.kind === 'server' || this.kind === 'network' || this.kind === 'unknown') return defaultMessage(this.kind);
    return this.detail ?? defaultMessage(this.kind);
  }
}

function defaultMessage(kind: ApiErrorKind): string {
  switch (kind) {
    case 'network': return 'Cannot reach the server. Check your connection and try again.';
    case 'unauthorized': return 'Your session has expired. Please sign in again.';
    case 'forbidden': return 'You do not have permission to do that.';
    case 'not_found': return 'We could not find what you asked for.';
    case 'conflict': return 'That conflicts with existing data.';
    case 'validation': return 'Some of the information you entered is not valid.';
    case 'server': return 'Something went wrong on our side. Please try again.';
    default: return 'Something went wrong. Please try again.';
  }
}

export function kindForStatus(status: number): ApiErrorKind {
  if (status === 401) return 'unauthorized';
  if (status === 403) return 'forbidden';
  if (status === 404) return 'not_found';
  if (status === 409) return 'conflict';
  if (status === 400 || status === 422) return 'validation';
  if (status >= 500) return 'server';
  return 'unknown';
}

interface ValidationItem { loc?: unknown; msg?: unknown }

/** Reads a FastAPI error body (already parsed from JSON, or null) into a message and field errors. */
export function parseErrorBody(body: unknown): { detail: string | null; fieldErrors: Record<string, string> } {
  const detail = body && typeof body === 'object' ? (body as { detail?: unknown }).detail : undefined;

  if (typeof detail === 'string') return { detail, fieldErrors: {} };

  if (Array.isArray(detail)) {
    const fieldErrors: Record<string, string> = {};
    for (const item of detail as ValidationItem[]) {
      const loc = Array.isArray(item.loc) ? item.loc : [];
      // loc looks like ["body", "password"]; the last entry is the field name.
      const field = String(loc[loc.length - 1] ?? 'request');
      if (typeof item.msg === 'string' && !(field in fieldErrors)) fieldErrors[field] = item.msg;
    }
    return { detail: null, fieldErrors };
  }

  if (detail && typeof detail === 'object') {
    const nested = (detail as { message?: unknown; detail?: unknown }).message ?? (detail as { detail?: unknown }).detail;
    return { detail: typeof nested === 'string' ? nested : null, fieldErrors: {} };
  }

  return { detail: null, fieldErrors: {} };
}

import { api } from './client';
import type { DatabaseHealthResponse, HealthResponse } from './types';

/** Is the API process up? Public, needs no sign-in. */
export const checkApi = (signal?: AbortSignal) =>
  api.get<HealthResponse>('/health', { auth: false, signal });

/** Can the API reach its database? Public. Answers 503 when it cannot. */
export const checkDatabase = (signal?: AbortSignal) =>
  api.get<DatabaseHealthResponse>('/health/database', { auth: false, signal });

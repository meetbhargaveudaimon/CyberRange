import { api } from './client';
import type { LoginRequest, RegisterRequest, TokenResponse, UserResponse } from './types';

/** POST /auth/register. Returns the new user only: the backend does not issue a token here. */
export const registerRequest = (body: RegisterRequest) =>
  api.post<UserResponse>('/auth/register', body, { auth: false });

/** POST /auth/login. Public, so no token is attached. */
export const loginRequest = (body: LoginRequest) =>
  api.post<TokenResponse>('/auth/login', body, { auth: false });

/** GET /users/me. Uses the stored token; this is how a session is validated after a reload. */
export const fetchMe = (signal?: AbortSignal) => api.get<UserResponse>('/users/me', { signal });

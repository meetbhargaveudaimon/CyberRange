import { describe, expect, it } from 'vitest';
import { ApiError, kindForStatus, parseErrorBody } from './errors';

describe('parseErrorBody', () => {
  it('reads a string detail', () => {
    expect(parseErrorBody({ detail: 'Invalid email or password' })).toEqual({ detail: 'Invalid email or password', fieldErrors: {} });
  });
  it('turns a 422 list into field errors keyed by the last loc entry', () => {
    const body = { detail: [
      { loc: ['body', 'password'], msg: 'String should have at least 8 characters', type: 'string_too_short' },
      { loc: ['body', 'email'], msg: 'value is not a valid email address', type: 'value_error' },
    ] };
    expect(parseErrorBody(body)).toEqual({
      detail: null,
      fieldErrors: { password: 'String should have at least 8 characters', email: 'value is not a valid email address' },
    });
  });
  it('reads an object detail (database health 503)', () => {
    expect(parseErrorBody({ detail: { status: 'unhealthy', database: 'connection failed' } })).toEqual({ detail: null, fieldErrors: {} });
  });
  it('survives null, empty and unexpected bodies', () => {
    expect(parseErrorBody(null).detail).toBeNull();
    expect(parseErrorBody({}).detail).toBeNull();
    expect(parseErrorBody('oops').detail).toBeNull();
  });
});

describe('kindForStatus', () => {
  it.each([[401, 'unauthorized'], [403, 'forbidden'], [404, 'not_found'], [409, 'conflict'], [422, 'validation'], [400, 'validation'], [500, 'server'], [503, 'server'], [418, 'unknown']])(
    '%i -> %s', (status, kind) => expect(kindForStatus(status)).toBe(kind));
});

describe('ApiError.userMessage', () => {
  it('shows the server message for 4xx errors', () => {
    expect(new ApiError('conflict', 409, 'Email already registered').userMessage).toBe('Email already registered');
  });
  it('hides server internals for 5xx and network failures', () => {
    expect(new ApiError('server', 500, 'Traceback...').userMessage).not.toContain('Traceback');
    expect(new ApiError('network', 0, null).userMessage).toMatch(/Cannot reach the server/);
  });
});

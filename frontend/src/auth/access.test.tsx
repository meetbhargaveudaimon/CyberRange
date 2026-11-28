import { renderToString } from 'react-dom/server';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import type { UserRole, UserResponse } from '../api/types';
import { AuthContext, type AuthCtx } from '../context/auth';
import { PublicOnly, RequireAuth } from '../components/RouteGuards';
import { decideAccess } from './access';

const mkUser = (role: UserRole): UserResponse => ({ id: 'u', full_name: 'T', email: 't@e.co', role, is_active: true, created_at: '' });
const ctx = (over: Partial<AuthCtx>): AuthCtx => ({
  user: null, token: null, isAuthenticated: false, isLoading: false,
  login: async () => mkUser('learner'), register: async () => ({ status: 'created_only', user: mkUser('learner') }), logout: () => {}, ...over,
});

describe('decideAccess', () => {
  it('waits while the session is being restored', () => expect(decideAccess({ isLoading: true, user: null })).toBe('loading'));
  it('sends signed-out visitors to login', () => expect(decideAccess({ isLoading: false, user: null })).toBe('login'));
  it('allows any signed-in role when no roles are required', () => {
    for (const r of ['learner', 'instructor', 'admin'] as const) expect(decideAccess({ isLoading: false, user: { role: r } })).toBe('allow');
  });
  it('allows only the listed roles', () => {
    expect(decideAccess({ isLoading: false, user: { role: 'admin' } }, ['admin'])).toBe('allow');
    expect(decideAccess({ isLoading: false, user: { role: 'learner' } }, ['admin'])).toBe('forbidden');
    expect(decideAccess({ isLoading: false, user: { role: 'instructor' } }, ['admin'])).toBe('forbidden');
    expect(decideAccess({ isLoading: false, user: { role: 'instructor' } }, ['instructor', 'admin'])).toBe('allow');
  });
});

/** Render the guard on the server with a chosen auth state; protected content must appear only when allowed. */
function renderGuard(auth: Partial<AuthCtx>, roles?: readonly UserRole[]) {
  return renderToString(
    <AuthContext.Provider value={ctx(auth)}>
      <MemoryRouter initialEntries={['/secret']}>
        <Routes>
          <Route path="/secret" element={<RequireAuth roles={roles}><p>SECRET CONTENT</p></RequireAuth>} />
          <Route path="/login" element={<p>LOGIN PAGE</p>} />
        </Routes>
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

describe('RequireAuth', () => {
  it('shows a loading state, not the content or login, while restoring', () => {
    const html = renderGuard({ isLoading: true });
    expect(html).toContain('Restoring your session');
    expect(html).not.toContain('SECRET CONTENT');
    expect(html).not.toContain('LOGIN PAGE');
  });
  it('does not render protected content for a signed-out visitor', () => {
    expect(renderGuard({})).not.toContain('SECRET CONTENT');
  });
  it('renders content for a signed-in user', () => {
    expect(renderGuard({ user: mkUser('learner'), isAuthenticated: true })).toContain('SECRET CONTENT');
  });
  it('blocks a learner from an admin-only route and says why', () => {
    const html = renderGuard({ user: mkUser('learner'), isAuthenticated: true }, ['admin']);
    expect(html).not.toContain('SECRET CONTENT');
    expect(html).toContain('do not have access');
  });
  it('lets an admin into an admin-only route', () => {
    expect(renderGuard({ user: mkUser('admin'), isAuthenticated: true }, ['admin'])).toContain('SECRET CONTENT');
  });
});

describe('PublicOnly', () => {
  const render = (auth: Partial<AuthCtx>) => renderToString(
    <AuthContext.Provider value={ctx(auth)}>
      <MemoryRouter><PublicOnly><p>LOGIN FORM</p></PublicOnly></MemoryRouter>
    </AuthContext.Provider>);
  it('shows the form to signed-out visitors', () => expect(render({})).toContain('LOGIN FORM'));
  it('hides the form from signed-in users', () => expect(render({ user: mkUser('learner'), isAuthenticated: true })).not.toContain('LOGIN FORM'));
  it('does not flash the form while restoring', () => expect(render({ isLoading: true })).not.toContain('LOGIN FORM'));
});

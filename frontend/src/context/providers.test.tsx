import { renderToString } from 'react-dom/server';
import { describe, expect, it } from 'vitest';
import type { UserResponse, UserRole } from '../api/types';
import { AuthContext, type AuthCtx } from './auth';
import { DemoProgressProvider } from './DemoProgressContext';
import { useDemoProgress } from './demo';
import { useXp } from './xp';
import { XpProvider } from './XpContext';

const mkUser = (role: UserRole, id = 'u1'): UserResponse => ({ id, full_name: 'T', email: 't@e.co', role, is_active: true, created_at: '' });
const auth = (user: UserResponse | null): AuthCtx => ({
  user, token: user ? 'tok' : null, isAuthenticated: user !== null, isLoading: false,
  login: async () => mkUser('learner'), register: async () => ({ status: 'created_only', user: mkUser('learner') }), logout: () => {},
});

/** Server rendering runs no effects, so this shows exactly what the first paint contains. */
function Probe() {
  const { view } = useXp();
  const demo = useDemoProgress();
  const total = view.kind === 'ready' ? String(view.data.total_xp) : 'none';
  return <p data-view={view.kind} data-done={demo.done.join(',')} data-solved={demo.solved.join(',')} data-total-xp={total} />;
}
const paint = (user: UserResponse | null) => renderToString(
  <AuthContext.Provider value={auth(user)}><XpProvider><DemoProgressProvider><Probe /></DemoProgressProvider></XpProvider></AuthContext.Provider>,
);

describe('provider order and first paint', () => {
  it('signed out: nothing to show, no XP', () => {
    const html = paint(null);
    expect(html).toContain('data-view="signed_out"');
    expect(html).toContain('data-total-xp="none"');
  });

  it('a learner starts in a loading state, never with someone else\'s or an invented XP value', () => {
    const html = paint(mkUser('learner'));
    expect(html).toContain('data-view="loading"');
    expect(html).toContain('data-total-xp="none"');
    expect(html).not.toContain('340');
  });

  it.each(['instructor', 'admin'] as const)('a %s has no XP and nothing is requested for them', (role) => {
    expect(paint(mkUser(role))).toContain('data-view="not_applicable"');
  });

  it('demo progress starts empty: no invented seeds', () => {
    const html = paint(mkUser('learner'));
    expect(html).toContain('data-done=""');
    expect(html).toContain('data-solved=""');
  });
});

describe('using a hook outside its provider', () => {
  it('useXp and useDemoProgress say which provider is missing', () => {
    const Bare = () => { useXp(); return null; };
    const BareDemo = () => { useDemoProgress(); return null; };
    expect(() => renderToString(<Bare />)).toThrow('useXp must be used inside <XpProvider>');
    expect(() => renderToString(<BareDemo />)).toThrow('useDemoProgress must be used inside <DemoProgressProvider>');
  });
});

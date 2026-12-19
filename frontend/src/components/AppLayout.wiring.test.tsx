import { renderToString } from 'react-dom/server';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import type { UserResponse, XpSummary } from '../api/types';
import { AuthContext, type AuthCtx } from '../context/auth';
import { XpContext, type XpCtx } from '../context/xp';
import type { ResourceView } from '../lib/xpState';
import AppLayout from './AppLayout';

/**
 * AppLayout must hand the SAME view and a working Retry to both XP pieces. The pieces themselves are replaced by
 * recorders here, because without a DOM the only way to press Retry is to call the function AppLayout passed down.
 */
const seen = vi.hoisted(() => ({ sidebar: [] as Array<{ view: unknown; collapsed: boolean; onRetry: () => void }>, header: [] as Array<{ view: unknown; onRetry: () => void }> }));
vi.mock('./XpStatus', () => ({
  SidebarRankCard: (p: { view: unknown; collapsed: boolean; onRetry: () => void }) => { seen.sidebar.push(p); return null; },
  HeaderXpStatus: (p: { view: unknown; onRetry: () => void }) => { seen.header.push(p); return null; },
}));

const user: UserResponse = { id: 'u1', full_name: 'T', email: 't@e.co', role: 'learner', is_active: true, created_at: '' };
const auth: AuthCtx = {
  user, token: 'tok', isAuthenticated: true, isLoading: false,
  login: async () => user, register: async () => ({ status: 'created_only', user }), logout: () => {},
};

describe('AppLayout wiring', () => {
  it('passes the XP view to the sidebar and the header, and Retry asks the server again (forced, not age-limited)', () => {
    const view: ResourceView<XpSummary> = { kind: 'error', failure: { kind: 'server', message: 'x' } };
    const refresh = vi.fn(async () => {});
    const refreshIfStale = vi.fn(async () => {});
    const xp: XpCtx = { view, refresh, refreshIfStale };
    renderToString(
      <AuthContext.Provider value={auth}><XpContext.Provider value={xp}>
        <MemoryRouter initialEntries={['/app']}><Routes><Route path="/app" element={<AppLayout />}><Route index element={<p />} /></Route></Routes></MemoryRouter>
      </XpContext.Provider></AuthContext.Provider>,
    );

    expect(seen.sidebar).toHaveLength(1); // the mobile drawer is closed on first paint
    expect(seen.sidebar[0].view).toBe(view);
    expect(seen.sidebar[0].collapsed).toBe(false);
    expect(seen.header).toHaveLength(1);
    expect(seen.header[0].view).toBe(view);

    seen.sidebar[0].onRetry();
    seen.header[0].onRetry();
    expect(refresh).toHaveBeenCalledTimes(2);
    expect(refreshIfStale).not.toHaveBeenCalled();
  });
});

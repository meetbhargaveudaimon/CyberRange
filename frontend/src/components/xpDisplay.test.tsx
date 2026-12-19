import { isValidElement, type ReactElement, type ReactNode } from 'react';
import { renderToString } from 'react-dom/server';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import type { UserResponse, UserRole, XpSummary } from '../api/types';
import { XP_ACTIVE_TODAY, XP_FRESH_LEARNER, XP_GOAL_MET, XP_STREAK_AT_RISK } from '../api/xp.fixtures';
import { AuthContext, type AuthCtx } from '../context/auth';
import { XpContext, type XpCtx } from '../context/xp';
import type { ResourceFailure, ResourceView } from '../lib/xpState';
import AppLayout from './AppLayout';
import { RankBadge, StreakChip } from './game';
import { HeaderXpStatus, SidebarRankCard } from './XpStatus';

/** React puts `<!-- -->` between adjacent text nodes when it renders to a string. Remove them so assertions read as the text a person sees. */
const render = (el: ReactElement) => renderToString(el).replace(/<!-- -->/g, '');

/**
 * Render tests for the XP parts of the app shell. Vitest runs in Node with no DOM, so these render to a string:
 * they check what each state draws, not what happens on click or while fetching. The click wiring is checked
 * separately by walking the element tree for the Retry button.
 */

const FAILURE: ResourceFailure = { kind: 'server', message: 'The service is temporarily unavailable. Please try again shortly.' };
const ready = (data: XpSummary, failure: ResourceFailure | null = null): ResourceView<XpSummary> => ({ kind: 'ready', data, fetchedAt: 1, refreshing: false, failure });
const LOADING: ResourceView<XpSummary> = { kind: 'loading' };
const ERROR: ResourceView<XpSummary> = { kind: 'error', failure: FAILURE };
const SIGNED_OUT: ResourceView<XpSummary> = { kind: 'signed_out' };
const NOT_APPLICABLE: ResourceView<XpSummary> = { kind: 'not_applicable' };

const noop = () => {};
const side = (view: ResourceView<XpSummary>, collapsed = false) =>
  render(<MemoryRouter><SidebarRankCard view={view} collapsed={collapsed} onRetry={noop} /></MemoryRouter>);
const head = (view: ResourceView<XpSummary>) => render(<HeaderXpStatus view={view} onRetry={noop} />);

describe('sidebar rank card', () => {
  it('loading: a skeleton, no numbers, announced as busy', () => {
    const html = side(LOADING);
    expect(html).toContain('skeleton');
    expect(html).toContain('aria-busy="true"');
    expect(html).toContain('Loading your level');
    expect(html).not.toMatch(/XP to go/);
    expect(html).not.toContain('<svg');
  });

  it('loading keeps the badge-sized space in both widths, so the card does not jump', () => {
    expect(side(LOADING, false)).toContain('h-[52px] w-[52px]');
    expect(side(LOADING, true)).toContain('h-[38px] w-[38px]');
  });

  it('error with nothing loaded: says XP is unavailable, shows the reason and a Retry button, no numbers', () => {
    const html = side(ERROR);
    expect(html).toContain('XP unavailable');
    expect(html).toContain(FAILURE.message);
    expect(html).toContain('Retry');
    expect(html).not.toContain('<svg role="img"');
    expect(html).not.toMatch(/Level \d/);
  });

  it('error when collapsed: only an icon button, still named for screen readers', () => {
    const html = side(ERROR, true);
    expect(html).toContain('aria-label="XP unavailable. Retry"');
    expect(html).not.toContain(FAILURE.message);
  });

  it('ready: the server level, rank, bar and XP to go, linking to the profile', () => {
    const html = side(ready(XP_ACTIVE_TODAY));
    expect(html).toContain('href="/app/profile"');
    expect(html).toContain('Level 2 · 170 XP to go');
    expect(html).toContain('aria-label="Level 2 Rookie, 170 XP to next level. Open profile"');
    expect(html).toContain('15% to the next level');
  });

  it('a brand-new learner shows the real zeros: level 1, 100 XP to go, an empty bar', () => {
    const html = side(ready(XP_FRESH_LEARNER));
    expect(html).toContain('Level 1 · 100 XP to go');
    expect(html).toContain('Rookie');
    expect(html).toContain('0% to the next level');
    expect(html).not.toContain('skeleton');
  });

  it('ready but the last refresh failed: the last good numbers stay in the sidebar', () => {
    expect(side(ready(XP_ACTIVE_TODAY, FAILURE))).toContain('Level 2 · 170 XP to go');
  });

  it('collapsed and ready: badge only, with the full description in the link name', () => {
    const html = side(ready(XP_ACTIVE_TODAY), true);
    expect(html).not.toContain('XP to go<');
    expect(html).toContain('Open profile');
    expect(html).toContain('justify-center');
  });

  it.each([['signed out', SIGNED_OUT], ['not applicable', NOT_APPLICABLE]] as const)('%s: nothing is drawn', (_n, view) => {
    expect(side(view)).toBe('');
    expect(side(view, true)).toBe('');
  });
});

describe('header chips', () => {
  it('loading: en dashes with spoken labels, never 0', () => {
    const html = head(LOADING);
    expect(html).toContain('Loading streak');
    expect(html).toContain('Loading XP');
    expect(html).toContain('–');
    expect(html).not.toMatch(/>0</);
    expect(html).not.toContain('Total XP');
  });

  it('error: one "XP unavailable" chip with Retry, and no streak or XP number', () => {
    const html = head(ERROR);
    expect(html).toContain('XP unavailable');
    expect(html).toContain('Retry');
    expect(html).not.toContain('day streak');
    expect(html).not.toContain('Total XP');
  });

  it('ready: the server streak and total XP', () => {
    const html = head(ready(XP_ACTIVE_TODAY));
    expect(html).toContain('3<span class="sr-only"> day streak</span>');
    expect(html).toContain('130<span class="sr-only"> XP</span>');
    expect(html).not.toContain('Retry');
  });

  it('a brand-new learner: a 0-day streak and 0 XP are shown as the real values', () => {
    const html = head(ready(XP_FRESH_LEARNER));
    expect(html).toContain('0<span class="sr-only"> day streak</span>');
    expect(html).toContain('0<span class="sr-only"> XP</span>');
    expect(html).toContain('Earn any XP today to start a streak');
    expect(html).not.toContain('at risk');
  });

  it('streak waiting for today\'s XP: muted flame and "at risk today" for screen readers', () => {
    const html = head(ready(XP_STREAK_AT_RISK));
    expect(html).toContain('Earn any XP today to keep your streak');
    expect(html).toContain('day streak, at risk today');
    expect(html).not.toContain('anim-flame');
  });

  it('any XP today keeps the streak, even below the daily goal', () => {
    const html = head(ready(XP_ACTIVE_TODAY));
    expect(html).toContain('Streak kept for today');
    expect(html).toContain('anim-flame');
    expect(html).not.toContain('at risk');
  });

  it('goal met: streak kept', () => {
    expect(head(ready(XP_GOAL_MET))).toContain('Streak kept for today');
  });

  it('ready but the last refresh failed: numbers stay and a small "Couldn’t refresh" Retry appears', () => {
    const html = head(ready(XP_ACTIVE_TODAY, FAILURE));
    expect(html).toContain('130<span class="sr-only"> XP</span>');
    expect(html).toContain('Couldn’t refresh');
    expect(html).toContain('aria-label="Couldn’t refresh XP. Retry"');
  });

  it('while the "couldn’t refresh" button shows, the streak chip steps aside on small screens (the header has no spare width)', () => {
    expect(head(ready(XP_ACTIVE_TODAY, FAILURE))).toMatch(/<span class="hidden sm:inline-flex"><span class="chip" title="Streak kept for today"/);
    expect(head(ready(XP_ACTIVE_TODAY))).toMatch(/^<span class="chip" title="Streak kept for today"/);
  });

  it.each([['signed out', SIGNED_OUT], ['not applicable', NOT_APPLICABLE]] as const)('%s: nothing is drawn', (_n, view) => {
    expect(head(view)).toBe('');
  });
});

describe('RankBadge', () => {
  it('draws exactly the level and bar it is given, and the rank that level belongs to', () => {
    const html = render(<RankBadge level={3} pct={40} size={52} showLabel />);
    expect(html).toContain('aria-label="Level 3, Scout, 40% to the next level"');
    expect(html).toContain('>3</text>');
    expect(html).toContain('>Scout</span>');
  });

  it('the ring is empty at 0% and full at 100%', () => {
    const circumference = 2 * Math.PI * 46;
    expect(render(<RankBadge level={2} pct={0} />)).toContain(`stroke-dashoffset="${circumference}"`);
    expect(render(<RankBadge level={2} pct={100} />)).toContain('stroke-dashoffset="0"');
  });

  it('names the level, rank and bar in its accessible label', () => {
    expect(render(<RankBadge level={1} pct={0} />)).toContain('aria-label="Level 1, Rookie, 0% to the next level"');
  });
});

describe('StreakChip', () => {
  it('speaks the streak length and whether it is waiting for today\'s XP', () => {
    expect(render(<StreakChip streak={5} todayXp={0} />)).toContain('5<span class="sr-only"> day streak, at risk today</span>');
    expect(render(<StreakChip streak={5} todayXp={1} />)).toContain('5<span class="sr-only"> day streak</span>');
  });
});

// ---- Retry wiring ---------------------------------------------------------------------------

const spy = vi.fn();

/** Expands function components down to host elements so a test can find and press a button without a DOM. */
function pressButtons(node: ReactNode, out: Array<() => void> = []): Array<() => void> {
  if (Array.isArray(node)) { node.forEach((n) => pressButtons(n, out)); return out; }
  if (!isValidElement(node)) return out;
  const el = node as ReactElement<{ children?: ReactNode; onClick?: () => void }>;
  if (typeof el.type === 'function') {
    return pressButtons((el.type as (p: unknown) => ReactNode)(el.props), out);
  }
  if (el.type === 'button' && el.props.onClick) out.push(el.props.onClick);
  return pressButtons(el.props.children, out);
}

describe('Retry buttons call the retry handler', () => {
  it.each([
    ['sidebar, expanded, error', () => SidebarRankCard({ view: ERROR, collapsed: false, onRetry: spy })],
    ['sidebar, collapsed, error', () => SidebarRankCard({ view: ERROR, collapsed: true, onRetry: spy })],
    ['header, error', () => HeaderXpStatus({ view: ERROR, onRetry: spy })],
    ['header, refresh failed', () => HeaderXpStatus({ view: ready(XP_ACTIVE_TODAY, FAILURE), onRetry: spy })],
  ] as const)('%s', (_name, build) => {
    spy.mockClear();
    const buttons = pressButtons(build());
    expect(buttons).toHaveLength(1);
    buttons[0]();
    expect(spy).toHaveBeenCalledTimes(1);
  });

  it('there is no Retry button when nothing is wrong', () => {
    expect(pressButtons(SidebarRankCard({ view: ready(XP_ACTIVE_TODAY), collapsed: false, onRetry: spy }))).toHaveLength(0);
    expect(pressButtons(HeaderXpStatus({ view: ready(XP_ACTIVE_TODAY), onRetry: spy }))).toHaveLength(0);
    expect(pressButtons(HeaderXpStatus({ view: LOADING, onRetry: spy }))).toHaveLength(0);
  });
});

// ---- The whole shell ------------------------------------------------------------------------

const mkUser = (role: UserRole): UserResponse => ({ id: 'u1', full_name: 'Test Learner', email: 't@e.co', role, is_active: true, created_at: '' });
const authFor = (user: UserResponse): AuthCtx => ({
  user, token: 'tok', isAuthenticated: true, isLoading: false,
  login: async () => user, register: async () => ({ status: 'created_only', user }), logout: () => {},
});

function shell(role: UserRole, view: ResourceView<XpSummary>, refresh = vi.fn(async () => {})) {
  const xp: XpCtx = { view, refresh, refreshIfStale: async () => {} };
  return render(
    <AuthContext.Provider value={authFor(mkUser(role))}>
      <XpContext.Provider value={xp}>
        <MemoryRouter initialEntries={['/app']}>
          <Routes><Route path="/app" element={<AppLayout />}><Route index element={<p>PAGE BODY</p>} /></Route></Routes>
        </MemoryRouter>
      </XpContext.Provider>
    </AuthContext.Provider>,
  );
}

describe('AppLayout with server XP', () => {
  it('learner, ready: rank card and chips show the server values, and the page still renders', () => {
    const html = shell('learner', ready(XP_ACTIVE_TODAY));
    expect(html).toContain('Level 2 · 170 XP to go');
    expect(html).toContain('130<span class="sr-only"> XP</span>');
    expect(html).toContain('PAGE BODY');
    expect(html).not.toContain('340'); // the old invented starting XP
  });

  it('learner, loading: skeleton and dashes, no XP number anywhere in the shell', () => {
    const html = shell('learner', LOADING);
    expect(html).toContain('Loading your level');
    expect(html).toContain('Loading streak');
    expect(html).not.toContain('XP to go');
    expect(html).not.toMatch(/>0<span class="sr-only"> XP/);
  });

  it('learner, error: "XP unavailable" in the sidebar and the header, the rest of the shell intact', () => {
    const html = shell('learner', ERROR);
    expect(html.match(/XP unavailable/g)?.length).toBeGreaterThanOrEqual(2);
    expect(html).toContain('PAGE BODY');
    expect(html).toContain('aria-label="Main"');
    expect(html).toContain('Sign out');
  });

  it.each(['instructor', 'admin'] as const)('%s: no rank card and no chips, navigation and sign-out unchanged', (role) => {
    const html = shell(role, NOT_APPLICABLE);
    expect(html).not.toContain('XP to go');
    expect(html).not.toContain('day streak');
    expect(html).not.toContain('XP unavailable');
    expect(html).not.toContain('Loading your level');
    expect(html).toContain('Dashboard');
    expect(html).toContain('Sign out');
    expect(html.includes('Administration')).toBe(role === 'admin');
  });
});

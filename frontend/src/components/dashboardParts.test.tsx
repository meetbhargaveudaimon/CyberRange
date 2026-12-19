import { renderToString } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import type { XpHistory, XpSummary } from '../api/types';
import { XP_ACTIVE_TODAY, XP_FRESH_LEARNER, XP_GOAL_MET, XP_HISTORY, XP_STREAK_AT_RISK } from '../api/xp.fixtures';
import type { ResourceFailure, ResourceView } from '../lib/xpState';
import { DailyGoal, WeekRow } from './game';
import { RecentXpList } from './RecentXp';
import { RefreshFailedNote, XpGate, XpNotApplicable, XpUnavailable } from './XpGate';

/** React puts `<!-- -->` between adjacent text nodes when rendering to a string. Remove them so assertions read as the text a person sees. */
const render = (el: React.ReactElement) => renderToString(<MemoryRouter>{el}</MemoryRouter>).replace(/<!-- -->/g, '');
const FAILURE: ResourceFailure = { kind: 'server', message: 'Something went wrong on our side. Please try again.' };
const ready = <T,>(data: T, failure: ResourceFailure | null = null): ResourceView<T> => ({ kind: 'ready', data, fetchedAt: 1234, refreshing: false, failure });

// Wednesday 16 Dec 2026, 10:30 in Asia/Kolkata.
const WED = new Date('2026-12-16T05:00:00Z');
const items = (html: string) => html.split('<li').slice(1);
const flames = (html: string) => (html.match(/lucide-flame/g) ?? []).length;

describe('WeekRow', () => {
  it('earned today: today and the earlier days of the streak run show flames, later days are plain', () => {
    const html = render(<WeekRow summary={XP_ACTIVE_TODAY} asOf={WED} />); // streak 3, 25 XP today
    const li = items(html);
    expect(li).toHaveLength(7);
    expect(flames(html)).toBe(3); // Mon, Tue, Wed
    expect(li[2]).toContain('Wednesday, XP earned, today');
    expect(li[0]).toContain('Monday, XP earned');
    expect(li[3]).not.toContain('XP earned');
  });

  it('a waiting streak: today is highlighted as pending and is NOT shown as earned', () => {
    const html = render(<WeekRow summary={XP_STREAK_AT_RISK} asOf={WED} />); // streak 3, 0 XP today
    const li = items(html);
    expect(li[2]).toContain('Wednesday, today, no XP yet');
    expect(li[2]).not.toContain('XP earned');
    expect(li[2]).toContain('•');
    expect(flames(html)).toBe(2); // Mon and Tue; the third streak day was Sunday, last week
  });

  it('a brand-new learner: no flames at all', () => {
    const html = render(<WeekRow summary={XP_FRESH_LEARNER} asOf={WED} />);
    expect(flames(html)).toBe(0);
    expect(items(html)[2]).toContain('no XP yet');
  });

  it('earlier days outside the streak are neutral: not earned, and never called missed', () => {
    const html = render(<WeekRow summary={{ ...XP_ACTIVE_TODAY, streak_days: 1 }} asOf={WED} />); // only today is proven
    const li = items(html);
    expect(flames(html)).toBe(1);
    expect(li[0]).not.toContain('XP earned');
    expect(li[1]).not.toContain('XP earned');
    expect(html.toLowerCase()).not.toContain('missed');
  });

  it('"today" follows the server zone, not UTC: 19:00 UTC on Tuesday is already Wednesday in IST', () => {
    const html = render(<WeekRow summary={XP_FRESH_LEARNER} asOf={new Date('2026-12-15T19:00:00Z')} />);
    expect(items(html)[2]).toContain('Wednesday, today');
    expect(items(html)[1]).not.toContain('today');
  });

  it('asOf can be a timestamp, as the XP view\'s fetchedAt is', () => {
    expect(render(<WeekRow summary={XP_FRESH_LEARNER} asOf={WED.getTime()} />)).toContain('Wednesday, today');
  });
});

describe('DailyGoal', () => {
  it('a new learner: 0 of 50, and the message separates "any XP keeps a streak" from the daily goal', () => {
    const html = render(<DailyGoal summary={XP_FRESH_LEARNER} />);
    expect(html).toContain('0<span class="text-sm font-semibold text-muted"> / 50 XP</span>');
    expect(html).toContain('Earn any XP today to start a streak. Daily goal: 50 XP.');
    expect(html).toContain('aria-valuenow="0"');
    expect(html).toContain('width:0%');
  });

  it('a waiting streak says any XP keeps it', () => {
    expect(render(<DailyGoal summary={XP_STREAK_AT_RISK} />)).toContain('Earn any XP today to keep your 3-day streak. Daily goal: 50 XP.');
  });

  it('partway: the bar and the sentence come from the server numbers', () => {
    const html = render(<DailyGoal summary={XP_ACTIVE_TODAY} />); // 25 of 50
    expect(html).toContain('width:50%');
    expect(html).toContain('Almost there. 25 XP to the daily goal.');
    expect(html).toContain('aria-valuetext="25 of 50 XP"');
  });

  it('goal met by the server\'s flag: success state and the bonus is the server\'s today_xp minus the goal', () => {
    const html = render(<DailyGoal summary={XP_GOAL_MET} />); // 60 today
    expect(html).toContain('text-success');
    expect(html).toContain('Daily goal reached. Your streak is safe, and you have 10 bonus XP today.');
    expect(html).toContain('width:100%');
  });

  it('uses the server\'s goal and goal_met flag, not a built-in 50', () => {
    expect(render(<DailyGoal summary={{ ...XP_ACTIVE_TODAY, daily_goal_xp: 80, today_xp: 40 }} />)).toContain('/ 80 XP');
    // 60 XP is over 50 but short of this goal of 80, so it is not "met".
    const notMet = render(<DailyGoal summary={{ ...XP_ACTIVE_TODAY, daily_goal_xp: 80, today_xp: 60, goal_met: false }} />);
    expect(notMet).not.toContain('text-success');
    expect(notMet).toContain('20 XP to the daily goal');
  });

  it('has no "quickest way" suggestion and no invented XP amounts', () => {
    for (const s of [XP_FRESH_LEARNER, XP_ACTIVE_TODAY, XP_GOAL_MET]) {
      const html = render(<DailyGoal summary={s} />);
      expect(html).not.toMatch(/quickest/i);
      expect(html).not.toMatch(/\(\+\d+ XP\)/);
    }
  });
});

describe('XpGate', () => {
  const go = (view: ResourceView<XpSummary>) => render(
    <XpGate view={view} onRetry={() => {}} loadingLabel="Loading things" skeleton={<i>SKELETON</i>} notApplicable={<b>NOT-APPLICABLE</b>}>
      {(d, { failure, fetchedAt }) => <p>READY {d.total_xp} {failure ? 'FAILED' : 'OK'} {fetchedAt}</p>}
    </XpGate>);

  it('loading: only the skeleton, announced as busy', () => {
    const html = go({ kind: 'loading' });
    expect(html).toContain('SKELETON');
    expect(html).toContain('aria-busy="true"');
    expect(html).toContain('aria-label="Loading things"');
    expect(html).not.toContain('READY');
  });

  it('error: the reason and a Retry button, and never the content', () => {
    const html = go({ kind: 'error', failure: FAILURE });
    expect(html).toContain('XP unavailable');
    expect(html).toContain(FAILURE.message);
    expect(html).toContain('Retry');
    expect(html).not.toContain('READY');
    expect(html).not.toContain('SKELETON');
  });

  it('ready: the content gets the data, the failure state and when the data was fetched', () => {
    expect(go(ready(XP_ACTIVE_TODAY))).toContain('READY 130 OK 1234');
    expect(go(ready(XP_ACTIVE_TODAY, FAILURE))).toContain('READY 130 FAILED 1234');
  });

  it('not applicable renders the given note; signed out renders nothing', () => {
    expect(go({ kind: 'not_applicable' })).toBe('NOT-APPLICABLE'.replace(/^/, '<b>').concat('</b>'));
    expect(go({ kind: 'signed_out' })).toBe('');
  });

  it('a custom unavailable title is used for the heading and the Retry name', () => {
    const html = render(<XpGate view={{ kind: 'error', failure: FAILURE }} onRetry={() => {}} loadingLabel="x" skeleton={null} unavailableTitle="Recent XP unavailable">{() => null}</XpGate>);
    expect(html).toContain('Recent XP unavailable');
    expect(html).toContain('aria-label="Recent XP unavailable. Retry"');
  });
});

describe('small notes', () => {
  it('XpUnavailable, RefreshFailedNote and XpNotApplicable say what they mean', () => {
    expect(render(<XpUnavailable failure={FAILURE} onRetry={() => {}} />)).toContain('XP unavailable');
    expect(render(<RefreshFailedNote onRetry={() => {}} />)).toContain('These are the last numbers loaded');
    expect(render(<XpNotApplicable>Learners only.</XpNotApplicable>)).toContain('Learners only.');
  });
});

describe('RecentXpList', () => {
  const list = (view: ResourceView<XpHistory>) => render(<RecentXpList view={view} onRetry={() => {}} />);

  it('loading: skeleton rows, announced as busy, no empty-state text', () => {
    const html = list({ kind: 'loading' });
    expect(html).toContain('aria-label="Loading recent XP"');
    expect(html.match(/skeleton/g)?.length).toBeGreaterThanOrEqual(3);
    expect(html).not.toContain('No XP earned yet');
  });

  it('error: "Recent XP unavailable" with a Retry that is named for it', () => {
    const html = list({ kind: 'error', failure: FAILURE });
    expect(html).toContain('Recent XP unavailable');
    expect(html).toContain(FAILURE.message);
    expect(html).toContain('aria-label="Recent XP unavailable. Retry"');
  });

  it('empty: says no XP has been earned yet', () => {
    const html = list(ready({ awards: [] }));
    expect(html).toContain('No XP earned yet');
    expect(html).not.toContain('<ol');
  });

  it('populated: one row per award, newest first, with label, amount and IST time', () => {
    const html = list(ready(XP_HISTORY));
    const li = items(html);
    expect(li).toHaveLength(XP_HISTORY.awards.length);
    expect(li[0]).toContain('Assessment: Example quiz');
    expect(li[0]).toContain('+50 XP');
    expect(li[0]).toContain('dateTime="2026-12-15T09:30:05.123456Z"');
    expect(li[0]).toMatch(/15 Dec,? 3:00 pm/i);
    expect(li[1]).toContain('Lesson: Example lesson');
    expect(li[2]).toContain('+10 XP');
    expect(html).toContain('aria-label="Recent XP awards, newest first"');
  });

  it('populated with a failed refresh: the last awards stay', () => {
    expect(list(ready(XP_HISTORY, FAILURE))).toContain('Lesson: Example lesson');
  });

  it('not applicable renders nothing (the Profile page hides the card for accounts without XP)', () => {
    expect(list({ kind: 'not_applicable' })).toBe('');
  });
});


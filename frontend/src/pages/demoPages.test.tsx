import { renderToString } from 'react-dom/server';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { DEMO_NOTICE_TEXT } from '../components/DemoNotice';
import { DemoProgressContext, type DemoProgressCtx } from '../context/demo';
import { PointsNote, PointsTag } from '../components/game';
import { pointsDisplay } from '../lib/ctfPoints';
import { rankFor } from '../lib/game';
import { Academy, Lesson } from './Academy';
import CTF from './CTF';
import { LabDetail, LabWorkspace, LabsHome } from './Labs';
import Landing from './Landing';
import { Missions, SettingsPage, Skills } from './Other';
import Quiz from './Quiz';
import academySrc from './Academy.tsx?raw';
import labsSrc from './Labs.tsx?raw';
import quizSrc from './Quiz.tsx?raw';
import ctfSrc from './CTF.tsx?raw';
import otherSrc from './Other.tsx?raw';
import landingSrc from './Landing.tsx?raw';

/**
 * Step 15: the demo pages (lesson, quiz, lab, CTF, skills, missions, settings, landing).
 * They are drawn without any XP provider at all: if one of them still needed XP it would throw here.
 * Rendering runs no effects and no clicks, so what the clicks record is covered by the wiring checks at the
 * bottom (the source of each handler) and by the browser run.
 */

const demoCtx = (over: Partial<DemoProgressCtx> = {}): DemoProgressCtx => ({ solved: [], hinted: [], done: [], markDone: () => false, solveChallenge: () => false, takeHint: () => false, reset: () => {}, ...over });
const draw = (el: React.ReactElement, demo = demoCtx()) =>
  renderToString(<DemoProgressContext.Provider value={demo}><MemoryRouter>{el}</MemoryRouter></DemoProgressContext.Provider>).replace(/<!-- -->/g, '');

/** The notice is the one place a demo page may say "XP" (to say it earns none). */
const withoutNotice = (html: string) => html.split(DEMO_NOTICE_TEXT).join('');
const count = (html: string, needle: string) => html.split(needle).length - 1;

const DEMO_PAGES: Array<[string, () => React.ReactElement]> = [
  ['Academy', () => <Academy />],
  ['Lesson', () => <Lesson />],
  ['Quiz', () => <Quiz />],
  ['Lab workspace', () => <LabWorkspace />],
  ['CTF', () => <CTF />],
  ['Skills', () => <Skills />],
];

describe.each(DEMO_PAGES)('%s (demo page)', (_name, el) => {
  it('says once that it is demo content, stored locally, earning no XP', () => {
    expect(count(draw(el()), DEMO_NOTICE_TEXT)).toBe(1);
    expect(DEMO_NOTICE_TEXT).toBe('Demo content. Progress is stored locally in this browser and earns no XP.');
  });

  it('shows no XP amount, no "+N XP" and no level-up wording', () => {
    const html = withoutNotice(draw(el()));
    expect(html).not.toMatch(/\bXP\b/);
    expect(html).not.toMatch(/\+\s?\d+/);
    expect(html).not.toMatch(/level[- ]?up|leveled up/i);
  });
});

/** Pages with no progress of their own: the lab list, the lab briefing and the missions placeholder. No notice needed, but no XP either. */
const NO_XP_PAGES: Array<[string, () => React.ReactElement]> = [
  ['Labs home', () => <LabsHome />],
  ['Lab detail', () => <LabDetail />],
  ['Missions', () => <Missions />],
];
describe.each(NO_XP_PAGES)('%s', (_name, el) => {
  it('shows no XP', () => {
    expect(draw(el())).not.toMatch(/\bXP\b/);
  });
});

describe('Academy', () => {
  it('available modules say "Available" and carry no XP tag', () => {
    const html = draw(<Academy />);
    expect(html).toContain('Available');
    expect(html).not.toContain('40 XP');
    expect(html).not.toContain('80 XP');
  });

  it('modules that are not available say so', () => {
    const html = draw(<Academy />);
    expect(html).toMatch(/Coming soon|Locked/);
  });
});

describe('Lesson', () => {
  it('the next-lesson button says only "Next lesson"', () => {
    const html = draw(<Lesson />); // starts on the second of three parts, so the button is "Next lesson"
    expect(html).toContain('<button class="btn-primary">Next lesson</button>');
    expect(html).not.toContain('+15');
  });
});

describe('CTF scoreboard', () => {
  it('unsolved challenges show their available points', () => {
    const html = draw(<CTF />);
    expect(html).toContain('0 of 5 flags captured · 0 points');
    // Exact tags, one per challenge in data/mock.ts (a bare "50 pts" would also match inside "150 pts").
    for (const pts of [50, 75, 100, 150, 125]) expect(html, `${pts} pts`).toContain(`${pts} pts available`);
    expect(html).not.toContain('earned');
    expect(html).not.toMatch(/\d+ XP/);
  });

  it('a solved challenge without a hint shows its full points as earned', () => {
    const html = draw(<CTF />, demoCtx({ solved: ['c1'] }));
    expect(html).toContain('50 pts earned');
    expect(html).not.toContain('>50 pts available<'); // exact: a bare "50 pts available" also matches inside "150 pts available"
    expect(html).not.toContain('hint</span>');
    expect(html).toContain('1 of 5 flags captured · 50 points');
  });

  it('a solved challenge with a hint shows the points actually earned, and says what was deducted', () => {
    const html = draw(<CTF />, demoCtx({ solved: ['c2'], hinted: ['c2'] }));
    expect(html).toContain('65 pts earned');
    expect(html).toContain('· −10 hint');
    expect(html).not.toContain('75 pts earned');
    expect(html).not.toContain('75 pts available');
    expect(html).toContain('1 of 5 flags captured · 65 points');
  });

  it('an unsolved challenge whose hint is shown lists what a solve would now earn', () => {
    const html = draw(<CTF />, demoCtx({ hinted: ['c2'] }));
    expect(html).toContain('65 pts available');
    expect(html).toContain('0 of 5 flags captured · 0 points');
  });

  it('the earned numbers on the cards add up to the scoreboard', () => {
    const html = draw(<CTF />, demoCtx({ solved: ['c1', 'c2', 'c5'], hinted: ['c2', 'c3', 'c5'] }));
    const earned = [...html.matchAll(/(\d+) pts earned/g)].map((m) => Number(m[1]));
    expect(earned.sort()).toEqual([115, 50, 65].sort());
    expect(html).toContain(`3 of 5 flags captured · ${earned.reduce((a, b) => a + b, 0)} points`);
    expect(html).toContain('90 pts available'); // c3 (100) has its hint shown but is not solved: a solve now earns 90
    expect(html).not.toContain('100 pts available');
  });

  it('counts only solved flags, minus 10 points for each solved flag whose hint was shown', () => {
    // c1 = 50 points, c2 = 75 points. c2 used its hint, c3 used a hint but is not solved.
    const html = draw(<CTF />, demoCtx({ solved: ['c1', 'c2'], hinted: ['c2', 'c3'] }));
    expect(html).toContain('2 of 5 flags captured · 115 points');
  });

  it('a captured flag is marked captured', () => {
    expect(draw(<CTF />, demoCtx({ solved: ['c2'] }))).toContain('Captured');
  });
});

describe('PointsTag and PointsNote (the CTF briefing uses the same two components as the cards)', () => {
  const tag = (base: number, solved: boolean, hinted: boolean) => draw(<PointsTag display={pointsDisplay(base, solved, hinted)} />);
  const note = (base: number, solved: boolean, hinted: boolean) => draw(<PointsNote display={pointsDisplay(base, solved, hinted)} />);

  it('unsolved: "75 pts available", muted style, no deduction', () => {
    const html = tag(75, false, false);
    expect(html).toContain('75 pts available');
    expect(html).toContain('bg-surface2');
    expect(html).not.toContain('hint');
    expect(note(75, false, false)).toBe('');
  });

  it('solved without a hint: "75 pts earned", success style, no deduction, no note', () => {
    const html = tag(75, true, false);
    expect(html).toContain('75 pts earned');
    expect(html).toContain('bg-success/15');
    expect(html).not.toContain('hint');
    expect(note(75, true, false)).toBe('');
  });

  it('solved with a hint: "65 pts earned · −10 hint" and the note names both numbers', () => {
    const html = tag(75, true, true);
    expect(html).toContain('65 pts earned');
    expect(html).toContain('· −10 hint');
    expect(html).not.toContain('75 pts');
    expect(note(75, true, true)).toContain('Earned 65 of 75 points: 10 deducted for using the hint.');
  });

  it('unsolved with the hint shown: "65 pts available · −10 hint" and the note says what a solve earns', () => {
    expect(tag(75, false, true)).toContain('65 pts available');
    expect(note(75, false, true)).toContain('The hint is shown, so a solve now earns 65 of 75 points.');
  });
});

describe('Settings', () => {
  it('says reset clears the demo state only, and that XP lives on the account', () => {
    const html = draw(<SettingsPage />);
    expect(html).toContain('Demo checklists and demo badges are stored in this browser and earn no XP.');
    expect(html).toContain('Your XP, level and streak are kept on your account and are not affected.');
    expect(html).toContain('Reset demo progress');
    expect(html).not.toContain('XP, streak and badges are stored in this browser');
  });
});

describe('Landing', () => {
  const html = draw(<Landing />);

  it('promises what the backend really rewards, not "every lesson, lab and flag"', () => {
    expect(html).toContain('Completing lessons, activities and assessments earns XP.');
    expect(html).not.toContain('Every lesson, lab and flag earns XP');
  });

  it('the rank list shows the level each rank starts at, taken from the rank table, not XP thresholds', () => {
    expect(html).toContain('Rookie<span class="ml-1.5 font-normal text-muted">Level 1+</span>');
    expect(html).toContain('Scout<span class="ml-1.5 font-normal text-muted">Level 3+</span>');
    expect(html).toContain('Legend<span class="ml-1.5 font-normal text-muted">Level 20+</span>');
    expect(rankFor(20).name).toBe('Legend');
    expect(html).not.toMatch(/\d[\d,]* XP/);
  });

  it('the Try-it card starts with the live-demo note, no badge numbers and no XP figures', () => {
    expect(html).toContain('Live demo. Nothing here is saved.');
    expect(html).not.toMatch(/Level \d, \w+, \d+% to the next level/);
    expect(html).not.toMatch(/\+\d+ XP/);
  });
});

describe('what the demo handlers record (source wiring; clicks do not run in these tests)', () => {
  it('lesson parts and finish record demo keys only', () => {
    expect(academySrc).toContain("demo.markDone(`lesson-part:${l.id}`)");
    expect(academySrc).toContain("demo.markDone('lesson:m3')");
  });

  it('the quiz shows the notice on both its question view and its results view', () => {
    expect(quizSrc.match(/<DemoNotice \/>/g)).toHaveLength(2);
  });

  it('the Try-it card on the Landing page makes no level or XP claim when it is won', () => {
    expect(landingSrc).not.toMatch(/moved from level|\+\d+ XP|Save my progress/);
    expect(landingSrc).toContain('This was a live demo and nothing was saved.');
  });

  it('the quiz records its pass and perfect-score keys', () => {
    expect(quizSrc).toContain("demo.markDone('quiz:net-intro')");
    expect(quizSrc).toContain("demo.markDone('quiz-perfect:net-intro')");
  });

  it('the lab records its completion key', () => {
    expect(labsSrc).toContain('demo.markDone(`lab:${lab.id}`)');
  });

  it('the CTF records solves and hints through the demo context', () => {
    expect(ctfSrc).toContain('demo.solveChallenge(open.id)');
    expect(ctfSrc).toContain('demo.takeHint(open.id)');
  });

  it('the briefing uses the same points display and note as the cards', () => {
    expect(ctfSrc).toContain('<PointsTag display={shownPoints(open)} />');
    expect(ctfSrc).toContain('<PointsNote display={shownPoints(open)} />');
    expect(ctfSrc).not.toContain('<PointsTag points=');
  });

  it('settings resets the demo context only', () => {
    expect(otherSrc).toContain('demo.reset()');
  });
});

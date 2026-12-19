# Data layer

Everything in `mock.ts` is placeholder data. When the FastAPI backend is connected, each export becomes an API call;
pages keep their current shapes.

| Export | Future endpoint |
| --- | --- |
| `user` | `GET /me` |
| `roadmap`, `paths` | `GET /roadmap` |
| `labs` | `GET /labs` (launch: `POST /labs/{id}/sessions`, terminal: `WS /sessions/{id}/terminal`) |
| `challenges` | `GET /ctf/challenges` (submit: `POST /ctf/{id}/submit`, flags are checked on the server only) |
| `skillGroups` | `GET /me/skills` |
| `quiz` | `GET /quizzes/{id}` (submit: `POST /quizzes/{id}/attempts`) |
| `missions` | `GET /missions` |

## XP, levels and streaks are not mock data

None of the XP numbers come from `mock.ts`. They come from the backend, which is the only place XP is created.

**Where the numbers come from**

| What | Source |
| --- | --- |
| Total XP, level, progress to the next level, daily goal, today's XP, streak | `GET /api/v1/progress/xp` |
| Recent XP list (newest first, 1 to 50 rows) | `GET /api/v1/progress/xp/history?limit=` |

Both routes are for learners only. Instructors and admins get 403, so the frontend never calls them for those roles.
The frontend only displays what the server sends: `api/xp.ts` (calls and strict response checks),
`lib/xpState.ts` and `context/XpContext.tsx` (loading, error and refresh), `lib/xpView.ts` (display helpers) and the
Dashboard, Profile and Badges pages. Nothing in the browser works out XP, a level or a streak.

**Rules the server applies** (`backend/app/services/xp.py` is the single source)

- XP is paid once per source, by the backend, in the same transaction as the progress it belongs to: a text activity
  5, a multiple-choice activity 10 (when answered correctly), completing a lesson 25, and passing an assessment 50.
  A repeat request pays nothing.
- Only a pass among a learner's first 3 attempts at an assessment can earn XP. Later attempts are allowed and unrewarded.
- Total XP to reach level `n` is `50 * (n - 1) * n` (level 2 at 100, level 3 at 300). The ladder of rank names
  (Rookie to Legend) in `lib/game.ts` maps a server level to a name and nothing else.
- A "day" is a calendar day in **Asia/Kolkata** (IST, UTC+05:30), one fixed zone for every learner. A learner in another
  zone sees the day change at 00:00 IST. The summary carries `day_timezone`, and the frontend refreshes once just after
  the next IST midnight so a new day shows without a reload.
- Any XP earned in an IST day keeps the streak going. The daily goal (50 XP) is a separate target and does not protect
  the streak. There are no streak freezes.

**Refreshing.** The summary is fetched when a page that shows it opens (at most every 30 seconds), when the tab regains
focus or becomes visible while the data is stale, once after IST midnight, and when the learner presses Retry. There is
no polling. If a refresh fails the last good numbers stay on screen with a short note, and a first load that fails shows
"XP unavailable" with a Retry button. A response that does not match the expected shape is treated as an error.

## Demo progress (browser only, earns no XP)

The Academy lesson, quiz, labs, CTF, skills and missions pages are demonstration content. What they record is kept in
this browser only, under `cr-demo-v1:<user id>` (`lib/demoProgress.ts`, `context/DemoProgressContext.tsx`). It holds
completed demo steps, solved and hinted CTF flags, and nothing else: no XP, level or streak field. It is per account,
and Settings > Reset demo progress clears only this record. The old `cr-game-v2` key from earlier versions is deleted on
load. Demo badges on the Badges page are labelled as demo. CTF demo points are not XP: a flag is worth its points,
minus 10 if its hint was shown.

`noLocalXp.guard.test.ts` fails the test suite (`npm run test`) if browser-side XP comes back: the old GameContext adapter, `award(` calls,
client-side level maths, "+N XP" literals, browser storage outside demo progress, the theme and the sign-in token, or
any mention of XP in the demo pages.

## Known limitations

- **Demo learning activities earn no server XP.** Finishing the demo lesson, quiz, lab or CTF changes only the browser-local
  demo record. Real frontend reward integration (wiring the real lesson and assessment pages to the progress and XP
  routes) is **Scope B** and is not done. Until then a new account stays at Level 1 in the app; XP appears only for
  accounts that earned it through the API (for example in the backend tests and the Step 9 journey). The learner API
  also does not yet list lesson ids, which that integration needs.
- **Trial and error is not prevented (D9).** A wrong multiple-choice activity answer can be retried, and the correct one
  pays once, so an activity can be passed by guessing. An assessment can be passed by guessing within its first 3
  attempts, and pays once. The backend does not shuffle questions, rate-limit answers or detect guessing. XP therefore
  records progress through the content, not proof of skill, and the UI should not describe it as proof.
- **One fixed day for everyone.** The IST day is a project decision, not a per-user setting. A learner far from IST will
  see the daily goal and streak change at an unusual local hour.
- **CTF flags in the demo are checked in the browser.** A real CTF must check flags on the server only.
- **Placeholder content remains elsewhere.** The Admin page's counts and the static module labels are placeholders, not data.

## Checking the XP display against a real backend

`api/xp.integration.test.ts` is opt-in and skipped by default. Point it at a backend that uses a disposable test database
(`cyberrange_test`) only, because it registers users:

```
CR_API_URL=http://127.0.0.1:8000/api/v1 CR_LESSON_ID=<id of a seeded published lesson> npm test
```

Without `CR_LESSON_ID` the activity test is skipped and the rest still run.

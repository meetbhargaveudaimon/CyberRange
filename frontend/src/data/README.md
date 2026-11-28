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

Gamification state (`context/GameContext.tsx`: XP, streak, solved flags, completed activities) is stored in
`localStorage` for the demo. The rules live in `lib/game.ts` and `lib/badges.ts`. XP, streaks and badges should be
computed on the server from verified events (lesson completed, quiz passed, flag validated, lab objectives passed), and
the client should only display them.

# S1.3 Compatibility audit

Status (updated after S2.2): **approved at S1; the audit conclusions held after promotion.** Written on 21 Dec 2026. Method: reading the code at `426e9da` (S) and the no-database tests (T). Anything that needed a running database is marked (DB); S2.2 ran those checks (section 10). At S1 no application code was changed. The S2.2 promotion added the models, the migration and the six `EXPECTED_TABLES` names; it changed no route, schema, seed, XP rule or frontend file (`git` shows only `base.py`, `learning.py` and `test_smoke.py` modified, plus new files).

## 1. Summary

The migration is additive. Nothing in the running application reads the new tables or columns, so promotion changes behaviour only by adding three columns that existing queries now select. No existing route, seed, XP rule or test needs a logic change. One existing test list (`EXPECTED_TABLES`) needs six names added at promotion.

## 2. Queries and join sites

The home relationship (`courses.learning_path_id`) is the publish gate. It is unchanged, so all seven sites behave as today (S, T).

| Site | Uses | Effect |
| --- | --- | --- |
| `lessons.py` 55 and 155 | join `Course.learning_path_id` to `LearningPath`, published flags | none |
| `progress.py` 129, 145, 411 | same join for summary, next lesson, daily goal | none |
| `assessments.py` 62 | same join | none |
| `seed_common.py` 38 | `find_module`, defaults `ethical-hacking` / `cybersecurity-foundations` | none |

Placements are a **second** relationship used only by new code in S4 and S5. Until then no query reads `learning_path_courses`.

ORM selects of `LearningPath` and `Module` gain the new columns (`kind`, `slug`, `kind`). The columns must exist before the new model code runs, so the migration is applied first (risk 3 in `02`).

## 3. Seed commands

| Seed | Effect of the migration | Notes |
| --- | --- | --- |
| `seed_learning.py` (paths) | Creates paths without `kind`; Python default and server default give `specialisation` | Security Foundations (`kind=foundation`) is added in S3 |
| `seed_curriculum.py` (courses, modules) | Creates modules without `slug` or `kind`; `slug` stays NULL, `kind` is `core` | Seeds set `sequence_order = index + 1`, which the backfill reproduces |
| `seed_lessons.py` | none | |
| Seed order | `find_module` unchanged | |

The seed sources (read as text, not run) define the Foundations course once, slug `cybersecurity-foundations` in `ethical-hacking`, which is the slug the backfill and its self-check rely on; a test pins this (T). Seeds still write **no** placements. On a fresh database `learning_path_courses` is empty until S3 adds the idempotent placement seed. That is why nothing reads it in S2. (DB) the seed counts test (`EXPECTED_AFTER_SEEDING`) counts only existing tables and needs no change.

## 4. API behaviour

| Endpoint | Before | After promotion |
| --- | --- | --- |
| `GET /learning-paths`, `/learning-paths/{id}` | courses listed by the home FK | identical. A new Security Foundations path shows no courses until S4 or S5 changes the API |
| Lesson, module, course endpoints | | identical |
| `/progress/*`, daily goal, summary | | identical |
| Assessment endpoints | | identical |
| Response schemas | | unchanged; `kind` and `slug` are not exposed in S1 or S2 |

## 5. Progress, XP and Scope A

| Item | Status |
| --- | --- |
| `xp_awards` (no FK on `source_id` by design) | not touched; not mentioned in the migration (T) |
| XP values (5, 10, 25, 50, 50), 3 eligible attempts, Asia/Kolkata daily goal | no code changed |
| `lesson_progress`, `lesson_activity_progress`, attempts, answers | not touched (T) |
| Learner choices | stored only in the two new learner tables, which no XP or progress code reads |

## 6. Publication behaviour

Publishing is still decided by `is_published` on path, course, module and lesson plus the home join. Availability by pathway kind (S0-G) is computed in S4 or S5 from published lessons; nothing is stored. The new `kind` columns do not alter any publish check.

## 7. Existing tests

| Test file | Impact |
| --- | --- |
| `test_smoke.py` | `EXPECTED_TABLES` lists 15 names, and `test_metadata_contains_every_table` would fail once the models are in `app/`. **Change at promotion:** add the six names. This edits an existing expectation because the schema legitimately grew; it needed your confirmation first. **Done in S2.2** with that approval: +6 lines, no existing name changed |
| `test_seeds_db.py` | no change |
| `test_cleanup_db.py` | uses `Base.metadata`, so it picks up the new tables automatically; the safeguard checks the database is at the project head |
| `test_api_db.py`, XP and progress tests | no change |
| `conftest.py`, `safeguards.py` | no change. Because the draft migration is outside `migrations/versions/`, the project head stays `195d32f8125f` in S1 |

After promotion the head becomes `05f4156b407b`. Disposable test databases must be upgraded to it before the safeguard allows cleanup. This is the intended behaviour of the safeguard.

## 8. Frontend

No frontend file changes. No API response changes, so Vitest, TypeScript and the build are unaffected. Not re-run in S1. **S2.2 (B15, run on 2026-12-24):** Vitest 507 passed, 0 failed, 19 skipped; `tsc -b`, oxlint and the production build exited 0 with no diagnostics. These ran on a byte-identical copy of the tracked frontend files with an existing dependency install, because the repository's `frontend/` has no `node_modules`; this is not a fresh `npm ci` inside the repository.

## 9. Delete behaviour

`Course` and `LearningPath` ORM deletes behave as today. Placements are removed by the database `ON DELETE CASCADE` (`passive_deletes=True`); the home FK keeps its existing CASCADE. Deleting a course removes its placements, its modules, and (through existing cascades) its lessons. `skills.parent_id` is RESTRICT, so deleting a domain with children fails by design.

## 10. Not verified in S1, and what S2.2 found

At S1, everything that runs SQL was unverified: DDL acceptance by PostgreSQL, backfill rows and the self-check, cascades, the existing backend suite after promotion, and API response equality before and after. They were planned in `04-test-plan.md`. S2.2 results (PostgreSQL 16.15, disposable databases; evidence in `../s2/01-s2-close-out-report.md`):

| Item | Result |
| --- | --- |
| DDL acceptance, backfill, self-check, cascades | Passed (B2, B6, B8a to B8d, B9 to B11). |
| Existing backend suite after promotion | The full suite (B14) collected 736 tests and 736 passed, 0 failed, 0 skipped, with 4 pre-existing deprecation warnings. A standalone run of the 602 existing tests on an empty baseline database (B1) is not separately recorded. |
| API response equality before and after | 48 of 48 byte-identical to a same-day old-code baseline: 44 × 200 and 4 × 500. The four 500s are a pre-existing defect: `GET /assessments/attempts/{attempt_id}` fails because `AssessmentResultResponse` requires an `xp` field. It is unchanged by this work and has not been fixed. |
| Frontend | Section 8. |

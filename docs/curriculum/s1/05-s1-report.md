# S1 report: data model and migration design

Status (updated after S2.2): **S1 was approved and closed. The design was promoted in S2.2 and verified on disposable PostgreSQL 16.15 databases; S2.2 is closed.** This report was written on 21 Dec 2026 at the end of S1 and is kept as that record: sections 1 to 9 describe the position at the end of S1 and are not rewritten, except for dated notes. Section 10 records what happened afterwards. The evidence is in `../s2/01-s2-close-out-report.md`. Nothing has been committed or pushed.

Position at the end of S1: baseline `main` at `426e9da`, Alembic head `195d32f8125f`, S2 not started.

## 1. Outcome

The schema, a draft migration with upgrade and downgrade, the backfill strategy, the compatibility audit, the safety analysis and the test plan are done. Nothing conflicts with S0 and no approved decision changed. At the end of S1 everything was an **inert draft**: it was not on the import path or in Alembic's `versions/` folder, so it could not be applied by accident and the live application and tests were unchanged. (Historical: the drafts were promoted in S2.2; see section 10.)

| Area | Result |
| --- | --- |
| Design | 6 new tables, 3 new columns on 2 existing tables, 21 tables after promotion |
| Preserved | Every existing id, learner progress row and XP row; `courses` is not altered; home path relationship intact |
| Backfill | One placement per existing course in its home path, Foundations role `foundation`, set-based SQL with a strengthened self-check |
| Verified without a database | 44 tests passed, 0 failed, 0 skipped (the original 39 plus 5 added in the correction pass); 6 mutation checks all caught |
| Not verified | Anything that needs PostgreSQL (section 5) |

## 2. Correction pass (your review of the S1 ZIP)

| Request | What changed |
| --- | --- |
| 1. Foundations validation | Seed sources confirmed: `seed_curriculum.py` defines the slug `cybersecurity-foundations` exactly once, in the `ethical-hacking` list, and `seed_common.py` has the same `COURSE_SLUG` and `PATH_SLUG`. The migration self-check now also fails the upgrade unless, when any course exists, exactly one course has that slug, its home path is `ethical-hacking`, and it holds the only `foundation` placement. An empty database passes. `courses` is only read: no course is moved, copied or updated. |
| 2. Additions reconciled | `01` section 7 is now the single list of nine additions (S1-A to S1-I) with a justification and a cost for each, including the weekly-goal bound, the primary-pathway rule, the slug-based Foundations role and the renumbering. This report uses the same IDs (section 4). |
| 3. Downgrade qualified | Skills, prerequisite edges, module mappings and placements are rebuildable only after the S3 seed exists and is validated. The warning that learner onboarding and pathway choices are lost permanently is kept and made stronger. |

## 3. Files

Created in S1 (all untracked; nothing staged or committed). **Changed in the correction pass** are marked. (The README row describes the file as written in S1; it was rewritten in S2.2, see section 10.)

| File | Purpose | Correction pass |
| --- | --- | --- |
| `backend/drafts/s1_curriculum/README.md` | Draft status, promotion table and steps | **changed**: test count 39 to 44 |
| `backend/drafts/s1_curriculum/models/curriculum.py` | Six new models and their enums | unchanged |
| `backend/drafts/s1_curriculum/models/learning.py` | Proposed replacement of `app/models/learning.py` (adds 80 lines, removes none) | unchanged |
| `backend/drafts/s1_curriculum/db/base.py` | Proposed replacement of `app/db/base.py` (adds 37 lines, removes none) | unchanged |
| `backend/drafts/s1_curriculum/migrations_versions/05f4156b407b_add_curriculum_architecture.py` | Draft migration, revises `195d32f8125f` | **changed**: stronger self-check, module docstring, backfill comment, downgrade docstring. No schema statement changed |
| `backend/tests/s1_draft_probe.py` | Helper that maps the draft and renders its SQL text offline | unchanged |
| `backend/tests/test_s1_draft_static.py` | No-database tests | **changed**: 5 tests appended; the original 39 are untouched |
| `docs/curriculum/s1/01-schema-design.md` | Schema and relationships | **changed**: section 7 rewritten as the single additions list with justifications; section 8 renumbered |
| `docs/curriculum/s1/02-migration-backfill-rollback.md` | Migration, backfill, safety, rollback | **changed**: self-check, source check, renumbering, downgrade qualification, risks 5 and 9, rollback step 1 |
| `docs/curriculum/s1/03-compatibility-audit.md` | Queries, seeds, APIs, XP, publication, tests | **changed**: one sentence on the verified seed slug |
| `docs/curriculum/s1/04-test-plan.md` | Tests run and tests pending S2 | **changed**: 44 tests, new tests and mutations, new database checks B8a to B8d, B2 and B6 clarified |
| `docs/curriculum/s1/05-s1-report.md` | This report | **changed**: rewritten |

No existing application, seed, API, frontend or test file was edited.

## 4. Additions beyond S0 (same IDs as `01` section 7)

| ID | Addition |
| --- | --- |
| S1-A | `skills.kind` and `skills.evidence_mode` columns |
| S1-B | `rationale` NOT NULL and non-blank on every prerequisite edge |
| S1-C | Index refusing the reverse prerequisite edge |
| S1-D | `diagnostic_status` cannot be `completed` (enforces D2; B3 widens it) |
| S1-E | Key and slug format CHECKs |
| S1-F | `weekly_goal_minutes` limited to 1 to 10080, a sanity limit (minutes in a week), not a product rule |
| S1-G | A primary pathway interest must be `following`; one primary per learner |
| S1-H | Backfill role rule: slug `cybersecurity-foundations` is `foundation`, others `core`, enforced by the self-check |
| S1-I | Backfill renumbers placement order 1 to n per path |

You have accepted the architecture, the renumbering and the non-deferrable order constraint. The justifications for S1-F to S1-I are in `01` section 7.

## 5. Risks in one view

Upgrade runs as one transaction and rolls back if the self-check fails. The downgrade keeps every existing row and id. It deletes learner onboarding and interest rows permanently, and deletes skills, edges, mappings, placements and the kind/slug values, which can be rebuilt only after the S3 seed exists and is validated. Dump the two learner tables first once real learners use them. Application code must not run before the migration. Full table: `02`.

## 6. Not done and why (at the end of S1; subsequent verification is recorded in section 10)

PostgreSQL acceptance of the DDL had **not** been proven: the `least()`/`greatest()` index, the `json_typeof` CHECK, the regex CHECKs, the partial index, `gen_random_uuid()` and the new `DO` block are standard but untested here. The backfill rows, the self-check on missing, ambiguous and misplaced Foundations data, constraint rejections, cascades, the round trip, `alembic check`, the 602 existing backend tests after promotion and the frontend suite were **not run**. They were pending S2 (`04`, Part B).

## 7. Questions open at the end of S1

| ID | Question | My default |
| --- | --- | --- |
| Q-S1-4 | Accept S1-A to S1-I as justified in `01`? | Accept |
| Q-S1-5 | May S2 add six names to `EXPECTED_TABLES` in `test_smoke.py`? It edits an existing expectation because the schema legitimately grows | Yes, shown first |
| Q-S1-6 | Is rendering migration SQL to text offline acceptable under "do not execute migrations"? It never connected to a database | Yes |
| Q-S1-8 (new) | In S2, if a disposable database holds courses but not exactly one Foundations course in `ethical-hacking`, the upgrade stops by design. Do you want S2 to report and stop, or to correct the disposable data? | Report and stop |

S0 open questions Q2, Q4 to Q8, Q10, Q11 and Q12 are unchanged.

Outcome in S2.2: S1 was approved and closed with no change to S1-A to S1-I requested (S1-B's check was later tightened, section 10). Q-S1-5 was approved and the six names were added. Q-S1-6 was accepted: the offline SQL rendering counts as not executing the migration. Q-S1-8 was answered "report and stop", which B8a to B8c exercised.

## 8. Estimated S2 effort (S1 estimate)

3 to 4 hours (unchanged): promote the drafts, run Part B on the disposable database, fix anything PostgreSQL rejects. Up to about 5 hours if the DDL needs more than one correction round or `alembic check` shows drift. The four added Foundations checks (B8a to B8d) add roughly 20 to 30 minutes within that range. S2 does not seed content or touch APIs.

## 9. Confirmations (true at the end of S1)

- No database was accessed or modified. No development, test or scratch database was contacted.
- No migration was applied or executed. The draft is not in `migrations/versions/`.
- No seed command was run, and no dependency or configuration was changed.
- No `.env`, credential or secret was read or modified.
- No Git stage, commit, push, merge, rebase, amend or branch change occurred. HEAD is still `426e9da`.

*(S1 closing line, as written: "Stop after S1. Waiting for your review and explicit approval before S2.")*

## 10. After S1: S2.2 promotion and verification

| | Plan at S1 | What happened |
| --- | --- | --- |
| Promotion | Move the drafts to `app/` and `migrations/versions/` unchanged | Done in S2.2 Stage 1. The model files and the migration are byte-identical to the drafts, which are kept as regression references (`backend/drafts/s1_curriculum/README.md`). `EXPECTED_TABLES` gained the six names (+6 lines). |
| Static tests | Delete or turn into permanent checks | Kept as permanent checks (44 tests; three inertness tests became promoted-state tests and the additive-only test became a byte-identity test). |
| Database | Disposable `_test` databases on the existing setup | A separate local PostgreSQL 16.15 cluster; databases `cyberrange_s2*_test`. PostgreSQL 17 was not tested. |
| Defects | none expected | Two found: the rationale CHECK accepted tab/newline-only text (fixed: `rationale ~ '\S'`), and a strength test used a value too long for `VARCHAR(4)` (test fixed). Both corrected with approval; `DB-E` was downgraded and re-upgraded. |
| Results | B1 to B15 | All executed checks met their expected outcomes: B9 to B11 90 passed; B14 736 passed, 0 failed, 0 skipped; `alembic check` clean; API responses 48 of 48 identical (including four pre-existing 500s); Foundations self-check verification passed across all four scenarios: B8a–B8c failed as designed, and B8d succeeded. B15 frontend 507 passed, 19 skipped, clean (run on a copy, because the repository has no `node_modules`). B1 is not separately evidenced and B8 as a stub failure was not run separately (`04`, section E). |
| Repository | Nothing committed | Still nothing staged, committed or pushed. HEAD is `426e9da`. |

Known limitations after S2.2: PostgreSQL 17 untested; NBSP-only and zero-width-space-only rationales pass the database check; the pre-existing `GET /assessments/attempts/{attempt_id}` 500 is unfixed.

# S1.2 Migration, backfill, safety and rollback

Status (updated after S2.2): **approved at S1, promoted without design changes in S2.2, and applied and verified on disposable PostgreSQL 16.15 databases only.** It has not been applied to the development database or any shared database. Written on 21 Dec 2026; the body below is the S1 design as reviewed, kept as the record. Section 9 states what was verified afterwards.

File: `backend/migrations/versions/05f4156b407b_add_curriculum_architecture.py`, revises `195d32f8125f`, one migration for all six tables and three columns (as the B1 plan said). It is byte-identical to the reviewed draft `backend/drafts/s1_curriculum/migrations_versions/05f4156b407b_add_curriculum_architecture.py`, which is retained as a regression reference. A migration that has been applied to a real or shared database is never edited; a later change needs a new revision. (S2.2 corrected the rationale CHECK in this file while it existed only on disposable test databases, after downgrading them.)

Labels: (T) checked by a no-database test, (DB) needed a database; proven in S2.2 (section 9).

## 1. Upgrade, in order

1. **Additive columns.** `learning_paths.kind` (default `'specialisation'`), `modules.slug` (NULL), `modules.kind` (default `'core'`), their CHECKs and `UNIQUE (course_id, slug)`. Existing rows take the defaults; no value is rewritten.
2. **Six `CREATE TABLE`** with all constraints and indexes, in dependency order: `skills`, `skill_prerequisites`, `module_skills`, `learning_path_courses`, `learner_profiles`, `learner_path_interests`.
3. **Backfill** `learning_path_courses` (section 2).
4. **Self-check**: a `DO` block that raises, and so rolls the whole migration back, unless (a) every course has exactly one placement in its own home path and no other placement exists, and (b) when any course exists, exactly one course has the slug `cybersecurity-foundations`, its home path is `ethical-hacking`, and it holds the only `foundation` placement (section 2b). A database with no courses passes.

Rendered offline to SQL text, it is checked against the models table by table and index by index (T).

## 2. Backfill

```sql
INSERT INTO learning_path_courses (id, path_id, course_id, sequence_order, role)
SELECT gen_random_uuid(), c.learning_path_id, c.id,
       ROW_NUMBER() OVER (PARTITION BY c.learning_path_id
                          ORDER BY c.sequence_order, c.created_at, c.id),
       CASE WHEN c.slug = 'cybersecurity-foundations' THEN 'foundation' ELSE 'core' END
FROM courses AS c
ORDER BY c.learning_path_id, c.sequence_order, c.created_at, c.id
```

| Property | How |
| --- | --- |
| Reads `courses`, never writes it | Only `courses` appears in `FROM`; `courses.learning_path_id` is not touched, so no course moves (T) |
| One placement per course, in its **home** path | `path_id = c.learning_path_id`; the self-check proves the count and the match (DB) |
| Foundations is linked, not moved or duplicated | Its home placement is created with role `foundation`. The links to the other pathways are added by the S3 seed, never here |
| Order equals today's order | `ROW_NUMBER` over the existing `sequence_order`. Seeded data (1 to 5) comes out identical. If an existing database has duplicate or gapped orders, they are renumbered 1 to n in the same relative order, so the `UNIQUE (path_id, sequence_order)` cannot fail on legacy data (DB) |
| Deterministic | Ties break on `created_at`, then `id` |
| Set-based and pure SQL | Renders offline; no Python loop, no `get_bind()` |
| Needs PostgreSQL 13+ | `gen_random_uuid()` is built in. The project runs PostgreSQL 17 (S: `docker-compose.yml`). S2.2 tested on PostgreSQL 16.15; PostgreSQL 17 has not been tested |

The only data decision in the migration is the role rule (S1-H in `01`): the course with slug `cybersecurity-foundations` is `foundation`, every other existing course is `core`. It matches S0 doc 02.

**Source check (S, T).** `seed_curriculum.py` defines this slug exactly once, in the `ethical-hacking` list, and `seed_common.py` has `COURSE_SLUG = "cybersecurity-foundations"` and `PATH_SLUG = "ethical-hacking"`. A test reads both files as text and fails if the slug, the path or the single definition changes, so the migration and the seeds cannot drift apart unnoticed.

**Renumbering (S1-I in `01`).** Placement order is numbered 1 to n per path by existing order, so the unique constraint cannot fail on legacy gaps or duplicates. `courses.sequence_order` is never written.

## 2b. Foundations self-check

`courses.slug` has no unique constraint, so the slug alone cannot be trusted. The check runs after the backfill and raises unless the course count is zero or all of these hold:

| Condition | Fails when |
| --- | --- |
| Courses with slug `cybersecurity-foundations` = 1 | the course is missing (0) or ambiguous (2 or more) |
| Placements with role `foundation` = 1 | none received the role, or more than one did |
| No foundation placement is misplaced | the foundation placement is not that course, not in the course's own home path, or that path is not `ethical-hacking` |

A failure raises with the counts in the message (no `%` characters, so the text renders the same offline) and PostgreSQL rolls the whole upgrade back. The check only reads: it never updates `courses`, never moves a course and never creates one (T). Whether it fires correctly on missing, ambiguous and misplaced data was a database check. S2.2 proved it with B8a to B8c (each failed with the exact message and rolled back) and B8d (exactly one correct course, success); see section 9.

**On a fresh database** (migrations then seeds, as the test database is built) the backfill sees zero courses, inserts nothing, and the self-check passes. The S3 seed then creates courses and placements, keyed by (path slug, course slug), idempotently.

**On a database that already holds seeded content** (for example the learner's dev database) it creates 5 placements, all in `ethical-hacking`: orders 1 to 5, Foundations as `foundation`, the other four `core`. The S3 seed later finds them and adds only the missing links.

## 3. What is preserved

| Item | Guarantee |
| --- | --- |
| IDs of courses, modules, lessons, variants, blocks, assessments, questions, options | No statement touches these tables except `ADD COLUMN` on `modules` (T). Ids cannot change |
| Course home (`courses.learning_path_id`) | `courses` is not altered (T) |
| `lesson_progress`, `lesson_activity_progress`, `assessment_attempts`, `attempt_answers`, `xp_awards` | Not mentioned anywhere in the upgrade (T) |
| Scope A XP rules, `/progress`, lesson and assessment endpoints | No code changed; see `03-compatibility-audit.md` |
| `learning_paths` rows | Two rows keep every value; `kind` is added as `specialisation` |

(DB) S2 proves this with a before-and-after snapshot: row counts per table, a hash of the ordered ids of each preserved table, and the JSON of the 6 lesson, 2 assessment and `/progress/summary` responses, taken on a disposable database holding seeded content plus learner progress and XP fixture rows.

## 4. Downgrade

Drops the six tables, their indexes and the three columns with their constraints, in reverse dependency order (T). Every existing table, row and id survives. It **deletes for good**:

- all `learner_profiles` and `learner_path_interests` rows: onboarding and pathway choices, which **cannot be recreated from anything**,
- all skills, prerequisite edges, module mappings and placements,
- the `kind` and `slug` values.

**What can be rebuilt, and when.** Skills, prerequisite edges, module mappings and placements can be reconstructed **only after the S3 seed implementation exists and has been validated**. Until then nothing recreates them: S3 is the step that writes the skill taxonomy, the edges, the module mappings, the module slugs and the cross-pathway placements. Running the upgrade again recreates only the backfilled placements (one per course in its home path), not the skills, edges, mappings or slugs.

| When | Loss |
| --- | --- |
| Right after upgrade, before S3 and before any learner has used onboarding | Nothing of value: the tables hold only the backfilled placements, which the upgrade recreates |
| After S3 has seeded skills, edges, mappings and slugs | Those rows, until the S3 seed code is run again (it is idempotent and validated, so this is a re-seed, not a loss of source) |
| After learners have used onboarding or pathways | Their choices, permanently. Take a `pg_dump` of `learner_profiles` and `learner_path_interests` first |

## 5. Safety analysis

| # | Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- | --- |
| 1 | Migration fails half-way | Low | Partial schema | PostgreSQL runs the upgrade as one transaction; a failure, including the self-check, rolls back everything (DB: proven in S2.2 by B8a to B8c, which forced the failure) |
| 2 | Draft applied by accident | Eliminated for S1 (historical) | | At S1 the draft was outside `migrations/versions/`, and a test asserted that and that the live head was still `195d32f8125f` (T). The migration was promoted deliberately in S2.2; those tests now assert that the live head is `05f4156b407b` and that the live files equal the drafts |
| 3 | Application code deployed before the migration | Medium on promotion | Every query on `learning_paths` or `modules` fails with "column does not exist" | Promote model and migration together; apply the migration first. The existing safeguard already refuses test cleanup on a database that is not at head |
| 4 | Brief table locks | Low | `ALTER TABLE` and new foreign keys take short exclusive locks on `learning_paths`, `modules`, `courses`, `users` | Tables hold tens of rows; run with the app stopped |
| 5 | Foundations course missing, duplicated or in an unexpected path | Low | Upgrade stops | The self-check fails the upgrade and PostgreSQL rolls it back, so nothing is half-applied. Someone then decides how to correct the data (section 2b). Seeds define the course once under `ethical-hacking`, and a test pins that (T) |
| 6 | Existing order has gaps or duplicates | Low | Renumbered placements | `ROW_NUMBER` prevents a unique violation; original `courses.sequence_order` untouched |
| 7 | `gen_random_uuid()` unavailable | Very low | Upgrade fails and rolls back | PostgreSQL 13+; project uses 17 |
| 8 | Constraint SQL rejected by PostgreSQL (regex, `json_typeof`, `least`/`greatest` in an index) | Low | Upgrade fails and rolls back | These are standard PostgreSQL; unproven at S1 (DB), accepted by PostgreSQL 16.15 in S2.2 (PostgreSQL 17 untested) |
| 9 | Downgrade after real use loses learner choices | Medium once launched | Permanent data loss of onboarding and pathway choices | Section 4; dump first. Skills, edges, mappings and placements are rebuildable only after S3 is validated |
| 10 | B3 must widen `diagnostic_status` | Certain | A small B3 migration | Intended (S1-D) |
| 11 | Re-running seeds creates a duplicate course | Unchanged by this migration | | Addressed in S3 (seed refuses a course under another home) |

## 7. Rollback plan

1. Applied to a disposable database: `alembic downgrade 195d32f8125f`. Before S3 and before any learner use it loses nothing of value (section 4).
2. Failed mid-upgrade: nothing to do; the transaction rolled back. Check with `alembic current`.
3. Applied to a database with real learner data: `pg_dump` of `learner_profiles` and `learner_path_interests` first, then downgrade, or fix forward with a new migration. Never edit this migration once it has been applied anywhere.

## 8. Promotion steps

**Plan at S1:** move the files unchanged, add six names to `EXPECTED_TABLES`, apply to disposable databases only, then run the database checks in `04-test-plan.md`.

**What happened in S2.2:** the three model files and the migration were promoted unchanged (checked byte for byte against the drafts), and the six table names were added to `EXPECTED_TABLES` with approval. The migration was applied only to disposable databases (names ending `_test`) on a separate local PostgreSQL 16.15 cluster, not to `cyberrange_test` on `127.0.0.1:55432`. The drafts and the static tests were kept as regression references; see `backend/drafts/s1_curriculum/README.md`.

## 9. After S2.2: verification of this migration

Full evidence and the list of excluded attempts are in `../s2/01-s2-close-out-report.md`. In brief (PostgreSQL 16.15, disposable databases):

| Claim in this document | Result |
| --- | --- |
| Upgrade is one transaction and rolls back on a failed self-check | B8a (0 Foundations courses), B8b (2), B8c (1 in the wrong path): each failed with the exact message, the revision stayed `195d32f8125f` and the schema was byte-identical afterwards. |
| Backfill creates one placement per course, in the home path, orders 1 to n | B6 passed. On the seeded copy: five placements, Foundations as `foundation`, the other four `core`. B8d, with exactly one correct Foundations course, also succeeded. |
| Legacy gaps and duplicates are renumbered in the original relative order | B7 passed. Legacy orders `[0, 7, 7, 20, 20]` became 1 to 5 in the same relative order, with the tie at 7 broken by `created_at`. The first B7 attempt was invalid (its fixture update was rolled back) and is excluded; the redo passed. |
| Existing tables, ids and responses are preserved | B5: 15 tables identical, 48 of 48 responses byte-identical to a same-day old-code baseline. |
| Downgrade restores the previous schema | B12: after the downgrade the schema was byte-identical to the pre-migration schema; after the second upgrade it was byte-identical to the first upgrade. Only five rebuildable placements existed, so nothing irreplaceable was lost. The warning in section 4 about learner data stands. |
| No drift between models and migration | B13: `alembic check` exit 0. |
| Empty database upgrades to 21 tables with no placements | B2 passed. |

Not verified: PostgreSQL 17; concurrent activity during the upgrade; upgrade time on large tables; the migration on the development or any shared database.

# S1.1 Schema and relationship design

Status (updated after S2.2): **approved at S1, promoted without design changes in S2.2, and verified on disposable PostgreSQL 16.15 databases.** Written on 21 Dec 2026 as Step S1 of Scope B1, against baseline `main` at `426e9da` and Alembic head `195d32f8125f`. The body below is the S1 design as it was reviewed; it is kept as the design record. Two details were corrected during S2.2 (the rationale CHECK, and one test value). Section 9 lists what was found and proved afterwards. The verification evidence is in `../s2/01-s2-close-out-report.md`.

Code: the design is implemented in `backend/app/models/curriculum.py` (new) and additions to `backend/app/models/learning.py` and `backend/app/db/base.py`. These are byte-identical copies of the reviewed drafts in `backend/drafts/s1_curriculum/models/`, which are retained as regression references. Evidence labels: (S) read in source, (T) checked by a test in `tests/test_s1_draft_static.py`, (P) proposal that was accepted, (DB) needed a database to prove; proven in S2.2 (section 9).

## 1. What changes

| | Count | Detail |
| --- | --- | --- |
| New tables | 6 | `learning_path_courses`, `skills`, `skill_prerequisites`, `module_skills`, `learner_profiles`, `learner_path_interests` |
| New columns on existing tables | 3 | `learning_paths.kind`, `modules.slug`, `modules.kind` |
| Tables after the migration | 21 | 15 today (S) plus 6 |
| Existing tables untouched | 13 | everything except `learning_paths` and `modules`; `courses` is not altered at all (T) |
| Existing columns changed or removed | 0 | (T: no `DROP`, `UPDATE`, `RENAME` or `ALTER COLUMN` in the upgrade) |

IDs are UUIDs, generated in Python (`uuid.uuid4`), like every existing table (S). Enumerations are `VARCHAR` plus a named `CHECK`, never native enums, as `LearningPath.level` already does (S, decision S0-H).

## 2. Relationships

```
learning_paths ──< learning_path_courses >── courses ──< modules ──< lessons ...   (existing chain, unchanged)
      │ home: courses.learning_path_id (kept, NOT NULL, CASCADE)                  │
      └────────────────────────────────────────────────────────────────────────────┘
modules ──< module_skills >── skills ──< skill_prerequisites >── skills
                              skills ──(parent_id)── skills          (domain row to leaf)
users ── 1:1 ── learner_profiles
users ──< learner_path_interests >── learning_paths
users ──< lesson_progress / xp_awards / assessment_attempts           (existing, untouched)
```

Two relationships join a path and a course, and they do different jobs:

- **Home** (`courses.learning_path_id`, existing): exactly one per course, the publish gate used by the seven join sites. Not changed.
- **Placement** (`learning_path_courses`, new): where a course appears in a pathway's roadmap, in what order and role. A course can have several.

## 3. New tables

### `learning_path_courses`

| Column | Type | Null | Notes |
| --- | --- | --- | --- |
| `id` | uuid PK | no | |
| `path_id` | uuid FK `learning_paths.id` | no | `ON DELETE CASCADE` |
| `course_id` | uuid FK `courses.id` | no | `ON DELETE CASCADE` |
| `sequence_order` | integer | no | `CHECK >= 1` |
| `role` | varchar(10) | no | `foundation`, `core`, `elective` (named CHECK) |
| `created_at` | timestamptz | no | default `now()` |

Constraints: `UNIQUE (path_id, course_id)` blocks a duplicate pathway-course association; `UNIQUE (path_id, sequence_order)`. Index: `ix_learning_path_courses_course_id` ("where is this course placed"; `path_id` lookups use the unique constraint). Accepted limitation: swapping two orders needs three updates because the order constraint is immediate, not deferrable (P; seeds never reorder).

### `skills`

| Column | Type | Null | Notes |
| --- | --- | --- | --- |
| `id` | uuid PK | no | |
| `key` | varchar(80) | no | unique. `computing` for a domain, `net.ip-addressing` for a skill |
| `name` | varchar(150) | no | |
| `description` | text | no | the "The learner can ..." definition |
| `kind` | varchar(6) | no | `domain` or `skill` |
| `parent_id` | uuid FK `skills.id` | yes | `ON DELETE RESTRICT` |
| `evidence_mode` | varchar(9) | yes | `knowledge`, `practical`, `rubric` |
| `is_active` | boolean | no | default true. A skill is retired, never deleted or re-keyed (D12) |
| `framework_refs` | json | yes | left empty in B1 (S0 doc 05, section 7) |
| `created_at` | timestamptz | no | |

Row-shape checks (T, DB): a domain has no parent and no evidence mode; a skill has both (`ck_skills_kind_shape`); keys match `^[a-z]+$` for a domain and `^[a-z]+[.][a-z0-9]+(-[a-z0-9]+)*$` for a skill (`ck_skills_key_format`); a row is not its own parent. Index `ix_skills_parent_id`.

### `skill_prerequisites`

| Column | Type | Null | Notes |
| --- | --- | --- | --- |
| `id` | uuid PK | no | |
| `skill_id` | uuid FK `skills.id` | no | the skill that needs the other. `CASCADE` |
| `requires_skill_id` | uuid FK `skills.id` | no | `CASCADE` |
| `strength` | varchar(4) | no | `soft` (default) or `hard` |
| `rationale` | text | no | non-blank, for every edge (S0 doc 04 gives one per edge). Implemented as `rationale ~ '\S'` (S2.2; section 9) |
| `created_at` | timestamptz | no | |

Constraints: `UNIQUE (skill_id, requires_skill_id)`; no self edge; non-blank rationale (`ck_skill_prerequisites_rationale`, `rationale ~ '\S'`; the S1 draft used a `btrim` form that S2.2 showed to be too weak, section 9). **Anti-symmetry index** `uq_skill_prerequisites_pair` on `(least(skill_id, requires_skill_id), greatest(...))` refuses the reverse edge, because A needs B and B needs A is a cycle (P). Longer cycles are caught by the S3 validator. Index `ix_skill_prerequisites_requires_skill_id` ("what depends on this skill").

### `module_skills`

| Column | Type | Null | Notes |
| --- | --- | --- | --- |
| `id` | uuid PK | no | |
| `module_id` | uuid FK `modules.id` | no | `CASCADE` |
| `skill_id` | uuid FK `skills.id` | no | `CASCADE` |
| `relation` | varchar(8) | no | `teaches` or `requires` |
| `created_at` | timestamptz | no | |

Constraint: `UNIQUE (module_id, skill_id)`. That one constraint blocks a duplicate module-skill association **and** stops a module both teaching and requiring the same skill (S0 rule P-03) (T). Index `ix_module_skills_skill_relation (skill_id, relation)` serves "which modules teach this skill" (coverage and availability, S0 rules 4 to 6). A skill taught in two modules is simply two rows (S0-A).

### `learner_profiles`

| Column | Type | Null | Notes |
| --- | --- | --- | --- |
| `id` | uuid PK | no | |
| `user_id` | uuid FK `users.id` | no | `UNIQUE`, `CASCADE` |
| `onboarding_status` | varchar(11) | no | `not_started` (default), `skipped`, `completed` |
| `onboarding_version` | integer | yes | |
| `weekly_goal_minutes` | integer | yes | 1 to 10080 (minutes in a week) |
| `diagnostic_status` | varchar(13) | no | `not_available` (default) or `skipped` **only** |
| `self_reported` | json | no | default `{}`, must be a JSON object |
| `created_at`, `updated_at` | timestamptz | no | |

`diagnostic_status` cannot hold `completed` in B1 (T). B3 adds it in its own migration, so no row can claim a finished diagnostic before one exists (decision D2).

### `learner_path_interests`

| Column | Type | Null | Notes |
| --- | --- | --- | --- |
| `id` | uuid PK | no | |
| `user_id` | uuid FK `users.id` | no | `CASCADE` |
| `path_id` | uuid FK `learning_paths.id` | no | `CASCADE` |
| `state` | varchar(9) | no | `following`, `exploring`, `archived` |
| `is_primary` | boolean | no | default false |
| `start_mode` | varchar(17) | no | `foundations_first` (default) or `pathway_first` |
| `created_at`, `updated_at` | timestamptz | no | |

Constraints: `UNIQUE (user_id, path_id)`; a **partial unique index** `uq_learner_path_interests_one_primary (user_id) WHERE is_primary` (at most one primary per learner); `CHECK (NOT is_primary OR state = 'following')`. Index `ix_learner_path_interests_path_id`.

## 4. Changes to existing tables

| Table | Column | Type | Default | Constraint |
| --- | --- | --- | --- | --- |
| `learning_paths` | `kind` | varchar(14) NOT NULL | `'specialisation'` | `ck_learning_paths_kind` (`specialisation`, `foundation`) |
| `modules` | `slug` | varchar(170) NULL | none | `UNIQUE (course_id, slug)`; format `^[a-z0-9]+(-[a-z0-9]+)*$` when set |
| `modules` | `kind` | varchar(9) NOT NULL | `'core'` | `ck_modules_kind` (`core`, `optional`, `challenge`) |

`NULL` slugs never collide, so all 21 existing modules stay valid until S3 fills slugs from an explicit title-to-slug table (never guessed).

## 5. Claimed, covered and demonstrated in the schema

| Kind | Where it lives | Guarantee |
| --- | --- | --- |
| Claimed | `learner_profiles.self_reported` (JSON), `learner_path_interests` | No foreign key from either table to `skills`, `lessons` or any progress table (T). A claim cannot become coverage because nothing joins them. |
| Covered | **Not stored.** Derived from `lesson_progress` through `module_skills` | No `covered`, `completed` or `score` column exists on any new table (T). |
| Demonstrated | **Not in B1** | No evidence, band or proficiency column. B3 adds its own tables. |

XP: no new table or column touches `xp_awards`, and the migration never mentions it (T). Start mode is a column on `learner_path_interests` only; progress, lesson and XP code never reads it.

## 6. Who enforces what

The database enforces the shape of a row and the uniqueness of an association. These rules span rows and are enforced by the S3 seed validator, and tested there:

| Rule | Why not a constraint |
| --- | --- |
| A skill's parent is a domain, not another skill | cross-row |
| Prerequisite edges and module mappings point at leaf skills, not domains | cross-row |
| No prerequisite cycle longer than two | graph property |
| A hard edge points at a skill with available teaching content (S0 rule 6d) | depends on published content, which changes |
| A module teaches at least one skill, except an integration module (S0 Q9) | policy |
| A course's role in a path agrees with the path's kind | policy |

## 7. Additions beyond S0 (for your review)

This is the single list. `05-s1-report.md` uses the same nine IDs, in the same order. Items S1-A to S1-G add a column or constraint that the S0 text did not spell out. S1-H and S1-I are data rules in the backfill. Each can be removed without side effects on the rest, except where noted.

| ID | Addition | Justification | Cost or trade-off |
| --- | --- | --- | --- |
| S1-A | `skills.kind` and `skills.evidence_mode` columns | S0 doc 03 gives every skill an evidence mode and stores domains as rows, but the S0 table sketch did not list the columns. `kind` makes "leaf skills only" a query instead of an inference from `parent_id`. | Two extra columns, tied together by `ck_skills_kind_shape`. |
| S1-B | `rationale` NOT NULL and non-blank on every prerequisite edge (S2.2: enforced as `rationale ~ '\S'`) | S0 doc 04 supplies one rationale per edge, and a hard edge needs a reason a reviewer can challenge. | Every seeded edge must carry text. The database check is a floor: it still accepts text made only of non-breaking or zero-width spaces, which the S3 validator must reject (section 9). |
| S1-C | Index refusing the reverse edge (A needs B, then B needs A) | A 2-cycle is the simplest invalid graph and is cheap to block in the database. Longer cycles stay with the S3 validator. | Removable alone. Blocks a reverse edge even with a different strength. |
| S1-D | `diagnostic_status` accepts only `not_available` and `skipped` | Makes decision D2 (no scored diagnostic in B1) a database fact, so no row can claim a diagnostic that cannot exist. | B3 must widen the CHECK in its own migration. That is intended. |
| S1-E | Format CHECKs on `skills.key` and `modules.slug` | Keys and slugs are identifiers. D12 lets keys change only until B3's first evidence row, so malformed ones are better rejected on insert. | A key outside the pattern fails to insert. |
| S1-F | `weekly_goal_minutes` between 1 and 10080 | 10080 is the number of minutes in a week (7 x 24 x 60). It rejects zero, negative and impossible values. S0 gives the field no range, so this is a sanity limit only. NULL means no goal set. | It is not a product rule. A tighter limit (for example a maximum study load) belongs in the S5 request validation, which is easy to change; widening this CHECK needs a migration. |
| S1-G | A primary pathway must be `following`, and a learner has at most one primary | Recommendations and the default roadmap need one unambiguous focus. A pathway the learner is only exploring or has archived should not drive them. The partial unique index enforces one primary per learner. | The API (S5) must clear the old primary and set the new one in one transaction, in that order, because the index is checked immediately. Archiving the primary pathway means clearing `is_primary` first. |
| S1-H | Backfill role rule: the course with slug `cybersecurity-foundations` gets role `foundation`, every other existing course gets `core` | Roles are needed on the placement from the first day (S0-G computes availability for a foundation pathway from foundation-role courses). The seed sources define this slug once, under `ethical-hacking` (`seed_curriculum.py` and `COURSE_SLUG` in `seed_common.py`), and `find_module` and the API test already identify the course by it. Matching by title or by position would be less reliable. `courses.slug` has no unique constraint, so the migration self-check now fails the upgrade unless, when any course exists, exactly one course has this slug, its home path is `ethical-hacking`, and it is the only foundation placement. An empty database passes. | A database that has courses but not this one cannot upgrade until someone decides what to do; the failed upgrade changes nothing. The alternative of marking every course `core` and letting S3 set the role leaves the foundation role absent until S3 and makes the availability rule depend on a later seed. |
| S1-I | Backfill renumbers placement order 1 to n inside each path, ordered by existing `sequence_order`, then `created_at`, then `id` | The `UNIQUE (path_id, sequence_order)` constraint could otherwise fail the migration on legacy gaps or duplicates. Relative order is preserved, seeded data (1 to 5) comes out identical, and `courses.sequence_order` is not touched. | Placement numbers can differ from the course's own `sequence_order` on a database with gaps. Failing loudly was the alternative, and you chose renumbering. |

Choices that follow S0 or the repository's conventions, not new additions:

| Item | Reason |
| --- | --- |
| `ON DELETE RESTRICT` only on `skills.parent_id`; `CASCADE` on every other new foreign key | Matches the existing foreign keys; stops one domain delete cascading through leaf skills, mappings and edges. Skills are retired with `is_active`, not deleted. |
| `UNIQUE (path_id, sequence_order)` not deferrable | Specified in S0; accepted by you. Swapping two orders takes three updates, and seeds never reorder. |
| `framework_refs` kept as a nullable JSON | S0 doc 05 keeps it empty in B1; cheaper to keep than to add later. |

## 8. Model-side additions (`learning.py`; drafted in S1, promoted in S2.2)

`LearningPathKind`, `ModuleKind` enums; `LearningPath.kind`, `Module.slug`, `Module.kind`; relationships `LearningPath.placements`, `Course.placements`, `Module.skill_links` (all `cascade="all, delete-orphan"`, `passive_deletes=True`, so the database cascade does the work). The edits only **add** lines to the two existing files (T): against `426e9da`, `learning.py` is +80/−0 and `base.py` is +37/−0.

## 9. After S2.2: what changed and what was proved

**Plan versus implementation.** The schema shipped as designed in sections 1 to 8, with these differences from the S1 draft:

| Item | S1 draft | Implemented (S2.2) | Why |
| --- | --- | --- | --- |
| `ck_skill_prerequisites_rationale` | non-blank by a `btrim`-based expression | `rationale ~ '\S'`, in the model and the migration; constraint name unchanged | `btrim` strips only spaces, so a tab- or newline-only rationale was accepted. Found by the first Stage 2 test run and corrected with approval. |
| Strength test value | `'maybe'` | `'weak'` | `strength` is `VARCHAR(4)`, so a five-character value failed on length before the CHECK ran. The defect was in the test, not the schema. |
| Docstrings | wording describing the files as proposed and inert | status-neutral wording | Stage 1 promotion. No statement changed. |

**Verification of the (DB) items** (PostgreSQL 16.15, disposable instances; details and logs in `../s2/01-s2-close-out-report.md`):

| Item | Result |
| --- | --- |
| PostgreSQL accepted the DDL (regex CHECKs, `json_typeof`, the `least()`/`greatest()` index, the partial index, `gen_random_uuid()`, the `DO` block) | Yes. The upgrade succeeded on an empty database and on three populated ones (B4/B5/B6, B7 and B8d); it failed by design on the three Foundations-fault databases (B8a to B8c). |
| Constraint rejections and acceptances (B9, B10), cascades (B11) | 90 tests passed, after the two corrections above. |
| No model drift (`alembic check`, B13) | Exit 0, "No new upgrade operations detected." |
| Existing tables and API responses preserved (B5) | 15 tables identical; 48 of 48 responses byte-identical (44 × 200, 4 × 500, where the 500s are a pre-existing defect on `GET /assessments/attempts/{id}`). |
| Backfill and Foundations self-check (B6, B7, B8a to B8d) | Passed, including the failure messages for missing, ambiguous and misplaced Foundations data. |
| Downgrade and re-upgrade (B12) | Schema byte-identical after each step. |

**Limitations that remain.** All database evidence is from PostgreSQL 16.15; the project's `docker-compose.yml` targets PostgreSQL 17 and was not tested. `rationale ~ '\S'` accepts NBSP-only and zero-width-space-only text, so the S3 validator needs its own check.

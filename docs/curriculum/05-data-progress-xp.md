# Data relationships, learner progress and XP reconciliation

Status: draft for review. Part of the B1 curriculum specification (S0). Nothing here is implemented.

## 1. Entities and how they relate

Existing tables are marked (E), proposed tables (N). Proposed tables arrive in one migration in S1, which is drafted and stopped for your approval. No table in this list is created by S0.

```
learning_paths (E) ──< learning_path_courses (N) >── courses (E)
        │ home FK (courses.learning_path_id, kept)        │
        └───────────────────────────────────────────────>│
courses (E) ──< modules (E, +slug +kind) ──< lessons (E) ──< lesson_variants (E) ──< lesson_content_blocks (E)
modules ──< module_skills (N) >── skills (N) ──< skill_prerequisites (N) >── skills
users (E) ── 1:1 ── learner_profiles (N)
users ──< learner_path_interests (N) >── learning_paths
users ──< lesson_progress (E) ──< lesson_activity_progress (E)
users ──< xp_awards (E)           users ──< assessment_attempts (E)
```

| Table | Status | Purpose in B1 |
| --- | --- | --- |
| `learning_paths` | E, + `kind` | Pathway rows. `kind` is `specialisation` or `foundation`. |
| `learning_path_courses` | N | Placement of a course in a pathway (`02`). |
| `courses`, `lessons`, `lesson_variants`, `lesson_content_blocks` | E | Unchanged. |
| `modules` | E, + `slug`, + `kind` | Gains slug and kind only. |
| `skills` | N | 40 leaf skills and 10 domain grouping rows (`03`). |
| `skill_prerequisites` | N | Soft edges; hard edges need a rationale (`04`). |
| `module_skills` | N | `teaches` or `requires` per module. |
| `learner_profiles` | N | Onboarding status and self-reported background. One row per user. |
| `learner_path_interests` | N | Following, exploring or archived, one primary, and the start mode. |
| `lesson_progress`, `lesson_activity_progress`, `assessment_attempts`, `attempt_answers`, `xp_awards` | E | Unchanged. |

Totals: 15 tables today (S, including `users`); 6 new tables give 21. IDs are UUIDs.

All new enumerated columns are varchar with a CHECK constraint, following the existing `LearningPath.level` convention (non-native, `create_constraint=True`, S): decision S0-H. This resolves open decision D9 of the planning report.

## 2. Three kinds of knowledge are kept separate

| Kind | Meaning | Where it comes from | Stored in B1? |
| --- | --- | --- | --- |
| **Claimed** | What the learner says they know. | Onboarding self-report (`learner_profiles.self_reported`) and the learner's chosen lesson level. | Yes, as self-report only. |
| **Covered** | A module that teaches the skill has been completed. | Derived from `lesson_progress`. | **No.** Computed on read. |
| **Demonstrated** | The learner has produced evidence (answers, practical result, judged work). | B3 evidence model. | **No.** Not built in B1. |

Rules that follow:

1. **Claimed never becomes covered or demonstrated.** No code path may turn a self-report, a start mode or a chosen lesson level into a completed lesson, a covered skill or a proficiency band. (The chosen lesson level is a self-selection, not evidence, even though it is stored on the lesson progress row; S.)
2. **Covered is not mastery.** A learner can finish a module and not know the skill. The interface says "covered", not "learned" or "proficient".
3. **Demonstrated is B3.** B1 persists no band, no score and no threshold. The bands accepted in D3 (Not assessed, Emerging, Developing, Competent, Proficient) are displayed only for "Not assessed" in B1, and every skill is Not assessed.
4. The roadmap never combines the three into one number.

## 3. What is derived and how

| Derived value | Rule |
| --- | --- |
| Lesson completed | Existing rule: every TEXT and INTERACTIVE activity in the learner's **selected variant** is completed (S, `update_lesson_completion`). |
| Module completed | All of its published lessons are completed, and it has at least one. |
| Module `coming_soon` | It has no published lessons. |
| Skill covered | Any module that teaches the skill is completed (decision S0-A). |
| Module state | completed, in_progress, available, soft_locked, hard_locked, coming_soon. `hard_locked` is unused in B1 (there are no hard edges). |
| Skill has available teaching content | At least one of its teaching modules has a published lesson (decision S0-I). |
| `soft_locked` | The module's derived prerequisites include a skill that is **uncovered and has available teaching content**. An uncovered prerequisite with no available teaching content is shown as "not yet available", is never recommended and never soft-locks. |
| Pathway availability | By pathway kind: a `specialisation` is `available` through published lessons in `core` or `elective` courses; a `foundation` pathway through published lessons in `foundation` courses (decision S0-G, `02`). Computed, never stored. |
| Remaining time | Sum of published lesson minutes not yet completed, using the learner's selected variant where one exists. Stored `estimated_hours` and declared module minutes are never used as learning time. |

Module prerequisites are derived exactly as in `04-prerequisites.md`. Nothing derived is written to the database. This keeps one source of truth (`lesson_progress`) and avoids a second table that could disagree with it.

## 4. Start mode: ordering only

`learner_path_interests.start_mode` has two values per pathway: `foundations_first` (default) and `pathway_first`.

| Aspect | `foundations_first` | `pathway_first` |
| --- | --- | --- |
| Which module is `next` | The first useful foundation module while the pathway's prerequisites are uncovered. | The first pathway module, flagged `soft_locked` with `missing_prerequisites`. |
| Alternative offered | When `next` is a foundation module, a guaranteed first alternative "Go straight to {pathway}". | The alternative is the foundation prerequisite. |
| Completion, coverage, XP | Not changed. | Not changed. |
| Locks | Not changed. | Not changed. A soft lock informs; it never prevents starting. |

Guarantees (each has a test in `07`'s list and S4's acceptance criteria):

- Changing the mode creates no `lesson_progress` row, no `xp_awards` row and no change to any derived coverage.
- Changing the mode twice returns the original ordering.
- It is a per-pathway setting, because a learner may want to go straight to one pathway but build foundations before another.
- The mode is a **recommendation preference**. It is never read by the progress, lesson or XP code.

## 5. Reconciliation with the existing progress and XP implementation (S)

| Existing behaviour | B1 relationship |
| --- | --- |
| `lesson_progress` is unique per (user, lesson) (`uq_lesson_progress_user_lesson`). It holds status, `completion_percentage`, `started_at`, `last_activity_at`, `completed_at`, and a CHECK that `completed_at` is set only at 100%. | The only progress source. B1 reads it and never writes it. |
| `lesson_activity_progress` tracks attempts and completion per content block. | Unchanged. |
| A level (variant) is fixed per lesson. A different level returns 409 ("Changing levels requires an explicit level-change operation"). | Module completion is therefore stable; B1 adds no level change. |
| XP: text activity 5, multiple-choice activity 10, lesson complete 25, assessment first pass 50. Daily goal 50 XP, 3 XP-eligible attempts, day boundary in Asia/Kolkata (`app/services/xp.py`). | **Unchanged.** Every Scope A rule is preserved. |
| XP is keyed by block id (activity) and lesson id (lesson complete), written through a ledger unique key and a per-user lock. `xp_awards` stores user, source type, source id and amount, and **no path or course id**. | XP is independent of paths, skills and start mode. A lesson earns the same XP whichever pathway the learner reached it through. |
| `POST assessments/{id}/submit` awards 50 XP for a first pass of any published assessment, and `assessments.lesson_id` is NOT NULL. | A diagnostic that reused this would earn XP. Therefore **the scored diagnostic is B3 and carries no XP** (decision D2). B1 uses no assessment for onboarding. |
| `/progress` routes use `require_roles(UserRole.LEARNER)`. | The new `/me/*` routes are also learner-only. |
| `GET /progress/summary` totals the published lessons the learner can see through the home-path join. | Unchanged. It must be byte-identical before and after S3 on a disposable database. |

### What B1 never writes

- `onboarding`, `profile`, `pathways` and `start_mode` calls write only `learner_profiles` and `learner_path_interests`.
- They create **zero** rows in `xp_awards`, `lesson_progress`, `lesson_activity_progress`, `assessment_attempts` and `attempt_answers`.
- No `GET` writes anything. The roadmap and next-step reads are pure.
- The pilot lessons (`06`) earn XP only through the existing activity and lesson rules, exactly like the six existing lessons.

## 6. Invariants and the tests that prove them

Numbering follows the planning report and addendum (B1-xx backend, F1-xx frontend); the full list is in the planning report. The ones that carry this specification:

| Invariant | Test to write (S3 to S5) |
| --- | --- |
| Existing lessons, assessments and progress responses unchanged | Before and after snapshot of the 6 lesson, 2 assessment and `/progress/summary` responses (replaces B1-07) |
| Foundations course has one row, one home | Count of `courses` with slug `cybersecurity-foundations` is 1; its `learning_path_id` is `ethical-hacking` |
| Seeds are idempotent and refuse a second home | Run twice: no new rows; a conflicting slug raises `SeedError` |
| Onboarding and profile calls do not touch XP or progress | Row counts before and after for the five progress and XP tables |
| Start mode only reorders | Same module states and skill coverage in both modes; B1-34 to B1-39 |
| Skills graph is valid | Acyclic, no self edge, no duplicate edge, every skill has a teaching module, no hard edge points at a skill with no available teaching content (tests P-01 to P-04 in `04-prerequisites.md`) |
| Unavailable prerequisites are harmless | An uncovered prerequisite with no available teaching content is shown as not yet available, never recommended, never soft-locks (P-05 to P-09 in `04`) |
| Pathway availability depends on pathway kind | Tests A-01 to A-12 in `02-foundations-and-courses.md`, both kinds, including the shared-course case |
| Remaining time ignores stored estimates | With stored `estimated_hours` changed in a fixture, the roadmap's remaining time does not change; it changes only with published lesson minutes and the selected variant |
| Claimed stays claimed | Self-reported "regular" experience yields no covered skill and no completed module |
| `/me/*` is learner-only | A non-learner role receives 403 |
| Strict request bodies | Unknown fields are rejected; the user id comes from the token only |

## 7. Not decided here

- The scoring rule that turns evidence into a band (B3).
- Whether a retake replaces or adds to evidence (B3).
- Level change for a lesson already started.
- Any mapping to an external framework such as NICE: the framework version and identifiers were not verified, so B1 stores none (`skills.framework_refs` stays empty).

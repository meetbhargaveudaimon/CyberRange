# Foundations, courses and link relationships

Status: draft for review. Part of the B1 curriculum specification (S0). Nothing here is implemented.

## Decision D1: link, do not re-home

Cybersecurity Foundations stays exactly where it is. Today it is a course whose `learning_path_id` points at `ethical-hacking` (S). B1 adds a link table so the same course can also appear under the Security Foundations pathway and under each specialisation, without moving or copying it.

Why not move it (checked in source, S):

- `find_module` in `seed_common.py` defaults to path `ethical-hacking` and course `cybersecurity-foundations`, and `seed_lessons.py`, `seed_assessments.py` and `tests/test_seeds_db.py` rely on that default.
- Seeds create courses by (path, slug) and never update; moving the home would let the next seed run insert a second course.
- Seven join sites require the home path to be published (see below). Making a new foundation path the home, while it is unpublished, would hide all 6 lessons and 2 assessments with a 404.

### What must not change (preserved identity)

| Item | Rule |
| --- | --- |
| Course id, slug `cybersecurity-foundations`, title, `learning_path_id` | Unchanged |
| The 4 modules and their sequence | Unchanged |
| The 6 lessons, 18 variants, 54 content blocks, 2 assessments, 10 questions, 40 options | Unchanged (ids, slugs and text) |
| `lesson_progress`, `lesson_activity_progress`, `assessment_attempts`, `attempt_answers`, `xp_awards` | Unchanged; none of them stores a path or course id (S) |
| `/progress/summary`, lesson responses, assessment responses | Byte-identical before and after S3 on a disposable database (the snapshot test replaces the old B1-07) |

## The relationship model

```
learning_paths (home, publish gate)
   1 ──── * courses                 courses.learning_path_id  (kept, NOT NULL)
   * ──── * courses                 learning_path_courses     (new: placement)
courses 1 ── * modules 1 ── * lessons
modules * ── * skills                module_skills             (new)
```

### Two relationships between a path and a course

1. **Home** (`courses.learning_path_id`, existing). Exactly one per course. It is the publish gate used by the seven join sites. It never changes in B1.
2. **Placement** (`learning_path_courses`, new). Zero or more per course. It says where the course appears in a pathway's roadmap, in what order, and in which role.

Every existing course gets a placement row in its home path (backfilled from the home FK), so the roadmap reads one table and does not need a special case.

### `learning_path_courses` rules

- Columns: `path_id`, `course_id`, `sequence_order` (integer, 1-based), `role` in `foundation`, `core`, `elective` (varchar plus CHECK, following the existing non-native enum convention: decision S0-H).
- `UNIQUE (path_id, course_id)` and `UNIQUE (path_id, sequence_order)`.
- A placement never overrides the publish gate. A course appears in a roadmap only if **its home path, itself, its modules and its lessons are published** (the same rule the seven join sites already apply).
- Deleting a path removes its placements; it never deletes a course that is placed elsewhere only by link (the cascade on `courses.learning_path_id` is unchanged and remains the sole destroyer of courses).

### Placement rows for April (S3 seed target)

| Path | Order | Course | Role | Home path of the course |
| --- | --- | --- | --- | --- |
| `security-foundations` | 1 | Cybersecurity Foundations | foundation | `ethical-hacking` |
| `ethical-hacking` | 1 | Cybersecurity Foundations | foundation | `ethical-hacking` |
| `ethical-hacking` | 2 | Reconnaissance & Enumeration | core | `ethical-hacking` |
| `ethical-hacking` | 3 | Web Application Security | core | `ethical-hacking` |
| `ethical-hacking` | 4 | Vulnerability Assessment | core | `ethical-hacking` |
| `ethical-hacking` | 5 | Penetration Testing & Reporting | core | `ethical-hacking` |
| `application-security` | 1 | Cybersecurity Foundations | foundation | `ethical-hacking` |
| `application-security` | 2 | Web Application Security | core | `ethical-hacking` |
| `defensive-security`, `cloud-infrastructure-security`, `digital-forensics-incident-response`, `threat-intelligence-malware-analysis`, `governance-risk-compliance` | 1 | Cybersecurity Foundations | foundation | `ethical-hacking` |

The Ethical Hacking rows keep the existing `sequence_order` values (1 to 5), taken from the home data, not retyped.

### Seed safety rules (S3 and B2)

1. Placement rows are keyed by (path slug, course slug). Seeds must be idempotent: running twice creates nothing new and changes nothing.
2. A seed must **not create a course under a path other than its declared home**. If a course slug already exists under a different path, the seed stops with `SeedError`. This closes the duplicate-course risk described in D1.
3. Existing seed commands keep working unchanged: `find_module` keeps its defaults (`ethical-hacking`, `cybersecurity-foundations`). B2 adds an optional `course_slug` to lesson seed entries for the Reconnaissance pilot lesson; entries without it behave as today (S).
4. Seeds never update an existing row (S). Corrections to existing lessons are a separate decision (Q5 in `07`).
5. Module slugs are populated by an explicit mapping (title to slug) in S3; the backfill must not guess.

## The seven join sites on the course-to-path link

All of them require Lesson, Module, Course and LearningPath to be published (S):

| File | Lines | Use |
| --- | --- | --- |
| `routes/lessons.py` | 55, 155 | lesson list and detail |
| `routes/progress.py` | 129, 145, 411 | summary total, summary own records, `start_lesson` |
| `routes/assessments.py` | 62 | assessment access |
| `services/seed_common.py` | 38 | `find_module` |

B1 does not edit any of them. The home FK and its publish rule stay authoritative. `GET /lessons/{id}` returns one `learning_path` (the home). No frontend screen reads that field today (grep of `src/`, S). If a lesson ever needs "which pathway am I in", the learner's interests answer it, not this field.

## Availability rule (decision S0-G)

Availability is decided by the pathway's `kind`, using the placement `role` of each course in **that** pathway and the publication rule above (lesson, module, course and the course's home path all published):

- `kind = specialisation`: `available` when at least one `core` or `elective` course has a published lesson. `foundation`-role courses are ignored. Otherwise `coming_soon`.
- `kind = foundation`: `available` when at least one `foundation`-role course has a published lesson. `core` and `elective` courses are ignored. Otherwise `coming_soon`.

Both states are computed on read from published content and are never stored. The role is read from the placement row of the pathway being evaluated, so the same course can count in one pathway and not in another.

### Availability acceptance tests (S3 and S5)

Each test runs against a disposable database with fixture data in addition to the seeded catalogue.

| ID | Pathway kind | Setup | Expected |
| --- | --- | --- | --- |
| A-01 | specialisation | Only a `foundation`-role course has a published lesson | `coming_soon` |
| A-02 | specialisation | A `core` course has a published lesson | `available` |
| A-03 | specialisation | Only an `elective` course has a published lesson | `available` |
| A-04 | specialisation | A `core` course has lessons but the lesson, module, course or its home path is unpublished | `coming_soon` |
| A-05 | foundation | A `foundation`-role course has a published lesson | `available` |
| A-06 | foundation | The foundation course has no published lesson | `coming_soon` |
| A-07 | foundation | Only `core` or `elective` courses have published lessons | `coming_soon` |
| A-08 | foundation | A `foundation`-role course has lessons but one level of the publication rule is unpublished | `coming_soon` |
| A-09 | both | Cybersecurity Foundations is placed in `security-foundations` and in `application-security` | With only the Foundations lessons published: `security-foundations` is `available`, `application-security` is `coming_soon` |
| A-10 | both | Publish then unpublish a lesson | The result flips on the next read with no write to any availability column (there is none) |
| A-11 | seeded data | Seeded catalogue before B2 | `security-foundations` is `available`; the other seven pathways are `coming_soon` |
| A-12 | seeded data | Seeded catalogue after the B2 pilots | `security-foundations` and `ethical-hacking` are `available`; the other six are `coming_soon` |

A-11 and A-12 change when content changes; they are acceptance checks on the seed, not permanent invariants.

## Modules: slug and kind

- `modules.slug` is nullable and unique per course when set. S3 sets it for all 21 existing modules (table in `03-skills.md`).
- `modules.kind` is `core`, `optional` or `challenge`, default `core`. All 21 existing modules are `core` (S0-F).
- A module is **completed** when all its published lessons are completed by the learner. A module with no published lessons is `coming_soon`, never completed.
- Module completion is stable in B1: a learner's chosen level (variant) is fixed per lesson, and a different level returns 409 (S). Level change is a later feature.

## Course sizes today (S)

| Course | Modules | Module minutes (declared) | Lessons published |
| --- | --- | --- | --- |
| Cybersecurity Foundations | 4 | 60 + 90 + 90 + 75 = 315 | Computer 3, Networking 3, Linux 0, Cybersecurity 0 |
| Reconnaissance & Enumeration | 4 | 60 + 75 + 90 + 90 = 315 | 0 |
| Web Application Security | 5 | 75 + 75 + 90 + 90 + 90 = 420 | 0 |
| Vulnerability Assessment | 4 | 60 + 90 + 90 + 75 = 315 | 0 |
| Penetration Testing & Reporting | 4 | 75 + 120 + 60 + 90 = 345 | 0 |

Declared module minutes and the stored `estimated_hours` on paths are planning numbers, and they are **not authoritative learning time**: the six lessons sum to 65 and 60 minutes against declared 60 and 90, and 21 modules total 28.5 hours against a stored 80 (S). All stored values stay unchanged in S0 and S1. The learner-facing roadmap computes remaining time from **published lesson minutes**, using the learner's selected variant where one exists. For a lesson with no selected variant yet, the rule for which minutes to show (a range, or one stated default) is decided in S5 and recorded then (Q11 in `07`). Reconciling the stored estimates is a separate decision, taken before the catalogue implementation.

## Foundations lesson gap (S, as verified for the B1 addendum)

Lessons needed to complete the Foundations course: Linux 3 to 4, Cybersecurity 3 to 4, Networking 0 to 1, Computer 0. That is 6 to 10 new lessons. B2 delivers 2 of them as pilots (`06-pilot-lessons.md`). The rest is content authoring beyond B1.

## Programming, Web and Data Foundations (outline only)

A second foundation course is proposed (P) for the application-security route and for later pathways. In B1 it is an outline in this document only. It is not a database row, because a course row with zero modules would count as a placement with nothing to show, and because its scope depends on decision Q4.

# B2 pilot lessons

Status: draft for review. Part of the B1 curriculum specification (S0). Nothing here is implemented, and **no lesson content is written in S0**. This file fixes what the two pilot lessons are and where they go, so B2 can be estimated and reviewed.

Decision D11: B2 includes one introductory Reconnaissance lesson and one Linux Fundamentals lesson. They are content deliverables of B2, not extra B1 implementation work.

## Why these two

| Pilot | What it lets us demonstrate | What it cannot |
| --- | --- | --- |
| Reconnaissance lesson | A published lesson inside a **specialisation** pathway, so availability is `available` for Ethical Hacking by real content, not only by foundation content. | A soft lock inside Ethical Hacking. `Introduction to Reconnaissance` has no uncovered prerequisites, so it is never soft-locked. A `pathway_first` soft lock inside that pathway cannot be shown until Network Discovery has a lesson. This is a known limitation and is stated in the demonstration script. |
| Linux lesson | A soft lock that is real: `Linux Fundamentals` derives prerequisites `computing.files-filesystems`, `computing.file-permissions` and `computing.processes`, all taught in Computer Fundamentals (which has lessons). A learner who has not finished Computer Fundamentals sees the Linux module soft-locked with the missing skills named. | Hard locks (there are none in B1). |

## Pilot 1: Passive and Active Reconnaissance

| Field | Value |
| --- | --- |
| Pathway and course | Ethical Hacking & Penetration Testing, course Reconnaissance & Enumeration |
| Module | Introduction to Reconnaissance (slug `introduction-to-reconnaissance`) |
| Lesson title and slug | Passive and Active Reconnaissance, `passive-and-active-reconnaissance` |
| Sequence | 1 within the module |
| Minutes | 20 (variants 15, 20, 25) |
| Teaches | `recon.passive-active` |
| Prerequisites | None uncovered. It is the first module of the first specialisation course. |
| Evidence mode | Knowledge (one multiple-choice block per variant) |

Intended content, at the level of outcomes:

1. Define reconnaissance and why testers do it first.
2. Passive versus active: what each touches, and what each can reveal about the tester to the target.
3. Give an example of each that is legal and safe.
4. Explain why **authorisation comes before any active step**.

Safety constraints (all must hold):

- Passive means public information the learner already can lawfully read.
- No instructions to probe a host, a network or a person who has not given authorisation. Any active example runs only against the learner's own sandbox or a target the lab environment provides (labs are outside B1).
- No personal-data collection about private individuals. Examples use organisations, fictional companies and the learner's own machine.

## Pilot 2: Navigating the Linux Shell

| Field | Value |
| --- | --- |
| Pathway and course | Security Foundations (and Ethical Hacking), course Cybersecurity Foundations |
| Module | Linux Fundamentals (slug `linux-fundamentals`) |
| Lesson title and slug | Navigating the Linux Shell, `navigating-the-linux-shell` |
| Sequence | 1 within the module |
| Minutes | 20 (variants 15, 20, 25) |
| Teaches | `linux.shell-navigation` |
| Derived prerequisites of the module | `computing.files-filesystems`, `computing.file-permissions`, `computing.processes` (from `04`) |
| Evidence mode | Practical in the skill definition; in B1 the lesson itself still has one multiple-choice block per variant, because there is no lab runner. The practical evidence arrives with labs. |

Intended outcomes: print the working directory, list files, change directory, create, copy, move and remove files, and read a relative and an absolute path.

Safety constraints:

- Only safe, reversible commands (`pwd`, `ls`, `cd`, `mkdir`, `touch`, `cp`, `mv`, `cat`). Removal is shown only on files the lesson itself created, in the learner's own sandbox directory.
- No recursive or forced removal examples, no commands that need administrator rights, no commands that change system files.
- Commands are shown for the learner's own machine or a provided sandbox, with a plain warning that commands act on real files.

## Shape (both lessons)

**Decision D13 (project owner):** three difficulty variants are the normal content-authoring convention, not a rigid technical rule. The existing structure (S) is the useful default: three variants (beginner 15 min, intermediate 20 min, advanced 25 min), each with two text blocks and one multiple-choice block. The two pilot lessons follow the default unless there is a pedagogical reason to differ, and any difference is noted in the lesson's review record.

What this means for the system:

- Exactly two text blocks and one multiple-choice block per variant is **never** a schema constraint, a seed-validator rule or a permanent invariant. No migration, model or validator in B1 may enforce it.
- The existing tests assert fixed counts today (S): `test_api_db.py` asserts 3 variants × 3 blocks per lesson, and `test_seeds_db.py` asserts totals. These are tests of the current seeded content, not of a rule. When B2 changes lesson content they are **reviewed**, and any change to a test is proposed to you and confirmed before it is made. No test is modified in S0.
- The expected totals in the B2 table below (lessons 8, variants 24, blocks 72) hold only if both pilots use the default shape. If a pilot uses a different arrangement, the expected counts change with it and the change is stated in the B2 proposal.

The existing seeded content is marked "DRAFT: awaiting the project owner's accuracy review" (S). **Existing draft lessons remain drafts until the project owner has reviewed them.** The pilots carry the same marking until the owner reviews them.

## Review responsibility

- The **project owner is the final approver** of lesson accuracy and of publication status. Nothing is called reviewed, and no draft marking is removed, without that approval.
- AI assistants, including ChatGPT, may assist with technical review, consistency checks and finding unsupported claims. Their review **alone does not constitute final approval**.
- The checklist below is retained as the review standard. Assistant checks help with items 1 to 6; item 7 is the owner's.

## Review checklist (before any lesson is called reviewed)

1. Every technical statement checked against a primary source or a command run in a disposable environment.
2. Commands and flags match the platform the lesson names (the learner's shell, not only macOS).
3. Safety constraints above hold; no example could harm a real third party if copied as written.
4. Every outcome maps to a skill in `03` and every multiple-choice question has one correct answer that does not depend on opinion.
5. Where multiple difficulty variants are provided, they teach the same skill at different depths; none introduces a new skill.
6. No copied text from books, courses or documentation beyond short, attributed quotation.
7. The project owner has read the lesson and has changed its status.

## What B2 must change in the repository

(Not done in S0.)

| Area | Change |
| --- | --- |
| `seed_lessons.LESSONS` | Optional `course_slug` on an entry. Existing entries stay as they are and default to `cybersecurity-foundations`. The Reconnaissance entry sets `reconnaissance-enumeration`. |
| `seed_common.find_module` | No change to the defaults. It already accepts `course_slug` (S). |
| Two new lessons | Default shape (D13): three variants each; per lesson 6 text blocks and 3 multiple-choice blocks (9 blocks), so 18 blocks in total. A different arrangement is allowed when pedagogically justified. |
| `tests/test_seeds_db.py` `EXPECTED_AFTER_SEEDING` | Reviewed when B2 changes content. With the default shape: lessons 6 to 8, variants 18 to 24, blocks 54 to 72. Paths, courses, modules, assessments, questions and options stay the same unless an assessment is added. |
| `tests/test_api_db.py` | Reviewed when B2 changes content. It asserts 6 lessons today (3 variants × 3 blocks each); with the default shape the count becomes 8. Edits to a test are proposed and confirmed with you before they are made. Not modified now. |
| Module checks | No new assessment for the pilots. A module check attaches to a module's last lesson, which would be premature for a one-lesson module. |

## Effort

Authoring and review time for the two pilots is within the 50 to 60 hour B2 estimate. That estimate is unvalidated until one lesson has been written and reviewed end to end (Q2 in `07`).

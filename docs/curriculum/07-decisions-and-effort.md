# Decisions, assumptions, open questions and effort

Status: draft for review. Part of the B1 curriculum specification (S0). Nothing here is implemented.

## 1. Decisions you made (message of 20 Dec 2026, 20:39 IST)

| ID | Decision | Consequence recorded in this specification |
| --- | --- | --- |
| D1 | Link the existing Cybersecurity Foundations course to the new foundation pathway. Do not re-home or duplicate it. | `02`: home FK kept, `learning_path_courses` placement, seed safety rules, before-and-after snapshot test. |
| D2 | The scored diagnostic is deferred to B3. B1 awards no XP and grants no proficiency through onboarding. | `05` section 5. Onboarding writes only profile and interest rows. |
| D3 | Bands: Not assessed, Emerging, Developing, Competent, Proficient. | Only "Not assessed" is shown in B1; nothing is persisted (`05` rule 3). |
| D4 | Threat Intelligence & Malware Analysis stays one pathway for April. | `01`, pathway 6; malware modules carry candidate hard prerequisites, not yet hard. |
| D5 | Lean B1, with a checkpoint at about 60 hours. | Section 5. |
| D11 | One introductory Reconnaissance lesson and one Linux Fundamentals lesson in B2, as content deliverables. | `06`. |
| D12 | The 40-skill taxonomy is accepted as the S0 starting point; definitions and keys may be refined before B3's first evidence. | `03` header and domain rows. |

## 1b. Decisions from your S0 review (message of 21 Dec 2026, 08:55 IST)

| ID | Decision | Where recorded |
| --- | --- | --- |
| S0-G (corrected) | Availability depends on pathway kind. `specialisation`: published lessons in `core` or `elective` courses. `foundation`: published lessons in `foundation` courses. Computed from published content, never stored. Acceptance tests A-01 to A-12 cover both kinds. | `01`, `02`, `05` |
| S0-I (clarified) | A skill with several teaching modules has available teaching content if at least one has published lessons; coverage needs any one completed. An uncovered prerequisite with no available teaching content is shown as not yet available, never recommended, never soft-locks and is never accepted as a hard prerequisite. Validator and test requirements P-01 to P-09. | `04`, `05` |
| D13 | Three difficulty variants are the normal authoring convention, not a rigid technical rule. Lesson content may use another number or arrangement of blocks when pedagogically justified. Two text blocks and one multiple-choice block per variant is never a schema constraint. Existing fixed-count tests are reviewed when B2 changes content; none is modified now. | `06` |
| Review responsibility | The project owner is the final approver of lesson accuracy and publication status. AI assistants, including ChatGPT, may assist with technical review, consistency checks and finding unsupported claims; their review alone is not final approval. The checklist is retained. Existing draft lessons remain drafts until reviewed. Resolves Q1. | `06` |
| Q3 (decided in part) | All stored `estimated_hours` values stay unchanged during S0 and S1. The roadmap calculates remaining time from published lesson minutes, using the selected variant where applicable, and never treats stored course-level or path-level estimates as authoritative learning time. Reconciling the stored values remains a separate decision before the catalogue implementation. | `01`, `02`, `05` |
| Q9 (accepted) | Controlled Security Testing is a B1 integration and practice module that introduces no new standalone skill. It may have explicit prerequisites without teaching a skill. Classification and skill mapping are revisited when its lab content is designed. | `03`, `04` |
| `net.packets-layers` | Stays provisional. It is not finalised until Networking lesson 1 has been read in full and its learning outcomes verified (Q12). | `03` |

## 2. Decisions made while writing S0 (for your review)

| ID | Decision | Reason | Alternative |
| --- | --- | --- | --- |
| S0-A | A skill may be taught in more than one module; it is covered when any one of them is completed. Used once: `web.http-basics` (Networking Fundamentals and Web Technology Fundamentals). | Avoids duplicating a skill to hide an overlap in the curriculum. | One teaching module per skill, which would force a duplicate skill. |
| S0-B | A module's prerequisites are derived: its skills' direct prerequisites plus explicit `requires` rows, minus what it teaches. Explicit rows only where a module teaches nothing (Controlled Security Testing). | One source of truth; prerequisites are explainable from skills. | Store module-to-module edges, which would drift from the skills. |
| S0-C | The 10 domains are stored as grouping rows with no parent and are never taught or required. Modules attach to leaf skills only. Total 50 rows. | Lets the interface group without making a domain assessable. | Domains as a plain text column on skills (no parent table). Simpler but no grouping row. |
| S0-D | The foundation pathway is titled "Security Foundations" (`security-foundations`). | The course is "Cybersecurity Foundations"; the same title for a path would confuse the roadmap and the catalogue. | Reuse the course title. |
| S0-E | `estimated_hours` is 0 for new rows with no content. The interface shows "Content in preparation", and the same rule applies to the stored 75 hours on Defensive Security. No existing value is edited. | The column is NOT NULL, default 0 (S); changing existing data is outside S0. | Make the column nullable (a migration with its own risk). |
| S0-F | All 21 existing modules are kind `core`. | Nothing seeded is optional or a challenge. | Mark Controlled Security Testing as a challenge once labs exist. |
| S0-G | Corrected in review (section 1b). Availability is by pathway kind: specialisation pathways count `core` and `elective` courses; foundation pathways count `foundation` courses. | A rule that ignored foundation-role courses everywhere would have made `security-foundations` permanently `coming_soon`. | Count all courses (a specialisation would then become available from shared foundation lessons). |
| S0-H | New enumerated columns use varchar plus CHECK, as `LearningPath.level` does. | Follows the existing convention (S). Resolves D9. | Native database enums. |
| S0-I | Clarified in review (section 1b). A prerequisite skill with no available teaching content (no teaching module has a published lesson) is shown as not yet available, never recommended, never soft-locks and is never accepted as a hard prerequisite. | Otherwise a learner is told to do something that cannot be done. Affects the edges into `sec.*`, `linux.*` and several `recon.*` skills. | Ignore the missing content, which produces dead-end recommendations. |

## 3. Assumptions

1. The six existing lessons are mapped to skills from their titles and from the parts of the lesson text read in S0. Networking lesson 1 was not read in full, so `net.packets-layers` is provisional until it is read in full and its outcomes verified.
2. Module `estimated_minutes` values and path `estimated_hours` are planning numbers and are left unchanged. Roadmap remaining time uses published lesson minutes.
3. Learner counts are small (a capstone demonstration). Nothing here is designed for scale beyond the existing indexes.
4. Course titles for pathways without content are working titles. They are not commitments.
5. No framework mappings are stored. NICE components were seen as version 2.0.0 on NIST pages, but competency-area names and the knowledge and skill identifiers were not verified, so they are not recorded.
6. The seeded content is marked draft awaiting the project owner's accuracy review. This specification does not treat it as reviewed; existing draft lessons remain drafts until the owner reviews them.

## 4. Unresolved questions (need your decision, in rough order of urgency)

Resolved in review and no longer listed here: D13, Q1, Q9 (section 1b). Q3 is decided in part.

| ID | Question | Needed by |
| --- | --- | --- |
| Q2 | Is 50 to 60 hours for B2 realistic? It is not validated until one lesson has been written and reviewed end to end. | After the first pilot |
| Q3 | Remaining part: how to reconcile the stored `estimated_hours` (80 for Ethical Hacking, 75 for Defensive), which does not match module minutes (1,710 minutes is 28.5 hours for Ethical Hacking). Values stay unchanged in S0 and S1; the roadmap does not rely on them. A separate decision before the catalogue implementation. | Before the catalogue implementation (S7) |
| Q4 | Is the Programming, Web and Data Foundations course in scope for any milestone, or only an outline? | Before S3 seeds |
| Q5 | If an existing lesson needs a correction, is a seed update (which seeds do not do today) or a one-off migration the route? | When the first correction appears |
| Q6 | Do you want any external framework mapping (NICE, other) after B3? It needs verified identifiers first. | After B3 |
| Q7 | Optional and challenge modules: no module uses them in B1. Add one example to exercise the interface, or leave them for fixtures only? | Before S3 |
| Q8 | Cloud pathway labs need real accounts or an emulator. Out of scope for B1, but it limits what that pathway can promise. | Before pathway content |
| Q10 | The B1 report's diagram says "14 tables"; the real total is 15 including `users`. Fix when the corrections are folded in. | At report revision |
| Q11 | Remaining time for a lesson with no selected variant yet: show a range (shortest to longest variant) or one stated default? Decided in S5 and recorded then. | Before S5 |
| Q12 | Read Networking lesson 1 in full, verify its learning outcomes and finalise, split or replace `net.packets-layers`. | Before S3 seeds (keys may still change until B3's first evidence, D12) |

## 5. Estimates

### The B1 plan (from the report and the addendum)

| Step | Scope | Hours |
| --- | --- | --- |
| S0 | This specification | 10 to 12 |
| S1 | Models and migration draft (stops for your approval) | 6 to 8 |
| S2 | Disposable-database migration test | 3 to 4 |
| S3 | Seeds for pathways, links, skills, module mapping | 9 to 11 |
| S4 | Profile and pathway-interest API | 6 to 8 |
| S5 | Roadmap and next-step API | 10 to 12 |
| S6 | Frontend data layer | 8 to 10 |
| S7 | Frontend screens | 10 to 12 |
| S8 | Verification and demonstration | 4 to 5 |

Full B1: 66 to 85 hours. Lean B1, which is what you chose: 53 to 70 hours, with a checkpoint at about 60 hours at which you can cut or continue. The core programme including B2 is about 278 to 336 hours.

### S0, estimate versus actual

| Item | Value |
| --- | --- |
| Estimate | 10 to 12 hours (8 to 10 from the report, plus 2 for the skill rework) |
| Start | 20:40 IST on 20 Dec 2026 |
| End | 06:05 IST on 21 Dec 2026 |
| Elapsed wall-clock | about 9 hours 25 minutes |

The elapsed figure is wall-clock between the first message of S0 and the last file written. It includes waiting for tool calls and several pauses, so it is not a measure of focused effort and should not be compared directly with an effort estimate.

## 6. What this specification did not do

- No model, migration, seed, API, frontend, dependency, configuration or container change.
- No database was opened. No test or build was run, because nothing executable changed.
- The skills and prerequisites files were generated from one validated data set; the checks that were run are listed at the end of `04`. That script is outside the repository and is not part of the specification.
- No commit, push or deployment.

# CyberRange curriculum specification (B1 / S0)

Status: **draft for review, revised once after the S0 review of 21 Dec 2026** (pathway availability by kind, unavailable prerequisites, D13, content-review responsibility, estimated hours, Controlled Security Testing; see `07` section 1b). Written in step S0 of Scope B1. Nothing described here is implemented. There are no model, migration, seed, API or frontend changes behind these documents.

This specification fixes what the curriculum is before any code is written: the pathways, how the existing Foundations course relates to them, the skill taxonomy, how modules map to skills, how learner progress and XP stay as they are, and the two B2 pilot lessons.

## Files

| File | What it holds |
| --- | --- |
| `01-pathways.md` | Seven specialisation pathways and the foundation pathway: scope, audience, outcome, working courses, April status, risks. |
| `02-foundations-and-courses.md` | The link-not-move decision (D1), the course-to-path model, placement rows, seed safety rules, availability rule, the seven join sites, the lesson gap. |
| `03-skills.md` | 10 domains, 40 leaf skills with definitions and evidence modes, the module-to-skill table for all 21 modules, question coverage. Generated. |
| `04-prerequisites.md` | 39 soft prerequisite edges with rationale, derived module prerequisites, rules, checks run, validator and test requirements P-01 to P-09. Generated. |
| `05-data-progress-xp.md` | Entity relationships, claimed versus covered versus demonstrated, derivations, start mode, reconciliation with progress and XP, invariants and tests. |
| `06-pilot-lessons.md` | The two B2 pilot lessons, placement, safety constraints, review checklist, B2 repository changes. |
| `07-decisions-and-effort.md` | Your decisions D1 to D5, D11, D12 and the review decisions (D13 and others); decisions S0-A to S0-I; assumptions; open questions; estimates. |

`03` and `04` were generated from one data set so they cannot disagree. If either needs changing, change the data and regenerate rather than editing the two tables by hand.

## Evidence labels

(S) read in the repository or checked while writing this specification. (I) an inference. (P) a proposal for you to accept or change.

## Fixed constraints this specification respects

- The Foundations course keeps its identity, and all course, module, lesson, assessment, progress and XP records are preserved.
- Existing seed commands that assume the Ethical Hacking pathway keep working. No duplicate course or association is introduced.
- The start-mode choice affects recommendation order only. It never marks a skill, module or lesson complete.
- Claimed, covered and demonstrated knowledge are separate.
- The 40 skills are a starting point, not a final taxonomy.
- The roadmap is deterministic. No generated recommendations.
- Every Scope A XP rule is unchanged.

## Not covered

Evidence scoring and bands (B3), labs, lesson content, external framework mappings, and any pathway content beyond outlines.

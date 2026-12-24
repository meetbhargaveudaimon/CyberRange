# S1 curriculum drafts: retained regression references

**Status: promoted in S2.2 and retained as regression references.** These files were written in B1 step S1 (21 Dec 2026) as reviewed drafts. In S2.2 (Stage 1) they were first promoted byte for byte into the live application and migration paths, and the migration has since been applied and verified on disposable databases (see `docs/curriculum/s2/01-s2-close-out-report.md`). This folder is **not** imported by the application and is **not** on Alembic's path, so `alembic upgrade head` never reads it.

The drafts are kept because `backend/tests/test_s1_draft_static.py` compares the live files with them byte for byte. The live files and these copies must stay identical unless a deliberate, reviewed change updates both together.

## Files

| Reference copy | Live file | Relationship |
| --- | --- | --- |
| `models/curriculum.py` | `app/models/curriculum.py` | New file in S2.2: 6 models. Byte-identical (includes the Stage 2 rationale correction). |
| `models/learning.py` | `app/models/learning.py` | Replaced the live file. Only adds lines against the S0 commit `426e9da` (+80/−0). Byte-identical. |
| `db/base.py` | `app/db/base.py` | Replaced the live file. Only adds lines against `426e9da` (+37/−0). Byte-identical. |
| `migrations_versions/05f4156b407b_add_curriculum_architecture.py` | `migrations/versions/05f4156b407b_add_curriculum_architecture.py` | Promoted in Stage 1, then corrected in Stage 2 (rationale CHECK). Revises `195d32f8125f`. Byte-identical. |

Design documents: `docs/curriculum/s1/`.

## History: plan, implementation, verification

- **Plan (S1).** Keep the drafts inert outside `app/` and `migrations/versions/`, so nothing could apply them by accident or fail the table-set smoke test before the migration existed. Promote only after approval.
- **Implementation (S2.2, Stage 1).** The four reference files (the three model files and the migration) were initially promoted byte for byte into the live paths, so at that moment each pair was identical to the reviewed S1 draft. The six table names were added to `EXPECTED_TABLES` in `tests/test_smoke.py` (the one existing test that had to change, approved first). The static tests were kept and converted rather than deleted. At the end of Stage 1 the migration and `curriculum.py` docstrings were made status-neutral, in the live files and these copies together.
- **Correction found during verification (S2.2, Stage 2).** The `skill_prerequisites.rationale` CHECK was tightened from a `btrim`-based form to `rationale ~ '\S'`. This changed `curriculum.py` and the migration only (`learning.py` and `base.py` were not affected). The corrected live files and these retained reference copies match byte for byte, so they now differ from the originally reviewed S1 drafts by this later correction. A test value in `test_curriculum_schema_db.py` was also corrected (`'maybe'` to `'weak'`).
- **Verification (S2.2, Stages 2 to 4, B8d, B15).** The migration was applied only to disposable databases on a separate local PostgreSQL 16.15 cluster. PostgreSQL 17, the version in `docker-compose.yml`, was not tested.

## What the checks do

`cd backend && uv run pytest tests/test_s1_draft_static.py` (44 tests, no database, no connection). They map the models in a temporary copy of `app/`, compile them to SQL text, render the migration to SQL text with Alembic's offline mode, and compare the two. They also assert that the live head is `05f4156b407b` on top of `195d32f8125f`, and that the live `curriculum.py`, `learning.py`, `base.py` and the migration equal these reference copies. The database tests are in `tests/test_curriculum_schema_db.py` and need a disposable `_test` database that passes the project's destructive-test safeguards.

## Changing a promoted file

Do not edit a promoted file on its own: the byte-identity tests fail by design. A migration that has been applied to a real or shared database is never edited; a schema change needs a new Alembic revision. (The rationale correction above was made while the migration existed only on disposable test databases, which were downgraded first.) For a reviewed change to a model file, update the live file and its copy here together, then run the static tests.

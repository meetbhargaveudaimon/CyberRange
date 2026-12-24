# S2.2 close-out report: curriculum schema promotion and migration verification

Status: **for review. Nothing is staged, committed or pushed.** First prepared 2026-12-24 (IST). Baseline `main` at `426e9da`, Alembic head before promotion `195d32f8125f`, promoted revision `05f4156b407b`.

Revision note (2026-12-24, documentation pass): temporary container paths and host details were removed; wording that addressed individual people was made neutral; and the frontend gates (B15), which were run after this report was first written, are now recorded (sections 1, 4.2, 5.1, 6 and 8). The technical evidence, checksums and limitations are otherwise unchanged.

## How to read this report

Every claim carries one label.

| Label | Meaning |
| --- | --- |
| **[V]** | Verified directly while preparing this report (read a file, ran a command, compared bytes). |
| **[R]** | Reported result: recorded in a log, snapshot or earlier report during S2.2. The record was read; the run was not repeated. |
| **[U]** | Unverified: not run, or an assumption or inference. Never evidence of anything. |

"Passed", "failed", "skipped" and "not run" are always counted separately. No check was edited to make it pass.

---

## 1. Stage-by-stage status

| Stage | What it covered | Outcome | Evidence |
| --- | --- | --- | --- |
| **S1** (design, closed earlier) | Drafts of models, migration and tests, plus docs `s1/01` to `s1/05`. Part A static tests, no database. | Closed and approved. 44 static tests passed at that time **[R]**. | `docs/curriculum/s1/`, `backend/drafts/s1_curriculum/` |
| **S2.2 Stage 0 and 1** (promotion) | Drafts promoted to live files. `EXPECTED_TABLES` gained six names. Three inertness tests became promoted-state tests (still 44). A vacuous additive-only test was replaced by a byte-identity test against the drafts. Docstrings made status-neutral. Doc line counts corrected (69 to 80, 36 to 37). Offline SQL rendering produced. | Accepted. The offline SQL is rendering only; it did not execute the migration **[R]**. | `s2-stage1-checkpoint.zip`, `-v2`, `-v3` |
| **Stage 2** (empty database `DB-E`: B2, B9 to B11, B13, B14) | Upgrade of an empty database, constraint and cascade tests, drift check, full backend suite. | First pass found **two genuine defects** (below). Corrected, `DB-E` downgraded and re-upgraded, B9 to B11, B13 and B14 re-run, all pass. Accepted. | `b9-b11.log` (failed run), `b9-b11-v2.log`, `b13-check-v2.log`, `b14-full-v2.log`, `s2-stage2-correction.zip` |
| **Stage 3** (scenario databases) | Five disposable databases restored from the verified B3 dump: `s2pmain`, `s2b7`, `s2b8a`, `s2b8b`, `s2b8c`. Strict verifier under two approved acceptance rules. | All five verified at `195d32f8125f`; pre-migration same-day snapshots preserved. Accepted. | `stage3/` logs and manifest |
| **Stage 4** (populated database tests: B4 to B8c, B12) | P-main upgrade, B5, B6, B12 round trip, B7 legacy order, B8a to B8c forced failures. | All pass. The first B7 attempt was **invalid** and is excluded; the redo passes. Accepted. | `s2-stage4-evidence.zip`, `-v2` |
| **B8d** | Positive Foundations self-check on a new database `cyberrange_s2b8d_test`. | Pass. Two script mistakes in the verification tooling were recorded and rerun (section 5.4). Accepted. | `s2-b8d-evidence.zip` |
| **B15** (frontend gates, run 2026-12-24 after this report was first written) | Vitest, `tsc -b`, oxlint and the production build. No database. | All four passed (section 4.2). Run on a byte-identical copy of the tracked frontend files with an existing dependency install, because the repository's `frontend/` has no `node_modules`. | `s2-b15-evidence.zip` |

The two defects found in the first Stage 2 pass **[R]** (`b9-b11.log`: 2 failed, 88 passed; `b14-full.log`: 2 failed, 734 passed):

1. `test_a_prerequisite_needs_a_non_blank_rationale[\t\n]`. The rationale CHECK used `btrim`, which strips only spaces, so a tab/newline-only rationale was accepted. The project owner approved Option A: tighten to `rationale ~ '\S'`, in the model and both migration copies, constraint name unchanged. Because the migration had been applied to disposable `DB-E` only, it was downgraded and re-upgraded there.
2. `test_a_prerequisite_strength_must_be_known`. The test used `'maybe'`; the column is `VARCHAR(4)`, so it failed on length before the CHECK. Changing the value to `'weak'` was confirmed by the project owner. This was a defect in the test, not the schema.

---

## 2. Migration verification

Migration file: `backend/migrations/versions/05f4156b407b_add_curriculum_architecture.py` (366 lines), down-revision `195d32f8125f`. **[V]**

### 2.1 Schema change

| Area | Change | Evidence |
| --- | --- | --- |
| New columns (3) | `learning_paths.kind` (CHECK `specialisation`/`foundation`), `modules.slug` (nullable, length 170, format CHECK, `UNIQUE (course_id, slug)`), `modules.kind` (CHECK `core`/`optional`/`challenge`) | **[V]** migration `add_column` calls and the post-upgrade schema dump; **[R]** applied on five databases |
| New tables (6) | `learning_path_courses`, `skills`, `skill_prerequisites`, `module_skills`, `learner_profiles`, `learner_path_interests` | **[R]** application tables 15 to 21 on every upgraded database |
| Unchanged | `courses.learning_path_id` (the home path). Enums are non-native varchar plus CHECK. | **[R]** B6 and the schema comparison |
| Schema size | Pre-upgrade dump 261 lines, post-upgrade 396 (+135) | **[R]** B8d and P-main schema files |

### 2.2 Constraints and indexes on the new tables (names taken from the post-upgrade schema dump) **[V]**

| Table | CHECK | Unique / PK / FK | Indexes besides those |
| --- | --- | --- | --- |
| `learning_path_courses` | `ck_learning_path_courses_order_positive`, `_role` | `uq_..._path_course`, `uq_..._path_order`, 2 FKs | `ix_learning_path_courses_course_id` |
| `skills` | `ck_skills_evidence_mode`, `_key_format`, `_kind`, `_kind_shape`, `_parent_not_self` | `uq_skills_key`, self FK `parent_id` | `ix_skills_parent_id` |
| `skill_prerequisites` | `ck_skill_prerequisites_no_self`, `_rationale`, `_strength` | `uq_skill_prerequisites_edge`, 2 FKs | `ix_..._requires_skill_id`, `uq_skill_prerequisites_pair` (reverse-edge guard) |
| `module_skills` | `ck_module_skills_relation` | `uq_module_skills_module_skill`, 2 FKs | `ix_module_skills_skill_relation` |
| `learner_profiles` | `ck_learner_profiles_diagnostic_status`, `_onboarding_status`, `_self_reported_object`, `_weekly_goal` | `uq_learner_profiles_user`, user FK | none |
| `learner_path_interests` | `ck_learner_path_interests_primary_following`, `_start_mode`, `_state` | `uq_learner_path_interests_user_path`, 2 FKs | `ix_..._path_id`, `uq_learner_path_interests_one_primary` |

Constraint behaviour was exercised on the empty database (B9 negative inserts, B10 acceptance inserts, B11 cascades): **90 passed, 0 failed** in `tests/test_curriculum_schema_db.py` **[R]** (`b9-b11-v2.log`).

### 2.3 Backfill behaviour

- One placement per existing course, `path_id` equal to the course's home path, `sequence_order` renumbered 1..n per path in the courses' own `(sequence_order, created_at, id)` order. **[R]**
- Role is `foundation` only for slug `cybersecurity-foundations`; every other course is `core`. **[R]**
- A DO-block self-check runs inside the same transaction and raises `curriculum backfill check failed: expected exactly one cybersecurity-foundations course in ethical-hacking with the foundation role, found N courses with that slug, N foundation placements, N misplaced`. **[V]** present in the migration; **[R]** raised with the exact counts below.
- The whole upgrade is one transaction; a failed self-check leaves schema and data untouched. **[R]** (B8a to B8c)

| Scenario | Database | Result **[R]** |
| --- | --- | --- |
| B8a, Foundations missing | `s2b8a` | Failed as designed: 0 courses, 0 foundation placements, 0 misplaced. Revision stayed `195d32f8125f`; schema byte-identical (261 lines); 15 tables and 48 responses identical to the baseline. |
| B8b, Foundations ambiguous | `s2b8b` | Failed as designed: 2, 2, 0. Same afterwards-state checks. |
| B8c, Foundations in the wrong path | `s2b8c` | Failed as designed: 1, 1, 1. Same afterwards-state checks. |
| B8d, Foundations exactly once in `ethical-hacking` | `s2b8d` | Succeeded; 5 placements: 1 `foundation` (order 1), 4 `core` (orders 2 to 5). |
| B7, legacy duplicate and gapped orders | `s2b7` (redo) | Legacy orders `[0,7,7,20,20]` (committed and verified through a second connection). Upgrade succeeded; orders 1..5 in the original relative order, the tie at 7 resolved by `created_at`; Foundations kept the `foundation` role. |

### 2.4 Downgrade and re-upgrade (B12, on P-main) **[R]**

- Before the downgrade, only 5 rebuildable placements existed, so nothing irreplaceable was lost (the safety conditions were checked first).
- After `alembic downgrade 195d32f8125f`, the schema was byte-identical to P-main's own pre-migration schema, and the preserved tables were identical to the baseline.
- After the second `alembic upgrade 05f4156b407b`, the schema was byte-identical to the first upgrade (396 lines). B5 and B6 held again. Placement row ids are regenerated; their content is identical.
- Also on `DB-E`: downgrade then re-upgrade after the rationale fix, with empty-state checks before and after; all new tables empty at the end.
- **Warning that stands (not new):** the downgrade permanently deletes learner profile and interest rows, and deletes skills, edges, module mappings, placements and the `kind`/`slug` values. It is safe only when those tables are empty or rebuildable from the S3 seed. **[V]** stated in `s1/02` and in the migration docstring.

### 2.5 Alembic drift check (B13) **[R]**

`alembic check` on `DB-E` at the new head: exit 0, "No new upgrade operations detected." (`b13-check-v2.log`)

---

## 3. Data preservation

Method **[R]**: an old-code snapshot of the 15 preserved tables (row count, SHA-256 of ordered ids, SHA-256 of row content on pinned columns) plus 48 API responses, taken on the same IST day before the upgrade, compared with a new-code snapshot after it. Same-day baselines are required because `progress/xp` returns `today_xp` and `goal_met`, which depend on the IST calendar day.

| Check | Result **[R]** |
| --- | --- |
| **B3 baseline** (captured 22 Dec) | 15 tables, 48 responses (44 × 200, 4 × 500). `b3.dump` SHA-256 `87807aa2...b7f3d5`. |
| **Stage 3 restores** | Five restores, each verified: revision `195d32f8125f`, 15 tables, counts and hashes equal to B3, 46 of 48 responses byte-exact; the two `progress/xp` responses differed only in `today_xp` and `goal_met` (approved exception). Six enum CHECKs deparse differently after restore; checked semantically equivalent by scalar probes (approved exception). |
| **B5, P-main** | 15 preserved tables identical; 48 of 48 responses byte-identical to the same-day old-code baseline (44 × 200, 4 × 500). `courses.learning_path_id` unchanged. |
| **B6, P-main** | All checks pass: placements equal courses; every `path_id` equals the home path; orders 1..n; exactly one foundation placement and it is `cybersecurity-foundations` in `ethical-hacking`; the other four `core`; `courses` rows identical to baseline; the five other new tables empty; `modules.slug` all NULL, `modules.kind` all `core`, `learning_paths.kind` all `specialisation`. |
| **B7** | Preservation PASS after the legacy-order upgrade; the schema is identical to P-main's. |
| **B8a to B8c** | After each forced failure: revision unchanged, schema byte-identical, 15 tables and 48 responses identical to the baseline taken after the scenario edit. |
| **B8d** | Baseline verified under the B3 rules. Pre-check: exactly one `cybersecurity-foundations` course, home path `ethical-hacking`, 4 other ordinary courses (all `ethical-hacking`). Post-upgrade: B6 pass, 15 preserved tables identical, 48 of 48 responses byte-identical, schema identical to P-main's (396 lines). |

Foundations self-check, all four outcomes: failure on 0, failure on 2, failure on 1 in the wrong path, success on exactly 1 in the right path. **[R]**

---

## 4. Test results

### 4.1 Exact commands **[R]** (recovered from the session record)

All database-backed runs went through an identity-proving wrapper script (a scratch tool, not part of the repository). It refuses to run unless the database name matches `^cyberrange_s2[a-z0-9]*_test$`, the server is the dedicated loopback-only PostgreSQL 16.15 cluster with the expected data directory, and no inherited `PG*`/`POSTGRES_*`/`DATABASE_URL` is present. It exports the credentials of a non-superuser application role itself. The project's own destructive-test safeguards still apply (name ends `_test`, local host, `CYBERRANGE_ALLOW_DESTRUCTIVE_TESTS=1`, `alembic_version` equal to the migration head).

```
# B9 to B11 (DB-E)
<db-wrapper> cyberrange_s2e_test --destructive -- python -m pytest -p no:cacheprovider -q tests/test_curriculum_schema_db.py
# B13
<db-wrapper> cyberrange_s2e_test -- python -m alembic check
# B14, last (DB-E), and the collection count
<db-wrapper> cyberrange_s2e_test --destructive -- python -m pytest -p no:cacheprovider -q -rfEs
<db-wrapper> cyberrange_s2e_test --destructive -- python -m pytest -p no:cacheprovider --collect-only -q
# static tests, no database (re-run for this report)
PYTHONDONTWRITEBYTECODE=1 POSTGRES_PASSWORD=test-only-placeholder JWT_SECRET_KEY=test-only-jwt-secret-not-for-real-use \
  python -m pytest -p no:cacheprovider -q tests/test_s1_draft_static.py \
  tests/test_safeguards.py::test_truncate_exists_only_in_the_guarded_procedure tests/test_smoke.py
# migrations on scenario databases (explicit targets, never "head")
python -m alembic upgrade 05f4156b407b      # and: alembic downgrade 195d32f8125f
# B15 frontend, run from the frontend directory of the copy (section 4.2)
npm test                      # vitest run
./node_modules/.bin/tsc -b
npm run lint                  # oxlint
npm run build                 # tsc -b && vite build
```

`python` is the backend virtual environment's interpreter, called directly because `uv` was not available in the session.

### 4.2 Counts

| Run | Passed | Failed | Skipped | Not run / note |
| --- | --- | --- | --- | --- |
| Static, no database (re-run **[V]** for this report): `test_s1_draft_static.py` + the TRUNCATE guard + `test_smoke.py` | **53** | 0 | 0 | 11.31 s |
| B9 to B11, first pass **[R]** | 88 | **2** | 0 | the two defects above |
| B9 to B11, after correction **[R]** | **90** | 0 | 0 | 8.37 s |
| B13 `alembic check` **[R]** | exit 0 | n/a | n/a | "No new upgrade operations detected." |
| B14 full suite, first pass **[R]** | 734 | **2** | 0 | same two defects |
| B14 full suite, after correction **[R]** | **736** | **0** | **0** | 4 warnings, 81.58 s; collection 736 tests, 0 deselected |
| B1 (the 602 existing tests alone on `DB-P`) | not separately evidenced | | | see section 6, item 6 |
| B15 Vitest (`npm test`), run 2026-12-24 **[V]** | **507** | 0 | **19** | 25 test files passed, 2 skipped; 6.00 s; exit 0; no warning or error lines. The 19 skipped tests were not investigated; the count equals the Scope A record. |
| B15 `tsc -b` **[V]** | exit 0 | n/a | n/a | no output |
| B15 oxlint (`npm run lint`) **[V]** | exit 0 | n/a | n/a | prints nothing when clean; `oxlint -f json` confirmed 98 files, 116 rules, 0 diagnostics |
| B15 build (`npm run build`) **[V]** | exit 0 | n/a | n/a | 2114 modules; `index-*.js` 401.34 kB (122.12 kB gzip), `index-*.css` 39.46 kB; 0 warnings |

**B15 environment.** The repository's `frontend/` has no `node_modules`, and installing packages was not possible in the session. The four gates therefore ran on a byte-identical copy of the 112 tracked frontend files (verified by `cmp` before and after) with a copy of an existing dependency install whose `package.json` and `package-lock.json` match the repository's and whose installed packages show no version mismatch against the lockfile (Vitest 5.1.2, TypeScript 7.0.2, Vite 8.3.5, oxlint 1.90.0; Node 22). This is not a fresh `npm ci` inside the repository.

**[U] inference:** 736 = 602 existing + 44 static + 90 database tests. The arithmetic fits, but the 736 was not broken down by file, so treat it as an inference, not a result.

### 4.3 Known warnings (4, all pre-existing, none from the new code) **[R]**

- `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.` (once)
- `StarletteDeprecationWarning: 'HTTP_422_UNPROCESSABLE_ENTITY' is deprecated. Use 'HTTP_422_UNPROCESSABLE_CONTENT' instead.`, raised at `progress.py:534`, reported against three tests in `test_progress_routes_db.py` and `test_xp_award_routes_db.py`.

### 4.4 The four pre-existing HTTP 500 responses **[R]**

`GET /assessments/attempts/{attempt_id}` returns HTTP 500 for all four seeded attempts, because `AssessmentResultResponse` requires an `xp` field that the endpoint does not supply. It is present in the B3 baseline, the old code and the new code, so every comparison records the same 4 × 500 (44 × 200 + 4 × 500 = 48). It is **recorded and not fixed**, by the project owner's decision. It is not caused by this migration. No code path touched by S2 changes it.

---

## 5. Evidence inventory

Evidence sits in two places outside the repository: an evidence working folder and a root-only artifact store, both in the working session's temporary storage. **[U] durability:** temporary storage can be cleared by a reset, so only the archives already delivered to the project owner are safe outside it.

### 5.1 Archives delivered **[V]** (SHA-256 recomputed for this report)

| Archive | Bytes | SHA-256 |
| --- | --- | --- |
| `s2-stage1-checkpoint.zip` | 23049 | `624f8062e87590ee0e83e274101f0ced7547063d7dd6a6ba830d98ceb78fc2e0` |
| `s2-stage1-checkpoint-v2.zip` | 46743 | `0722b99dc620eb62b8e01e0adae78767b073e7e0bcfe6460209711ff398b8bef` |
| `s2-stage1-checkpoint-v3.zip` | 52071 | `2f338e9a8dec5c97d6a6aba1d58f3cf3de8fb439eb07159ad185a527c62fd8e8` |
| `s2-stage2-correction.zip` | 62211 | `649614da5747459c8452d2a7704e0c4d9120f1df58f37f8afe647b2536a4da18` |
| `s2-stage4-evidence.zip` | 330862 | `0905a603fa41221d7aa85b3ee6eef6fa7610c02045bf23753de5065171321c9a` |
| `s2-stage4-evidence-v2.zip` | 405453 | `00ae114925e67770e61f4330ed44afb0495b09071dfc18eba5a302de060da6cf` |
| `s2-b8d-evidence.zip` | 105014 | `7e4a1d79a2a568cfe862f0364fc207757310b5b1fd23d586f23ef776bc4043c3` |
| `s2-b15-evidence.zip` | 72909525 | `3755c00887358319438df522851fd61a7cab24a9893f6c24002485dc35b40050` |

`s2-b15-evidence.zip` holds the complete frontend-gate working folder: the Vitest, `tsc`, oxlint and build logs, the byte-identical frontend copy with its `dist/` output, and the dependency copy. It has 9,368 regular files and 18 symlinks, each file checked against a manifest inside the archive (0 mismatches), and the seven earlier archives were confirmed unchanged afterwards. The size is mostly the dependency copy.

There is no separate Stage 3 archive; the Stage 3 verification logs and the pre-migration manifest are in the evidence working folder and the artifact store, and the Stage 3 results were reported at the time.

### 5.2 Artifact store (root-only, mode 700) **[V]**

| File | SHA-256 |
| --- | --- |
| `b3.dump` | `87807aa29c806a7e212fd5f5cbbcc257519bb4cf1398057c460656420eb7f3d5` |
| `snapshot-B3.json` | `c16ef0c13636f835f9023cdf6a79093080504d6ecc99246b08658b9c07f82798` |
| `fixtures-log.json` | `210081de361d0c5638f2ed74d2cd02c537997500b23d432b9ba6581ce7c97487` |

Also present: `pre-promotion/` with `pre-promotion.sha256`, `stage3-pre-migration/` (five same-day old-code snapshots, mode 400) with its manifest, and re-check snapshots. The manifest holds the pre-migration snapshot hashes (`s2pmain` `0f5c91f9...`, `s2b7` `927303a5...`, `s2b8a` `0daf1a53...`, `s2b8b` `8c0f5236...`, `s2b8c` `c33d0d93...`; full values are in the manifest and were not re-read for this report **[U]**).

### 5.3 Important logs (evidence working folder)

`b2-upgrade.log`, `b2-reupgrade.log`, `b9-b11-v2.log`, `b13-check-v2.log`, `b14-full-v2.log`, `b14-collect-v2.log`, `offline-upgrade.sql` (207 lines), `offline-downgrade.sql` (48 lines), `stage3/*.verify.log`, `stage4/` (P-main, B7 redo, B8a to B8c logs and schema files), `stage5/` (all B8d files and `b8d.SHA256SUMS`), and `b15/` (`vitest.log`, `tsc.log`, `oxlint.log`, `oxlint2.log`, `build.log`).

### 5.4 Excluded failed or invalid attempts (kept, labelled, not counted)

| Attempt | Why excluded |
| --- | --- |
| First Stage 2 B9 to B11 and B14 (`b9-b11.log`, `b14-full.log`) | Genuine defects (2 failed). Superseded by the corrected `-v2` runs. They are real findings, not noise. |
| **First B7** (`stage4/b7.*`) | **Invalid.** The legacy-order UPDATE sat in an implicit psycopg transaction and was rolled back, so the upgrade ran on unmodified orders (the output printed the original 1 to 5). It was caught and reported, the redo was approved, and the redo passed (`b7r.*`). Not counted. |
| B8d verifier `FAILED` line (`stage5/b8d.verify.log`) | The B8d copy of the verifier script looked for the schema file under `stage3/`. The enum-equivalence step crashed; every other step in that run passed. Rerun with the correct path: `b8d.equiv.log`, PASSED. |
| B8d first compare (`b8d.compare.NOCOLS-invocation.log`, `b8d.post-upgrade.NOCOLS-invocation.snapshot.json`) | The pinned-column argument was omitted, so the added columns made `learning_paths` and `modules` look changed. Redone correctly: `b8d.compare.log`, PASS. |
| B6 check script `.mappings()` error (Stage 4) | A bug in the check script (a psycopg cursor has no `.mappings()`); fixed with `dict_row`; the check passed on rerun. |
| Cluster stops | The dedicated PostgreSQL cluster stopped several times through environment pauses and was restarted with the standard command after confirming no live process, a dead PID and no listener. It was never re-initialised or recreated. |

---

## 6. Known limitations and residual risks

1. **PostgreSQL 16.15 versus 17.** All database evidence is from PostgreSQL 16.15 on a separate local cluster (loopback only, non-superuser application role, UTF8/C.UTF-8). The project's `docker-compose.yml` targets PostgreSQL 17. **[U]** There is no evidence on 17. Every construct used (`gen_random_uuid()`, regex CHECKs, `json_typeof`, `least()`/`greatest()` index, partial unique index, `DO` block) is standard in both, but that is an expectation, not a result. Mitigation: run B2 and B8d once on a 17 instance before any shared database is migrated.
2. **Whitespace edge cases in `skill_prerequisites.rationale`.** `rationale ~ '\S'` rejects empty, spaces, tabs, newlines, CRLF, vertical tab, form feed and (under C.UTF-8) the ideographic space. **[R]** It still **accepts** content made only of NBSP (U+00A0) or zero-width space (U+200B). **[R]** The database constraint is a floor; the S3 validator must catch those, and a test must be written for it. **[U]** behaviour under a non-C collation was not tested.
3. **Baseline API defect.** `GET /assessments/attempts/{id}` returns 500 (4.4). Not fixed; it will remain in every future comparison until separately authorised.
4. **Day-dependent response fields.** `today_xp` and `goal_met` change with the IST day, so any future comparison needs a same-day baseline. The two approved exclusions apply only to Stage 3's comparison with B3.
5. **Enum CHECK deparse difference** after dump and restore (six constraints). Accepted, semantically equivalent by probes **[R]**. It will reappear in any restore comparison.
6. **B1 is not separately evidenced.** The plan listed a standalone run of the 602 existing tests on the empty `DB-P`. No record of that run was found. The full-suite B14 on `DB-E` (736 passed) covers the same tests at the new head, but that is a different check. **[U]** whether B1 was run earlier and not recorded.
7. **B8 (generic stub failure)** was not run as a separate scenario. B8a to B8c exercise the same rollback path with real data conditions. **[U]** that a stub failure at another point in the migration would roll back identically (the transactional DDL assumption is confirmed by Alembic's log line "Will assume transactional DDL" and by B8a to B8c).
8. **Offline SQL** (`offline-upgrade.sql`) was rendered, not executed. **[R]** accepted as such.
9. **Not tested:** concurrent writes during upgrade, upgrade time on large tables, a failed upgrade partway through a very large `courses` table, the migration against any non-disposable database, and application behaviour with populated skills and profiles (no S3 seed exists, so every new table is empty outside tests).
10. **Frontend (B15).** Passed on 2026-12-24 (section 4.2), but on a copy with a copied dependency install, not a fresh `npm ci` in the repository. The 19 skipped Vitest tests were not investigated; the count matches the Scope A record.
11. **Downgrade is destructive** once skills, profiles or interests exist (2.4).
12. **Evidence durability:** see section 5.

---

## 7. Repository state **[V]** (checked when this report was first prepared, before this file existed)

- Branch `main`, `main...origin/main` (not ahead, not behind). HEAD `426e9da11ca3f6e22f281704b597d9d45a65431e` ("docs(curriculum): approve S0 learning architecture specification").
- **Staged: nothing.** **Committed since S0: nothing.** **Pushed: nothing.**
- Tracked modifications (3, 123 lines added, 0 removed): `backend/app/db/base.py` +37/−0, `backend/app/models/learning.py` +80/−0, `backend/tests/test_smoke.py` +6/−0.
- Untracked: `backend/app/models/curriculum.py`, `backend/migrations/versions/05f4156b407b_add_curriculum_architecture.py`, `backend/tests/test_curriculum_schema_db.py`, `backend/tests/test_s1_draft_static.py`, `backend/tests/s1_draft_probe.py`, `backend/drafts/`, `docs/curriculum/s1/`.
- Added by this report: `docs/curriculum/s2/01-s2-close-out-report.md` (untracked, not staged).
- The documentation pass of 2026-12-24 edited only `backend/drafts/s1_curriculum/README.md`, `docs/curriculum/s1/01` to `05` and this report. No application source, migration or test file changed. The only file under "backend/drafts/" that changed was its README; the four retained code/migration reference copies remained byte-identical to their live counterparts. The table below was unaffected.

Draft versus live identity (`cmp`, byte for byte) **[V]**: `curriculum.py`, `learning.py`, `base.py` and the migration are all identical to their draft copies in `backend/drafts/s1_curriculum/`.

| File | SHA-256 **[V]** |
| --- | --- |
| `app/models/curriculum.py` | `2cd6d0d23261a0e9c2bbdd5a0b9462417ffb4bf6f09b0120abbfd8ba4671456a` |
| `app/models/learning.py` | `2dbf9659cea4b2300f47777ecb9c58eef34a0bf9bbd2824730e0aa1c78bcfa01` |
| `app/db/base.py` | `521337301bad7b443f74a94266578445b828a17baa7a2531a3defc534b0b1575` |
| `migrations/versions/05f4156b407b_...py` | `80f55e1bea0e93f68fb983b9cfb058a2d634d0af8fc8ee2bb4cb5e3150112bff` |
| `tests/test_curriculum_schema_db.py` | `055f8d5bace3d42263a2a38f4e0952778c425762b14c2cbd44fd1f645095bee6` |
| `tests/test_s1_draft_static.py` | `f5e2835bde87e412ef4248cd53c29c299e0295a70fe8ad738ce7aa8a332d4311` |
| `tests/s1_draft_probe.py` | `f5c520ba7f984d513ec94a07464e30754b77af60871490e35052dfbf67baaad3` |
| `tests/test_smoke.py` | `31540ede4d985deee8e794e21857fb011a83078af26db5605c90a8db43cba056` |

The migration was applied only to disposable databases on the dedicated cluster. It has **not** been applied to the development database or any shared database. **[R]** Untouched throughout: the development database, `DB-P` during S2.2, and the earlier Phase 1 cluster (its directory fingerprint was unchanged at every check). No database was connected to while preparing this report. The last database states **[R]**: `DB-E` and `s2pmain`, `s2b7`, `s2b8d` at `05f4156b407b`; `s2b8a`, `s2b8b`, `s2b8c` at `195d32f8125f` (scenario edits remain in them); `DB-P` at `195d32f8125f`.

---

## 8. Recommended next-stage sequence

Each step ends with a stop and needs the project owner's explicit approval before the next. Estimates come from `07-decisions-and-effort.md`.

| # | Step | Depends on | Main risk | Approval gate |
| --- | --- | --- | --- | --- |
| 1 | **Review and accept this report.** Decide how to treat the open items in section 6 (B1 record, PostgreSQL 17, rationale whitespace). | none | none | Acceptance of S2.2 |
| 2 | **Frontend gates (B15).** **Done 2026-12-24** (section 4.2): all four passed. A fresh `npm ci` inside the repository was not possible in the session. | 1 | none remaining | Already authorised and run |
| 3 | **Optional: PostgreSQL 17 check.** Repeat B2 and B8d on a 17 instance (needs a separate, disposable one). | 1 | Needs a 17 server or Docker, which is not available in the session environment; may have to be done on the project owner's machine. | Approval of the environment |
| 4 | **Commit decision.** Choose what goes into the commits: the promotion (3 modified + 7 new paths), with or without `backend/drafts/` and the S1/S2 docs. Show the staged list and message first. | 1, 2 | `backend/drafts/` duplicates four files but the static tests read it, so it must be committed with them. The commit author identity must be arranged explicitly, as for S0. | Explicit approval to stage, then to commit |
| 5 | **Push decision.** | 4 | None beyond normal; verify the remote first. | Explicit approval to push |
| 6 | **Disposable resource cleanup.** Drop scenario databases, stop the dedicated cluster, archive the evidence somewhere durable. | 1 | Irreversible; the dump and artifacts would be lost if not copied. | Explicit approval; nothing is deleted before then |
| 7 | **Applying the migration to the development database.** Never done without a backup and an explicit target (`05f4156b407b`), after step 4 or at least step 1. Read the downgrade warning first. | 1, 4 | Data-affecting migration; the self-check stops the upgrade if Foundations is not exactly one course in `ethical-hacking`. | Explicit approval; "no additional migration without approval" stays in force |
| 8 | **S3: seeds for pathways, links, skills and module mapping (9 to 11 h).** Includes the validator (must catch NBSP and zero-width-space rationales), and settles Q4, Q7 and Q12. | 4 (committed schema), 7 if seeds are to run on the development database | The 40-skill taxonomy is free to change only until B3's first evidence row (D12). Seeds must be idempotent and must not duplicate courses. | Separate authorisation, with the open questions answered first |
| 9 | **S4 (6 to 8 h) and S5 (10 to 12 h):** profile and pathway-interest API, then roadmap and next-step API. | 8 | Q11 is open for S5. | Separate authorisation each |
| 10 | **Scope B2: two pilot lessons**, project owner as final approver of accuracy. | 8 | Q2: the 50 to 60 h estimate is unvalidated until one lesson is written end to end. | Separate authorisation |

The lean B1 checkpoint at about 60 hours stays as decided.

Not started, and not authorised: staging, committing, pushing, S3 or any later implementation stage, cleanup, PostgreSQL 17 testing, and any further migration.

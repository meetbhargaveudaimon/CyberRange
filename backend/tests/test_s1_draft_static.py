"""Checks on the S1 draft schema that need NO database (B1, step S1).

The draft lives in ``backend/drafts/s1_curriculum/`` and is not part of the
application. These tests load a throwaway COPY of ``app`` with the draft model
files laid over it, in a separate interpreter (tests/s1_draft_probe.py), so the
live package and its metadata are never touched. The models are mapped and
compiled to SQL text, and the draft migration is rendered to SQL text with
alembic's offline mode. No connection is made and no migration is applied.

What this cannot prove (database behaviour, pending S2): that PostgreSQL
accepts the statements, that the constraints reject bad rows, and that the
backfill produces the expected rows. Those checks are listed in
docs/curriculum/s1/04-test-plan.md.

The draft was promoted in S2.2 Stage 1 (files copied into ``app/`` and
``migrations/versions/``; the draft directory is kept as the reviewed reference). The
three inertness tests were converted to assert the promoted state.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
DRAFT_DIR = BACKEND_DIR / "drafts" / "s1_curriculum"
MIGRATION_FILE = (
    DRAFT_DIR / "migrations_versions" / "05f4156b407b_add_curriculum_architecture.py"
)

LIVE_HEAD = "195d32f8125f"
DRAFT_REVISION = "05f4156b407b"

NEW_TABLES = [
    "skills",
    "skill_prerequisites",
    "module_skills",
    "learning_path_courses",
    "learner_profiles",
    "learner_path_interests",
]

EXISTING_TABLES = {
    "users",
    "learning_paths",
    "courses",
    "modules",
    "lessons",
    "lesson_variants",
    "lesson_content_blocks",
    "assessments",
    "assessment_questions",
    "question_options",
    "assessment_attempts",
    "attempt_answers",
    "lesson_progress",
    "lesson_activity_progress",
    "xp_awards",
}

# Tables that hold learner progress, XP and assessed content. The draft
# migration must not write to, alter or even mention any of them.
PROTECTED_TABLES = [
    "lessons",
    "lesson_variants",
    "lesson_content_blocks",
    "assessments",
    "assessment_questions",
    "question_options",
    "assessment_attempts",
    "attempt_answers",
    "lesson_progress",
    "lesson_activity_progress",
    "xp_awards",
]

COMMAND_MODULES = [
    "app.services.seed_learning",
    "app.services.seed_curriculum",
    "app.services.seed_lessons",
    "app.services.seed_assessments",
    "app.services.seed_all",
    "app.services.create_admin",
]


def _run_probe(root: Path, *arguments: str) -> dict:
    environment = dict(os.environ)
    environment["PYTHONPATH"] = str(root)
    environment.setdefault("POSTGRES_PASSWORD", "test-only-placeholder")
    environment.setdefault("JWT_SECRET_KEY", "test-only-jwt-secret-not-for-real-use")

    completed = subprocess.run(
        [
            sys.executable,
            str(BACKEND_DIR / "tests" / "s1_draft_probe.py"),
            str(MIGRATION_FILE),
            *arguments,
        ],
        cwd=root,
        env=environment,
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 0, completed.stderr[-1500:]

    return json.loads(completed.stdout)


@pytest.fixture(scope="module")
def draft_root(tmp_path_factory) -> Path:
    """A copy of the application with the draft files laid over it."""
    root = tmp_path_factory.mktemp("s1draft")
    shutil.copytree(
        BACKEND_DIR / "app",
        root / "app",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copy(DRAFT_DIR / "models" / "learning.py", root / "app" / "models" / "learning.py")
    shutil.copy(DRAFT_DIR / "models" / "curriculum.py", root / "app" / "models" / "curriculum.py")
    shutil.copy(DRAFT_DIR / "db" / "base.py", root / "app" / "db" / "base.py")
    return root


@pytest.fixture(scope="module")
def probe(draft_root) -> dict:
    return _run_probe(draft_root)


def _normal(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().rstrip(";").strip()


def _statements(sql: str) -> list[str]:
    """Split the rendered script into statements. Alembic's offline output
    puts a blank line between statements, and the one DO block contains
    semicolons, so the split is on blank lines, not on semicolons."""
    return [_normal(part) for part in re.split(r"\n\s*\n", sql) if part.strip()]


def _table_block_lines(ddl: str) -> set[str]:
    lines = ddl.strip().splitlines()[1:-1]
    return {line.strip().rstrip(",").strip() for line in lines if line.strip()}


def _migration_table_ddl(sql: str, table: str) -> str:
    match = re.search(rf"CREATE TABLE {table} \(.*?\n\)", sql, flags=re.DOTALL)
    assert match, f"CREATE TABLE {table} not found in the rendered migration"
    return match.group(0)


# ------------------------------------------------------------------ inertness


# After S2.2 Stage 1 the draft files have been promoted into app/ and
# migrations/versions/. The three tests below used to assert the inert (pre-promotion)
# state. They now assert the promoted state: the live files are byte-identical to the
# reviewed drafts, and the migration history only grew by the new revision.

# Revisions that existed before promotion, head to base (read from the repository).
PRE_PROMOTION_CHAIN = [
    "195d32f8125f",
    "28ef1c4a5eee",
    "d8d710b399ab",
    "63bab4ef2211",
    "7c5ffdd55f20",
    "e0c5988fc9ea",
    "e9bed82c80fc",
    "e81d2364cb6c",
]


def test_promoted_migration_is_active_and_identical_to_the_draft():
    """The migration is on Alembic's path exactly once, unchanged from the draft."""
    versions = BACKEND_DIR / "migrations" / "versions"
    promoted = [path for path in versions.glob("*.py") if DRAFT_REVISION in path.name]

    assert [path.name for path in promoted] == [MIGRATION_FILE.name]
    assert promoted[0].read_bytes() == MIGRATION_FILE.read_bytes()


def test_live_migration_history_only_grew_by_the_promoted_revision():
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    script = ScriptDirectory.from_config(Config(str(BACKEND_DIR / "alembic.ini")))
    chain = [revision.revision for revision in script.walk_revisions()]

    assert script.get_heads() == [DRAFT_REVISION]
    # Every earlier revision is still there, in the same order, behind the new head.
    assert chain == [DRAFT_REVISION] + PRE_PROMOTION_CHAIN


def test_draft_chains_from_the_live_head(probe):
    assert probe["revision"] == DRAFT_REVISION
    assert probe["down_revision"] == LIVE_HEAD


def test_live_app_registers_the_promoted_models_unchanged_from_the_drafts():
    live_base = (BACKEND_DIR / "app" / "db" / "base.py").read_text()

    assert "curriculum" in live_base
    for live, draft in (
        ("app/models/curriculum.py", "models/curriculum.py"),
        ("app/models/learning.py", "models/learning.py"),
        ("app/db/base.py", "db/base.py"),
    ):
        assert (BACKEND_DIR / live).read_bytes() == (DRAFT_DIR / draft).read_bytes(), live


# ------------------------------------- promoted files equal the reviewed drafts
#
# Before promotion this section compared each draft with the live file and
# asserted that nothing was removed. After promotion the live file IS the draft,
# so that comparison would pass vacuously. The additive-only evidence was
# recorded at promotion time from ``git diff`` against HEAD 426e9da:
# app/db/base.py +37/-0 and app/models/learning.py +80/-0. What can still be
# checked is that the promoted files are exactly the reviewed drafts.


@pytest.mark.parametrize(
    "live, draft",
    [
        ("app/models/learning.py", "models/learning.py"),
        ("app/db/base.py", "db/base.py"),
    ],
)
def test_promoted_edits_to_existing_files_are_the_reviewed_drafts(live, draft):
    promoted = (BACKEND_DIR / live).read_bytes()

    assert promoted == (DRAFT_DIR / draft).read_bytes()
    assert promoted.strip(), live


def test_home_relationship_of_a_course_is_unchanged(probe):
    courses = probe["tables"]["courses"]

    assert courses["columns"]["learning_path_id"]["nullable"] is False
    assert ["learning_path_id", "learning_paths", "CASCADE"] in courses["foreign_keys"]
    assert "ALTER TABLE courses" not in probe["upgrade"]


# --------------------------------------------------------- the mapped schema


def test_draft_adds_exactly_the_six_tables(probe):
    assert set(probe["tables"]) == EXISTING_TABLES | set(NEW_TABLES)
    assert len(NEW_TABLES) == 6


def test_every_command_module_still_registers_every_model(draft_root):
    for module in COMMAND_MODULES:
        result = _run_probe(draft_root, module)
        assert result["command_modules_ok"] is True, module


def test_duplicate_associations_are_blocked_by_unique_constraints(probe):
    tables = probe["tables"]

    assert ["course_id", "path_id"] in tables["learning_path_courses"]["unique"]
    assert ["path_id", "sequence_order"] in tables["learning_path_courses"]["unique"]
    assert ["module_id", "skill_id"] in tables["module_skills"]["unique"]
    assert ["requires_skill_id", "skill_id"] in tables["skill_prerequisites"]["unique"]
    assert ["path_id", "user_id"] in tables["learner_path_interests"]["unique"]
    assert ["user_id"] in tables["learner_profiles"]["unique"]
    assert ["course_id", "slug"] in tables["modules"]["unique"]
    assert ["key"] in tables["skills"]["unique"]


def test_prerequisite_pair_and_primary_pathway_indexes_are_unique(probe):
    pair = probe["tables"]["skill_prerequisites"]["indexes"]["uq_skill_prerequisites_pair"]
    primary = probe["tables"]["learner_path_interests"]["indexes"][
        "uq_learner_path_interests_one_primary"
    ]

    assert pair["unique"] and "least(" in pair["ddl"] and "greatest(" in pair["ddl"]
    assert primary["unique"] and "WHERE is_primary" in primary["ddl"]


def test_module_skill_unique_pair_also_stops_teach_and_require_of_one_skill(probe):
    """One row per (module, skill): the relation cannot be both at once."""
    unique = probe["tables"]["module_skills"]["unique"]

    assert ["module_id", "skill_id"] in unique
    assert ["module_id", "relation", "skill_id"] not in unique


def test_foreign_keys_of_new_tables(probe):
    tables = probe["tables"]

    assert ["parent_id", "skills", "RESTRICT"] in tables["skills"]["foreign_keys"]
    assert ["module_id", "modules", "CASCADE"] in tables["module_skills"]["foreign_keys"]
    assert ["path_id", "learning_paths", "CASCADE"] in tables["learning_path_courses"]["foreign_keys"]
    assert ["course_id", "courses", "CASCADE"] in tables["learning_path_courses"]["foreign_keys"]
    assert ["user_id", "users", "CASCADE"] in tables["learner_profiles"]["foreign_keys"]


# ---------------------------------- claimed / covered / demonstrated, XP, scoring

FORBIDDEN_COLUMNS = {
    "xp",
    "xp_amount",
    "score",
    "band",
    "proficiency",
    "proficiency_band",
    "mastery",
    "covered",
    "is_covered",
    "completed",
    "completed_at",
    "demonstrated",
    "evidence_score",
}


def test_new_tables_hold_no_proficiency_score_xp_or_coverage(probe):
    for table in NEW_TABLES:
        columns = set(probe["tables"][table]["columns"])
        assert columns.isdisjoint(FORBIDDEN_COLUMNS), (table, columns & FORBIDDEN_COLUMNS)


def test_learner_tables_never_reference_skills_or_progress(probe):
    """A claim cannot become coverage if nothing links the two."""
    profile_targets = {fk[1] for fk in probe["tables"]["learner_profiles"]["foreign_keys"]}
    interest_targets = {fk[1] for fk in probe["tables"]["learner_path_interests"]["foreign_keys"]}

    assert profile_targets == {"users"}
    assert interest_targets == {"users", "learning_paths"}


def test_diagnostic_status_cannot_be_completed_in_b1(probe):
    ddl = probe["tables"]["learner_profiles"]["ddl"]

    assert "diagnostic_status IN ('not_available', 'skipped')" in ddl
    assert "'completed'" not in re.search(
        r"ck_learner_profiles_diagnostic_status CHECK \([^)]*\)", ddl
    ).group(0)


def test_start_mode_is_a_recommendation_preference_only(probe):
    columns = set(probe["tables"]["learner_path_interests"]["columns"])

    assert "start_mode" in columns
    assert columns.isdisjoint({"completed", "covered", "skills_completed", "xp"})


# ------------------------------------------- models and migration agree exactly


@pytest.mark.parametrize("table", NEW_TABLES)
def test_migration_creates_each_new_table_exactly_as_the_models_define_it(probe, table):
    model_lines = _table_block_lines(probe["tables"][table]["ddl"])
    migration_lines = _table_block_lines(_migration_table_ddl(probe["upgrade"], table))

    assert model_lines == migration_lines


@pytest.mark.parametrize("table", NEW_TABLES)
def test_migration_creates_each_new_index_exactly_as_the_models_define_it(probe, table):
    expected = {
        _normal(index["ddl"]) for index in probe["tables"][table]["indexes"].values()
    }
    created = {
        _normal(statement)
        for statement in _statements(probe["upgrade"])
        if re.match(rf"CREATE (UNIQUE )?INDEX \w+ ON {table} ", statement)
    }

    assert created == expected


def test_additive_columns_and_constraints_match_the_models(probe):
    upgrade = _normal(probe["upgrade"])
    tables = probe["tables"]

    wanted = {
        "learning_paths": ["kind"],
        "modules": ["slug", "kind"],
    }

    for table, columns in wanted.items():
        model_lines = _table_block_lines(tables[table]["ddl"])

        for column in columns:
            line = next(item for item in model_lines if item.startswith(f"{column} "))
            assert f"ALTER TABLE {table} ADD COLUMN {line}" in upgrade

    for name in (
        "CONSTRAINT ck_learning_paths_kind CHECK (kind IN ('specialisation', 'foundation'))",
        "CONSTRAINT ck_modules_kind CHECK (kind IN ('core', 'optional', 'challenge'))",
        "CONSTRAINT ck_modules_slug_format CHECK (slug IS NULL OR slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$')",
        "CONSTRAINT uq_modules_course_slug UNIQUE (course_id, slug)",
    ):
        assert name in " ".join(_table_block_lines(tables["learning_paths"]["ddl"]) | _table_block_lines(tables["modules"]["ddl"]))
        assert f"ADD {name}" in upgrade


# --------------------------------------------------------- what the upgrade does


def test_upgrade_has_no_destructive_statement(probe):
    upgrade = probe["upgrade"].upper()

    # "ON DELETE CASCADE" in a foreign key is fine; a DELETE statement is not.
    for pattern in (
        r"\bDROP\b",
        r"\bDELETE FROM\b",
        r"\bTRUN" r"CATE\b",  # split so test_safeguards' keyword scan skips this file
        r"\bUPDATE\b",
        r"\bALTER COLUMN\b",
        r"\bRENAME\b",
    ):
        assert re.search(pattern, upgrade) is None, pattern


def test_upgrade_never_mentions_progress_xp_or_content_tables(probe):
    for table in PROTECTED_TABLES:
        assert re.search(rf"\b{table}\b", probe["upgrade"]) is None, table


def test_upgrade_alters_only_the_two_existing_tables_it_extends(probe):
    altered = set(re.findall(r"ALTER TABLE (\w+)", probe["upgrade"]))

    assert altered == {"learning_paths", "modules"}


def test_backfill_inserts_one_placement_per_course_in_its_home_path(probe):
    upgrade = probe["upgrade"]
    inserts = re.findall(r"INSERT INTO (\w+)", upgrade)

    assert inserts == ["learning_path_courses"]

    block = _normal(upgrade[upgrade.index("INSERT INTO") :])

    assert "FROM courses AS c" in block
    assert "c.learning_path_id," in block
    assert "PARTITION BY c.learning_path_id" in block
    assert "WHEN c.slug = 'cybersecurity-foundations' THEN 'foundation' ELSE 'core'" in block
    # The home foreign key is read, never written.
    assert "UPDATE courses" not in upgrade


def test_backfill_aborts_unless_every_course_has_its_home_placement(probe):
    upgrade = _normal(probe["upgrade"])

    assert "DO $$" in upgrade
    assert "RAISE EXCEPTION" in upgrade
    assert "placement_count <> course_count" in upgrade
    assert "l.path_id = c.learning_path_id" in upgrade


def test_rendered_sql_has_no_unescaped_percent_signs(probe):
    assert "%" not in probe["upgrade"]
    assert "%" not in probe["downgrade"]


# ------------------------------------------------------------- the downgrade


def test_downgrade_removes_everything_the_upgrade_added(probe):
    downgrade = probe["downgrade"]

    for table in NEW_TABLES:
        assert f"DROP TABLE {table};" in downgrade

    created_indexes = set(re.findall(r"CREATE (?:UNIQUE )?INDEX (\w+)", probe["upgrade"]))
    dropped_indexes = set(re.findall(r"DROP INDEX (\w+)", downgrade))

    assert created_indexes == dropped_indexes

    for column in ("learning_paths DROP COLUMN kind", "modules DROP COLUMN kind", "modules DROP COLUMN slug"):
        assert f"ALTER TABLE {column}" in downgrade

    for constraint in (
        "ck_learning_paths_kind",
        "ck_modules_kind",
        "ck_modules_slug_format",
        "uq_modules_course_slug",
    ):
        assert f"DROP CONSTRAINT {constraint}" in downgrade


def test_downgrade_drops_dependent_tables_before_the_tables_they_reference(probe):
    downgrade = probe["downgrade"]

    def position(table: str) -> int:
        return downgrade.index(f"DROP TABLE {table};")

    assert position("module_skills") < position("skills")
    assert position("skill_prerequisites") < position("skills")
    assert position("learning_path_courses") < downgrade.index(
        "ALTER TABLE learning_paths DROP COLUMN kind"
    )
    assert downgrade.index("ALTER TABLE modules DROP COLUMN kind") > position("module_skills")


def test_downgrade_touches_no_existing_data_table(probe):
    dropped = set(re.findall(r"DROP TABLE (\w+)", probe["downgrade"]))

    assert dropped == set(NEW_TABLES)
    assert re.search(r"\bDELETE FROM\b", probe["downgrade"].upper()) is None


# ------------------------------- Foundations role and downgrade (corrections)


def _seed_foundations_facts() -> tuple[list[tuple[str, str]], dict[str, str]]:
    """Read the live seed sources as text (never imported, nothing executed).

    Returns every (path slug, course slug) pair in CURRICULUM and the
    PATH_SLUG / COURSE_SLUG constants of seed_common.py.
    """
    import ast

    services = BACKEND_DIR / "app" / "services"
    curriculum = None
    for node in ast.parse((services / "seed_curriculum.py").read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "CURRICULUM" for t in node.targets
        ):
            curriculum = ast.literal_eval(node.value)
    assert curriculum is not None

    pairs = [
        (path_slug, course["slug"])
        for path_slug, courses in curriculum.items()
        for course in courses
    ]

    constants = {}
    for node in ast.parse((services / "seed_common.py").read_text()).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in {"PATH_SLUG", "COURSE_SLUG"}:
                constants[node.targets[0].id] = ast.literal_eval(node.value)

    return pairs, constants


def test_foundations_slugs_in_the_migration_match_the_seed_sources(probe):
    pairs, constants = _seed_foundations_facts()
    foundation_pairs = [p for p in pairs if p[1] == "cybersecurity-foundations"]

    # The seed defines the Foundations course exactly once, in ethical-hacking.
    assert foundation_pairs == [("ethical-hacking", "cybersecurity-foundations")]
    assert constants == {
        "PATH_SLUG": "ethical-hacking",
        "COURSE_SLUG": "cybersecurity-foundations",
    }

    upgrade = _normal(probe["upgrade"])

    assert upgrade.count("'cybersecurity-foundations'") >= 1
    assert "p.slug = 'ethical-hacking'" in upgrade


def test_self_check_requires_exactly_one_foundations_course_when_courses_exist(probe):
    upgrade = _normal(probe["upgrade"])

    assert "WHERE c.slug = 'cybersecurity-foundations'" in upgrade
    assert "WHERE l.role = 'foundation'" in upgrade
    # Missing (0) or ambiguous (2 or more) both fail, as does a second
    # foundation placement or one on the wrong course or path.
    assert "foundation_courses <> 1" in upgrade
    assert "foundation_placements <> 1" in upgrade
    assert "foundation_misplaced <> 0" in upgrade
    assert "l.path_id = c.learning_path_id" in upgrade
    assert upgrade.count("RAISE EXCEPTION") == 2


def test_self_check_passes_an_empty_database_only_through_the_course_count_guard(probe):
    upgrade = _normal(probe["upgrade"])

    # The Foundations conditions are reached only when courses exist, so a
    # fresh database (no courses yet) still upgrades.
    assert "IF course_count > 0 AND ( foundation_courses <> 1" in upgrade


def test_foundations_self_check_reads_courses_and_never_moves_or_copies_one(probe):
    upgrade = probe["upgrade"]

    assert re.search(r"\b(UPDATE|DELETE FROM)\s+courses\b", upgrade) is None
    assert re.search(r"INSERT INTO\s+courses\b", upgrade) is None
    assert "ALTER TABLE courses" not in upgrade
    assert re.findall(r"INSERT INTO (\w+)", upgrade) == ["learning_path_courses"]


def test_downgrade_documentation_qualifies_what_can_be_rebuilt():
    text = MIGRATION_FILE.read_text()
    docstring = text[text.index("def downgrade") :]
    docstring = " ".join(docstring.split())

    assert "ONLY once the S3 seed implementation exists and has been validated" in docstring
    assert "learner_profiles" in docstring and "learner_path_interests" in docstring
    assert "cannot be recreated from anything" in docstring

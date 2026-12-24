"""The S1 curriculum schema, checked against a real migrated *_test database (B9 to B11).

Covers the six new tables and the three new columns added by revision 05f4156b407b:

* B9  every constraint rejects the bad row it exists to reject, and says WHICH
      constraint did (the error text must name it, so a different failure cannot
      make a test pass by accident),
* B10 valid rows are accepted, defaults apply, and the permitted shapes work,
* B11 delete behaviour: cascades remove only dependent rows; a domain with
      skills under it cannot be deleted.

These tests run only through the existing guarded fixtures: ``clean_db`` empties
the application tables before and after each test, and refuses unless the database
name ends in ``_test``, the host is local, the opt-in variable is set and the
database is at the project's migration head. Nothing here connects on its own.

Bad rows are inserted with plain SQL, not the ORM: the ORM would reject a bad
enum value before the database ever saw it, which is not what is under test.
"""

import uuid

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app.db.session import SessionLocal, engine
from app.models.learning import Course, LearningPath, Module
from app.models.user import User

pytestmark = pytest.mark.db

NEW_TABLES = {
    "skills",
    "skill_prerequisites",
    "module_skills",
    "learning_path_courses",
    "learner_profiles",
    "learner_path_interests",
}


# ------------------------------------------------------------------ helpers


def new_id() -> uuid.UUID:
    return uuid.uuid4()


def run(sql: str, **params) -> None:
    """Execute one statement in its own transaction (committed if it succeeds)."""
    with engine.begin() as connection:
        connection.execute(text(sql), params)


def scalar(sql: str, **params):
    with engine.connect() as connection:
        return connection.execute(text(sql), params).scalar()


def reject(constraints: str | tuple[str, ...], sql: str, **params) -> None:
    """The statement must fail with an integrity error that NAMES the constraint."""
    names = (constraints,) if isinstance(constraints, str) else constraints

    with pytest.raises(IntegrityError) as caught:
        run(sql, **params)

    message = str(caught.value.orig)
    assert any(name in message for name in names), (
        f"expected one of {names} in: {message}"
    )


def insert_skill(
    key: str,
    kind: str = "skill",
    parent=None,
    evidence_mode: str | None = "knowledge",
    skill_id=None,
):
    skill_id = skill_id or new_id()
    run(
        "INSERT INTO skills (id, key, name, description, kind, parent_id, evidence_mode)"
        " VALUES (:id, :key, :name, 'The learner can do the thing.', :kind, :parent, :ev)",
        id=skill_id,
        key=key,
        name=f"Name of {key}",
        kind=kind,
        parent=parent,
        ev=evidence_mode,
    )
    return skill_id


def insert_placement(path_id, course_id, order=1, role="core"):
    placement_id = new_id()
    run(
        "INSERT INTO learning_path_courses (id, path_id, course_id, sequence_order, role)"
        " VALUES (:id, :path, :course, :order, :role)",
        id=placement_id,
        path=path_id,
        course=course_id,
        order=order,
        role=role,
    )
    return placement_id


def insert_module_skill(module_id, skill_id, relation="teaches"):
    run(
        "INSERT INTO module_skills (id, module_id, skill_id, relation)"
        " VALUES (:id, :module, :skill, :relation)",
        id=new_id(),
        module=module_id,
        skill=skill_id,
        relation=relation,
    )


def insert_edge(skill_id, requires_id, strength="soft", rationale="Needed first."):
    run(
        "INSERT INTO skill_prerequisites"
        " (id, skill_id, requires_skill_id, strength, rationale)"
        " VALUES (:id, :skill, :requires, :strength, :rationale)",
        id=new_id(),
        skill=skill_id,
        requires=requires_id,
        strength=strength,
        rationale=rationale,
    )


def insert_interest(
    user_id, path_id, state="following", is_primary=False, start_mode="foundations_first"
):
    run(
        "INSERT INTO learner_path_interests"
        " (id, user_id, path_id, state, is_primary, start_mode)"
        " VALUES (:id, :user, :path, :state, :primary, :mode)",
        id=new_id(),
        user=user_id,
        path=path_id,
        state=state,
        primary=is_primary,
        mode=start_mode,
    )


def insert_profile(user_id, **columns):
    """Insert a profile with only ``columns`` set, so server defaults can be seen."""
    names = ["id", "user_id", *columns]
    marks = [":id", ":user_id", *(f":{name}" for name in columns)]
    run(
        f"INSERT INTO learner_profiles ({', '.join(names)}) VALUES ({', '.join(marks)})",
        id=new_id(),
        user_id=user_id,
        **columns,
    )


@pytest.fixture
def world(clean_db):
    """Valid base rows through the ORM: two paths, two courses, two modules, two users."""
    with SessionLocal() as db:
        path = LearningPath(title="Path One", slug="path-one", description="One")
        path2 = LearningPath(title="Path Two", slug="path-two", description="Two")
        db.add_all([path, path2])
        db.flush()

        course = Course(
            learning_path_id=path.id,
            title="Course One",
            slug="course-one",
            description="One",
            sequence_order=1,
            is_published=True,
        )
        course2 = Course(
            learning_path_id=path.id,
            title="Course Two",
            slug="course-two",
            description="Two",
            sequence_order=2,
            is_published=True,
        )
        db.add_all([course, course2])
        db.flush()

        module = Module(
            course_id=course.id,
            title="Module One",
            description="One",
            sequence_order=1,
            is_published=True,
        )
        module2 = Module(
            course_id=course.id,
            title="Module Two",
            description="Two",
            sequence_order=2,
            is_published=True,
        )
        db.add_all([module, module2])

        user = User(email="one@example.com", full_name="One", password_hash="not-a-hash")
        user2 = User(email="two@example.com", full_name="Two", password_hash="not-a-hash")
        db.add_all([user, user2])
        db.commit()

        ids = {
            "path": path.id,
            "path2": path2.id,
            "course": course.id,
            "course2": course2.id,
            "module": module.id,
            "module2": module2.id,
            "user": user.id,
            "user2": user2.id,
        }

    ids["domain"] = insert_skill("computing", kind="domain", evidence_mode=None)
    ids["skill"] = insert_skill("computing.shell", parent=ids["domain"])
    ids["skill2"] = insert_skill("computing.files", parent=ids["domain"])
    return ids


# ------------------------------------------------------- the schema exists


def test_database_has_the_six_new_tables_and_the_three_new_columns(clean_db):
    inspector = inspect(engine)

    assert NEW_TABLES <= set(inspector.get_table_names())
    assert "kind" in {c["name"] for c in inspector.get_columns("learning_paths")}
    module_columns = {c["name"] for c in inspector.get_columns("modules")}
    assert {"slug", "kind"} <= module_columns


def test_the_expression_and_partial_indexes_exist_with_the_expected_definitions(clean_db):
    with engine.connect() as connection:
        definitions = {
            row[0]: row[1]
            for row in connection.execute(
                text(
                    "SELECT indexname, indexdef FROM pg_indexes"
                    " WHERE schemaname = 'public' AND indexname IN"
                    " ('uq_skill_prerequisites_pair', 'uq_learner_path_interests_one_primary')"
                )
            )
        }

    pair = definitions["uq_skill_prerequisites_pair"]
    assert "UNIQUE" in pair and "LEAST(" in pair.upper() and "GREATEST(" in pair.upper()
    primary = definitions["uq_learner_path_interests_one_primary"]
    assert "UNIQUE" in primary and "WHERE is_primary" in primary


# ------------------------------------------------------------ B9: rejection


def test_a_course_cannot_be_placed_twice_in_one_path(world):
    insert_placement(world["path"], world["course"], order=1)

    reject(
        "uq_learning_path_courses_path_course",
        "INSERT INTO learning_path_courses (id, path_id, course_id, sequence_order, role)"
        " VALUES (:id, :path, :course, 2, 'core')",
        id=new_id(),
        path=world["path"],
        course=world["course"],
    )


def test_two_courses_cannot_share_an_order_in_one_path(world):
    insert_placement(world["path"], world["course"], order=1)

    reject(
        "uq_learning_path_courses_path_order",
        "INSERT INTO learning_path_courses (id, path_id, course_id, sequence_order, role)"
        " VALUES (:id, :path, :course, 1, 'core')",
        id=new_id(),
        path=world["path"],
        course=world["course2"],
    )


@pytest.mark.parametrize("order", [0, -1])
def test_a_placement_order_must_be_at_least_one(world, order):
    reject(
        "ck_learning_path_courses_order_positive",
        "INSERT INTO learning_path_courses (id, path_id, course_id, sequence_order, role)"
        " VALUES (:id, :path, :course, :order, 'core')",
        id=new_id(),
        path=world["path"],
        course=world["course"],
        order=order,
    )


def test_a_placement_role_must_be_a_known_role(world):
    reject(
        "ck_learning_path_courses_role",
        "INSERT INTO learning_path_courses (id, path_id, course_id, sequence_order, role)"
        " VALUES (:id, :path, :course, 1, 'bogus')",
        id=new_id(),
        path=world["path"],
        course=world["course"],
    )


def test_a_module_cannot_map_to_a_skill_twice(world):
    insert_module_skill(world["module"], world["skill"], "teaches")

    reject(
        "uq_module_skills_module_skill",
        "INSERT INTO module_skills (id, module_id, skill_id, relation)"
        " VALUES (:id, :module, :skill, 'teaches')",
        id=new_id(),
        module=world["module"],
        skill=world["skill"],
    )


def test_a_module_cannot_both_teach_and_require_one_skill(world):
    insert_module_skill(world["module"], world["skill"], "teaches")

    reject(
        "uq_module_skills_module_skill",
        "INSERT INTO module_skills (id, module_id, skill_id, relation)"
        " VALUES (:id, :module, :skill, 'requires')",
        id=new_id(),
        module=world["module"],
        skill=world["skill"],
    )


def test_a_module_skill_relation_must_be_known(world):
    reject(
        "ck_module_skills_relation",
        "INSERT INTO module_skills (id, module_id, skill_id, relation)"
        " VALUES (:id, :module, :skill, 'mentions')",
        id=new_id(),
        module=world["module"],
        skill=world["skill"],
    )


def test_a_skill_cannot_require_itself(world):
    reject(
        "ck_skill_prerequisites_no_self",
        "INSERT INTO skill_prerequisites"
        " (id, skill_id, requires_skill_id, strength, rationale)"
        " VALUES (:id, :skill, :skill, 'soft', 'Because.')",
        id=new_id(),
        skill=world["skill"],
    )


def test_a_prerequisite_edge_cannot_be_added_twice(world):
    insert_edge(world["skill"], world["skill2"])

    # The same edge breaks both the edge constraint and the pair index; either
    # message is the database refusing the duplicate.
    reject(
        ("uq_skill_prerequisites_edge", "uq_skill_prerequisites_pair"),
        "INSERT INTO skill_prerequisites"
        " (id, skill_id, requires_skill_id, strength, rationale)"
        " VALUES (:id, :skill, :requires, 'soft', 'Again.')",
        id=new_id(),
        skill=world["skill"],
        requires=world["skill2"],
    )


def test_a_two_skill_prerequisite_cycle_is_refused(world):
    insert_edge(world["skill"], world["skill2"])

    reject(
        "uq_skill_prerequisites_pair",
        "INSERT INTO skill_prerequisites"
        " (id, skill_id, requires_skill_id, strength, rationale)"
        " VALUES (:id, :requires, :skill, 'hard', 'Reverse.')",
        id=new_id(),
        skill=world["skill"],
        requires=world["skill2"],
    )


@pytest.mark.parametrize("rationale", ["", "   ", "\t\n"])
def test_a_prerequisite_needs_a_non_blank_rationale(world, rationale):
    reject(
        "ck_skill_prerequisites_rationale",
        "INSERT INTO skill_prerequisites"
        " (id, skill_id, requires_skill_id, strength, rationale)"
        " VALUES (:id, :skill, :requires, 'soft', :rationale)",
        id=new_id(),
        skill=world["skill"],
        requires=world["skill2"],
        rationale=rationale,
    )


def test_a_prerequisite_strength_must_be_known(world):
    reject(
        "ck_skill_prerequisites_strength",
        "INSERT INTO skill_prerequisites"
        " (id, skill_id, requires_skill_id, strength, rationale)"
        " VALUES (:id, :skill, :requires, 'weak', 'Because.')",
        id=new_id(),
        skill=world["skill"],
        requires=world["skill2"],
    )


def test_a_skill_key_must_be_unique(world):
    reject(
        "uq_skills_key",
        "INSERT INTO skills (id, key, name, description, kind, parent_id, evidence_mode)"
        " VALUES (:id, 'computing.shell', 'Dup', 'd', 'skill', :parent, 'knowledge')",
        id=new_id(),
        parent=world["domain"],
    )


@pytest.mark.parametrize(
    "key, kind",
    [
        ("Computing.Shell", "skill"),  # upper case
        ("computing shell", "skill"),  # space
        ("shell", "skill"),  # skill key without a domain prefix
        ("computing.Shell", "skill"),
        ("computing.", "skill"),
        ("computing.-shell", "skill"),
        ("computing.shell-", "skill"),
        ("computing.a.b", "skill"),  # two dots
        ("net.ip", "domain"),  # domain key with a dot
        ("Net", "domain"),
        ("net1", "domain"),
    ],
)
def test_a_skill_key_must_match_its_format(world, key, kind):
    parent = world["domain"] if kind == "skill" else None
    evidence = "knowledge" if kind == "skill" else None

    reject(
        "ck_skills_key_format",
        "INSERT INTO skills (id, key, name, description, kind, parent_id, evidence_mode)"
        " VALUES (:id, :key, 'n', 'd', :kind, :parent, :evidence)",
        id=new_id(),
        key=key,
        kind=kind,
        parent=parent,
        evidence=evidence,
    )


@pytest.mark.parametrize(
    "kind, has_parent, evidence",
    [
        ("domain", True, None),  # a domain must not have a parent
        ("domain", False, "knowledge"),  # a domain must not have an evidence mode
        ("skill", False, "knowledge"),  # a skill needs a parent
        ("skill", True, None),  # a skill needs an evidence mode
    ],
    ids=["domain-with-parent", "domain-with-mode", "skill-no-parent", "skill-no-mode"],
)
def test_a_skill_row_must_have_the_shape_of_its_kind(world, kind, has_parent, evidence):
    key = "newdomain" if kind == "domain" else "computing.newskill"

    reject(
        "ck_skills_kind_shape",
        "INSERT INTO skills (id, key, name, description, kind, parent_id, evidence_mode)"
        " VALUES (:id, :key, 'n', 'd', :kind, :parent, :evidence)",
        id=new_id(),
        key=key,
        kind=kind,
        parent=world["domain"] if has_parent else None,
        evidence=evidence,
    )


def test_a_skill_cannot_be_its_own_parent(world):
    own_id = new_id()

    reject(
        "ck_skills_parent_not_self",
        "INSERT INTO skills (id, key, name, description, kind, parent_id, evidence_mode)"
        " VALUES (:id, 'computing.loop', 'n', 'd', 'skill', :id, 'knowledge')",
        id=own_id,
    )


def test_skill_kind_and_evidence_mode_must_be_known(world):
    # An unknown kind also breaks the shape and key-format checks, and PostgreSQL
    # reports only one violated check, so any of the three names is the database
    # refusing it. The evidence-mode value below breaks only its own check.
    reject(
        ("ck_skills_kind", "ck_skills_kind_shape", "ck_skills_key_format"),
        "INSERT INTO skills (id, key, name, description, kind, parent_id, evidence_mode)"
        " VALUES (:id, 'computing.odd', 'n', 'd', 'topic', :parent, 'knowledge')",
        id=new_id(),
        parent=world["domain"],
    )
    reject(
        "ck_skills_evidence_mode",
        "INSERT INTO skills (id, key, name, description, kind, parent_id, evidence_mode)"
        " VALUES (:id, 'computing.odd', 'n', 'd', 'skill', :parent, 'vibes')",
        id=new_id(),
        parent=world["domain"],
    )


def test_a_learner_has_at_most_one_profile(world):
    insert_profile(world["user"])

    reject(
        "uq_learner_profiles_user",
        "INSERT INTO learner_profiles (id, user_id) VALUES (:id, :user)",
        id=new_id(),
        user=world["user"],
    )


def test_a_diagnostic_cannot_be_recorded_as_completed_in_b1(world):
    reject(
        "ck_learner_profiles_diagnostic_status",
        "INSERT INTO learner_profiles (id, user_id, diagnostic_status)"
        " VALUES (:id, :user, 'completed')",
        id=new_id(),
        user=world["user"],
    )


def test_onboarding_status_must_be_known(world):
    reject(
        "ck_learner_profiles_onboarding_status",
        "INSERT INTO learner_profiles (id, user_id, onboarding_status)"
        " VALUES (:id, :user, 'bogus')",
        id=new_id(),
        user=world["user"],
    )


@pytest.mark.parametrize("minutes", [0, -5, 10081, 100000])
def test_weekly_goal_must_be_between_one_minute_and_one_week(world, minutes):
    reject(
        "ck_learner_profiles_weekly_goal",
        "INSERT INTO learner_profiles (id, user_id, weekly_goal_minutes)"
        " VALUES (:id, :user, :minutes)",
        id=new_id(),
        user=world["user"],
        minutes=minutes,
    )


@pytest.mark.parametrize("value", ["[]", "[1, 2]", '"text"', "7", "true"])
def test_self_reported_must_be_a_json_object(world, value):
    reject(
        "ck_learner_profiles_self_reported_object",
        "INSERT INTO learner_profiles (id, user_id, self_reported)"
        " VALUES (:id, :user, CAST(:value AS json))",
        id=new_id(),
        user=world["user"],
        value=value,
    )


def test_a_learner_has_one_interest_row_per_path(world):
    insert_interest(world["user"], world["path"])

    reject(
        "uq_learner_path_interests_user_path",
        "INSERT INTO learner_path_interests"
        " (id, user_id, path_id, state, is_primary, start_mode)"
        " VALUES (:id, :user, :path, 'exploring', false, 'foundations_first')",
        id=new_id(),
        user=world["user"],
        path=world["path"],
    )


def test_a_learner_has_at_most_one_primary_pathway(world):
    insert_interest(world["user"], world["path"], is_primary=True)

    reject(
        "uq_learner_path_interests_one_primary",
        "INSERT INTO learner_path_interests"
        " (id, user_id, path_id, state, is_primary, start_mode)"
        " VALUES (:id, :user, :path, 'following', true, 'foundations_first')",
        id=new_id(),
        user=world["user"],
        path=world["path2"],
    )


@pytest.mark.parametrize("state", ["exploring", "archived"])
def test_a_primary_pathway_must_be_followed(world, state):
    reject(
        "ck_learner_path_interests_primary_following",
        "INSERT INTO learner_path_interests"
        " (id, user_id, path_id, state, is_primary, start_mode)"
        " VALUES (:id, :user, :path, :state, true, 'foundations_first')",
        id=new_id(),
        user=world["user"],
        path=world["path"],
        state=state,
    )


def test_interest_state_and_start_mode_must_be_known(world):
    reject(
        "ck_learner_path_interests_state",
        "INSERT INTO learner_path_interests"
        " (id, user_id, path_id, state, is_primary, start_mode)"
        " VALUES (:id, :user, :path, 'dreaming', false, 'foundations_first')",
        id=new_id(),
        user=world["user"],
        path=world["path"],
    )
    reject(
        "ck_learner_path_interests_start_mode",
        "INSERT INTO learner_path_interests"
        " (id, user_id, path_id, state, is_primary, start_mode)"
        " VALUES (:id, :user, :path, 'following', false, 'whenever')",
        id=new_id(),
        user=world["user"],
        path=world["path"],
    )


def test_path_and_module_kinds_must_be_known(world):
    reject(
        "ck_learning_paths_kind",
        "UPDATE learning_paths SET kind = 'bogus' WHERE id = :id",
        id=world["path"],
    )
    reject(
        "ck_modules_kind",
        "UPDATE modules SET kind = 'bogus' WHERE id = :id",
        id=world["module"],
    )


@pytest.mark.parametrize("slug", ["Bad Slug", "UPPER", "-lead", "trail-", "a--b", "a_b", ""])
def test_a_module_slug_must_match_its_format(world, slug):
    reject(
        "ck_modules_slug_format",
        "UPDATE modules SET slug = :slug WHERE id = :id",
        id=world["module"],
        slug=slug,
    )


def test_a_module_slug_is_unique_within_its_course(world):
    run("UPDATE modules SET slug = 'shell' WHERE id = :id", id=world["module"])

    reject(
        "uq_modules_course_slug",
        "UPDATE modules SET slug = 'shell' WHERE id = :id",
        id=world["module2"],
    )


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO learning_path_courses (id, path_id, course_id, sequence_order, role)"
        " VALUES (:id, :missing, :course, 1, 'core')",
        "INSERT INTO learning_path_courses (id, path_id, course_id, sequence_order, role)"
        " VALUES (:id, :path, :missing, 1, 'core')",
        "INSERT INTO module_skills (id, module_id, skill_id, relation)"
        " VALUES (:id, :missing, :skill, 'teaches')",
        "INSERT INTO module_skills (id, module_id, skill_id, relation)"
        " VALUES (:id, :module, :missing, 'teaches')",
        "INSERT INTO learner_profiles (id, user_id) VALUES (:id, :missing)",
        "INSERT INTO learner_path_interests (id, user_id, path_id, state, is_primary, start_mode)"
        " VALUES (:id, :user, :missing, 'following', false, 'foundations_first')",
    ],
    ids=[
        "placement-path",
        "placement-course",
        "mapping-module",
        "mapping-skill",
        "profile-user",
        "interest-path",
    ],
)
def test_references_to_missing_rows_are_refused(world, sql):
    reject(
        "violates foreign key constraint",
        sql,
        id=new_id(),
        missing=new_id(),
        path=world["path"],
        course=world["course"],
        module=world["module"],
        skill=world["skill"],
        user=world["user"],
    )


# ------------------------------------------------------------- B10: acceptance


def test_new_columns_take_their_defaults_on_existing_table_rows(world):
    assert scalar("SELECT kind FROM learning_paths WHERE id = :id", id=world["path"]) == (
        "specialisation"
    )
    assert scalar("SELECT kind FROM modules WHERE id = :id", id=world["module"]) == "core"
    assert scalar("SELECT slug FROM modules WHERE id = :id", id=world["module"]) is None


def test_valid_values_of_the_new_columns_are_accepted(world):
    run("UPDATE learning_paths SET kind = 'foundation' WHERE id = :id", id=world["path"])
    run(
        "UPDATE modules SET kind = 'challenge', slug = 'shell-basics' WHERE id = :id",
        id=world["module"],
    )

    assert scalar("SELECT kind FROM learning_paths WHERE id = :id", id=world["path"]) == (
        "foundation"
    )
    assert scalar("SELECT slug FROM modules WHERE id = :id", id=world["module"]) == (
        "shell-basics"
    )


def test_modules_without_a_slug_never_collide(world):
    assert scalar("SELECT count(*) FROM modules WHERE slug IS NULL") == 2


def test_the_same_slug_may_exist_in_different_courses(world):
    with SessionLocal() as db:
        other = Module(
            course_id=world["course2"],
            title="Other",
            description="x",
            sequence_order=1,
            is_published=True,
        )
        db.add(other)
        db.commit()
        other_id = other.id

    run("UPDATE modules SET slug = 'shell' WHERE id = :id", id=world["module"])
    run("UPDATE modules SET slug = 'shell' WHERE id = :id", id=other_id)

    assert scalar("SELECT count(*) FROM modules WHERE slug = 'shell'") == 2


def test_one_course_can_be_placed_in_two_paths_and_keeps_its_home(world):
    insert_placement(world["path"], world["course"], order=1, role="foundation")
    insert_placement(world["path2"], world["course"], order=1, role="elective")

    assert scalar("SELECT count(*) FROM learning_path_courses") == 2
    assert (
        scalar("SELECT learning_path_id FROM courses WHERE id = :id", id=world["course"])
        == world["path"]
    )


def test_a_skill_can_be_taught_in_two_modules_and_required_by_a_third(world):
    insert_module_skill(world["module"], world["skill"], "teaches")
    insert_module_skill(world["module2"], world["skill"], "teaches")

    assert scalar(
        "SELECT count(*) FROM module_skills WHERE skill_id = :id AND relation = 'teaches'",
        id=world["skill"],
    ) == 2


def test_a_module_can_teach_one_skill_and_require_another(world):
    insert_module_skill(world["module"], world["skill"], "teaches")
    insert_module_skill(world["module"], world["skill2"], "requires")

    assert scalar("SELECT count(*) FROM module_skills") == 2


def test_prerequisite_edges_in_one_direction_are_accepted(world):
    insert_edge(world["skill"], world["skill2"], strength="hard", rationale="Needs files.")

    assert scalar("SELECT strength FROM skill_prerequisites") == "hard"


def test_a_profile_takes_its_defaults(world):
    insert_profile(world["user"])

    with engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT onboarding_status, diagnostic_status, self_reported::text,"
                " onboarding_version, weekly_goal_minutes FROM learner_profiles"
            )
        ).one()
    assert row[0] == "not_started"
    assert row[1] == "not_available"
    assert row[2].replace(" ", "") == "{}"
    assert row[3] is None and row[4] is None


@pytest.mark.parametrize("minutes", [1, 10080])
def test_the_weekly_goal_bounds_themselves_are_accepted(world, minutes):
    insert_profile(world["user"], weekly_goal_minutes=minutes)

    assert scalar("SELECT weekly_goal_minutes FROM learner_profiles") == minutes


@pytest.mark.parametrize("status", ["not_available", "skipped"])
def test_the_two_diagnostic_states_of_b1_are_accepted(world, status):
    insert_profile(world["user"], diagnostic_status=status)

    assert scalar("SELECT diagnostic_status FROM learner_profiles") == status


def test_one_primary_plus_other_interests_is_accepted(world):
    insert_interest(world["user"], world["path"], state="following", is_primary=True)
    insert_interest(world["user"], world["path2"], state="exploring")

    assert scalar("SELECT count(*) FROM learner_path_interests WHERE is_primary") == 1


def test_different_learners_may_each_have_a_primary_on_the_same_path(world):
    insert_interest(world["user"], world["path"], is_primary=True)
    insert_interest(world["user2"], world["path"], is_primary=True)

    assert scalar("SELECT count(*) FROM learner_path_interests WHERE is_primary") == 2


def test_a_primary_can_move_when_the_old_one_is_cleared_first(world):
    insert_interest(world["user"], world["path"], is_primary=True)
    insert_interest(world["user"], world["path2"], state="following")

    with engine.begin() as connection:
        connection.execute(
            text("UPDATE learner_path_interests SET is_primary = false WHERE path_id = :p"),
            {"p": world["path"]},
        )
        connection.execute(
            text("UPDATE learner_path_interests SET is_primary = true WHERE path_id = :p"),
            {"p": world["path2"]},
        )

    assert scalar(
        "SELECT path_id FROM learner_path_interests WHERE is_primary"
    ) == world["path2"]


# ------------------------------------------------------------- B11: deletes


def test_deleting_a_course_removes_its_placements_and_its_modules_mappings(world):
    insert_placement(world["path"], world["course"], order=1)
    insert_module_skill(world["module"], world["skill"])

    run("DELETE FROM courses WHERE id = :id", id=world["course"])

    assert scalar("SELECT count(*) FROM learning_path_courses") == 0
    assert scalar("SELECT count(*) FROM modules WHERE id = :id", id=world["module"]) == 0
    assert scalar("SELECT count(*) FROM module_skills") == 0
    # The skills themselves are not owned by a course.
    assert scalar("SELECT count(*) FROM skills") == 3


def test_deleting_a_path_removes_its_placements_and_interests_only(world):
    insert_placement(world["path2"], world["course"], order=1, role="elective")
    insert_interest(world["user"], world["path2"])

    run("DELETE FROM learning_paths WHERE id = :id", id=world["path2"])

    assert scalar("SELECT count(*) FROM learning_path_courses") == 0
    assert scalar("SELECT count(*) FROM learner_path_interests") == 0
    # The course keeps its home path (a different path) and still exists.
    assert scalar("SELECT count(*) FROM courses WHERE id = :id", id=world["course"]) == 1


def test_deleting_a_module_removes_its_skill_mappings_only(world):
    insert_module_skill(world["module"], world["skill"])
    insert_module_skill(world["module2"], world["skill"])

    run("DELETE FROM modules WHERE id = :id", id=world["module"])

    assert scalar("SELECT count(*) FROM module_skills") == 1
    assert scalar("SELECT count(*) FROM skills") == 3


def test_deleting_a_skill_removes_its_edges_and_mappings(world):
    insert_edge(world["skill"], world["skill2"])
    insert_module_skill(world["module"], world["skill"])

    run("DELETE FROM skills WHERE id = :id", id=world["skill"])

    assert scalar("SELECT count(*) FROM skill_prerequisites") == 0
    assert scalar("SELECT count(*) FROM module_skills") == 0
    assert scalar("SELECT count(*) FROM skills") == 2


def test_a_domain_with_skills_under_it_cannot_be_deleted(world):
    reject(
        'violates foreign key constraint "skills_parent_id_fkey"',
        "DELETE FROM skills WHERE id = :id",
        id=world["domain"],
    )

    assert scalar("SELECT count(*) FROM skills") == 3


def test_a_domain_can_be_deleted_once_it_has_no_skills(world):
    run("DELETE FROM skills WHERE parent_id = :id", id=world["domain"])
    run("DELETE FROM skills WHERE id = :id", id=world["domain"])

    assert scalar("SELECT count(*) FROM skills") == 0


def test_deleting_a_user_removes_the_profile_and_interests_only(world):
    insert_profile(world["user"])
    insert_interest(world["user"], world["path"])

    run("DELETE FROM users WHERE id = :id", id=world["user"])

    assert scalar("SELECT count(*) FROM learner_profiles") == 0
    assert scalar("SELECT count(*) FROM learner_path_interests") == 0
    assert scalar("SELECT count(*) FROM users") == 1
    assert scalar("SELECT count(*) FROM learning_paths") == 2

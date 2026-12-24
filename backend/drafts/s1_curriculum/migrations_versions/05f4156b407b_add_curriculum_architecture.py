"""add curriculum architecture

Revision ID: 05f4156b407b
Revises: 195d32f8125f
Create Date: 2026-12-21 12:00:00.000000

Written and reviewed in B1 step S1 as a draft. This file in migrations/versions/
is the promoted copy, byte-identical to the reviewed draft in
backend/drafts/s1_curriculum/migrations_versions/, which is kept as the
reference copy. It is applied to a database only when the project owner
explicitly approves that step. Reviewed by hand against
backend/app/models/ and backend/drafts/s1_curriculum/models/ (the tests in
tests/test_s1_draft_static.py compare the copies).

What it does, in order:

1. learning_paths gains ``kind``; modules gain ``slug`` and ``kind``. All three
   are additive. Existing rows get kind = 'specialisation' / 'core' and a NULL
   slug. No existing value is changed and no row is added or removed.
2. Creates six tables: skills, skill_prerequisites, module_skills,
   learning_path_courses, learner_profiles, learner_path_interests.
3. Backfills learning_path_courses with ONE row per existing course, in the
   course's own home path. courses.learning_path_id is not touched, so no
   course is moved or duplicated.
4. Fails (and rolls everything back) if the backfill does not produce exactly
   one matching placement per course, or, when any course exists, unless
   exactly one course has the slug 'cybersecurity-foundations', its home path
   is 'ethical-hacking' (as in seed_curriculum.py) and it is the only course
   given the 'foundation' role. A database with no courses passes.

Nothing here touches lessons, lesson_variants, lesson_content_blocks,
assessments, assessment_attempts, attempt_answers, lesson_progress,
lesson_activity_progress or xp_awards.

Needs PostgreSQL 13 or newer (gen_random_uuid() without an extension). The
project runs PostgreSQL 17. PostgreSQL runs the whole upgrade in one
transaction, so any failure leaves the database as it was.

The backfill is plain SQL (INSERT ... SELECT), so the whole migration can be
rendered with ``alembic upgrade 195d32f8125f:05f4156b407b --sql`` and read
before anything is run.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '05f4156b407b'
down_revision: Union[str, Sequence[str], None] = '195d32f8125f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _created_at() -> sa.Column:
    return sa.Column(
        'created_at',
        sa.DateTime(timezone=True),
        server_default=sa.text('now()'),
        nullable=False,
    )


def _updated_at() -> sa.Column:
    return sa.Column(
        'updated_at',
        sa.DateTime(timezone=True),
        server_default=sa.text('now()'),
        nullable=False,
    )


def _check_enum(name: str, *values: str) -> sa.Enum:
    """A varchar column with a named CHECK (the repo's non-native enum style)."""
    return sa.Enum(
        *values,
        name=name,
        native_enum=False,
        create_constraint=True,
    )


def upgrade() -> None:
    """Upgrade schema."""

    # ---- 1. additive columns on existing tables ---------------------------
    op.add_column(
        'learning_paths',
        sa.Column(
            'kind',
            sa.String(length=14),
            server_default='specialisation',
            nullable=False,
        ),
    )
    op.create_check_constraint(
        'ck_learning_paths_kind',
        'learning_paths',
        "kind IN ('specialisation', 'foundation')",
    )

    op.add_column('modules', sa.Column('slug', sa.String(length=170), nullable=True))
    op.add_column(
        'modules',
        sa.Column(
            'kind',
            sa.String(length=9),
            server_default='core',
            nullable=False,
        ),
    )
    op.create_check_constraint(
        'ck_modules_kind',
        'modules',
        "kind IN ('core', 'optional', 'challenge')",
    )
    op.create_check_constraint(
        'ck_modules_slug_format',
        'modules',
        "slug IS NULL OR slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'",
    )
    op.create_unique_constraint(
        'uq_modules_course_slug', 'modules', ['course_id', 'slug']
    )

    # ---- 2. new tables ------------------------------------------------------
    op.create_table('skills',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('key', sa.String(length=80), nullable=False),
    sa.Column('name', sa.String(length=150), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('kind', _check_enum('ck_skills_kind', 'domain', 'skill'), nullable=False),
    sa.Column('parent_id', sa.Uuid(), nullable=True),
    sa.Column('evidence_mode', _check_enum('ck_skills_evidence_mode', 'knowledge', 'practical', 'rubric'), nullable=True),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('framework_refs', sa.JSON(), nullable=True),
    _created_at(),
    sa.CheckConstraint('parent_id IS NULL OR parent_id <> id', name='ck_skills_parent_not_self'),
    sa.CheckConstraint("(kind = 'domain' AND parent_id IS NULL AND evidence_mode IS NULL) OR (kind = 'skill' AND parent_id IS NOT NULL AND evidence_mode IS NOT NULL)", name='ck_skills_kind_shape'),
    sa.CheckConstraint("(kind = 'domain' AND key ~ '^[a-z]+$') OR (kind = 'skill' AND key ~ '^[a-z]+[.][a-z0-9]+(-[a-z0-9]+)*$')", name='ck_skills_key_format'),
    sa.ForeignKeyConstraint(['parent_id'], ['skills.id'], ondelete='RESTRICT'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('key', name='uq_skills_key')
    )
    op.create_index('ix_skills_parent_id', 'skills', ['parent_id'], unique=False)

    op.create_table('skill_prerequisites',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('skill_id', sa.Uuid(), nullable=False),
    sa.Column('requires_skill_id', sa.Uuid(), nullable=False),
    sa.Column('strength', _check_enum('ck_skill_prerequisites_strength', 'soft', 'hard'), server_default='soft', nullable=False),
    sa.Column('rationale', sa.Text(), nullable=False),
    _created_at(),
    sa.CheckConstraint('skill_id <> requires_skill_id', name='ck_skill_prerequisites_no_self'),
    sa.CheckConstraint(r"rationale ~ '\S'", name='ck_skill_prerequisites_rationale'),
    sa.ForeignKeyConstraint(['skill_id'], ['skills.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['requires_skill_id'], ['skills.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('skill_id', 'requires_skill_id', name='uq_skill_prerequisites_edge')
    )
    op.create_index('ix_skill_prerequisites_requires_skill_id', 'skill_prerequisites', ['requires_skill_id'], unique=False)
    op.create_index(
        'uq_skill_prerequisites_pair',
        'skill_prerequisites',
        [sa.text('least(skill_id, requires_skill_id)'), sa.text('greatest(skill_id, requires_skill_id)')],
        unique=True,
    )

    op.create_table('module_skills',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('module_id', sa.Uuid(), nullable=False),
    sa.Column('skill_id', sa.Uuid(), nullable=False),
    sa.Column('relation', _check_enum('ck_module_skills_relation', 'teaches', 'requires'), nullable=False),
    _created_at(),
    sa.ForeignKeyConstraint(['module_id'], ['modules.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['skill_id'], ['skills.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('module_id', 'skill_id', name='uq_module_skills_module_skill')
    )
    op.create_index('ix_module_skills_skill_relation', 'module_skills', ['skill_id', 'relation'], unique=False)

    op.create_table('learning_path_courses',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('path_id', sa.Uuid(), nullable=False),
    sa.Column('course_id', sa.Uuid(), nullable=False),
    sa.Column('sequence_order', sa.Integer(), nullable=False),
    sa.Column('role', _check_enum('ck_learning_path_courses_role', 'foundation', 'core', 'elective'), nullable=False),
    _created_at(),
    sa.CheckConstraint('sequence_order >= 1', name='ck_learning_path_courses_order_positive'),
    sa.ForeignKeyConstraint(['path_id'], ['learning_paths.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['course_id'], ['courses.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('path_id', 'course_id', name='uq_learning_path_courses_path_course'),
    sa.UniqueConstraint('path_id', 'sequence_order', name='uq_learning_path_courses_path_order')
    )
    op.create_index('ix_learning_path_courses_course_id', 'learning_path_courses', ['course_id'], unique=False)

    op.create_table('learner_profiles',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('onboarding_status', _check_enum('ck_learner_profiles_onboarding_status', 'not_started', 'skipped', 'completed'), server_default='not_started', nullable=False),
    sa.Column('onboarding_version', sa.Integer(), nullable=True),
    sa.Column('weekly_goal_minutes', sa.Integer(), nullable=True),
    sa.Column('diagnostic_status', _check_enum('ck_learner_profiles_diagnostic_status', 'not_available', 'skipped'), server_default='not_available', nullable=False),
    sa.Column('self_reported', sa.JSON(), server_default=sa.text("'{}'::json"), nullable=False),
    _created_at(),
    _updated_at(),
    sa.CheckConstraint('weekly_goal_minutes IS NULL OR (weekly_goal_minutes >= 1 AND weekly_goal_minutes <= 10080)', name='ck_learner_profiles_weekly_goal'),
    sa.CheckConstraint("json_typeof(self_reported) = 'object'", name='ck_learner_profiles_self_reported_object'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id', name='uq_learner_profiles_user')
    )

    op.create_table('learner_path_interests',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('path_id', sa.Uuid(), nullable=False),
    sa.Column('state', _check_enum('ck_learner_path_interests_state', 'following', 'exploring', 'archived'), nullable=False),
    sa.Column('is_primary', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    sa.Column('start_mode', _check_enum('ck_learner_path_interests_start_mode', 'foundations_first', 'pathway_first'), server_default='foundations_first', nullable=False),
    _created_at(),
    _updated_at(),
    sa.CheckConstraint("NOT is_primary OR state = 'following'", name='ck_learner_path_interests_primary_following'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['path_id'], ['learning_paths.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id', 'path_id', name='uq_learner_path_interests_user_path')
    )
    op.create_index('ix_learner_path_interests_path_id', 'learner_path_interests', ['path_id'], unique=False)
    op.create_index(
        'uq_learner_path_interests_one_primary',
        'learner_path_interests',
        ['user_id'],
        unique=True,
        postgresql_where=sa.text('is_primary'),
    )

    # ---- 3. backfill: one placement per existing course, in its home path ---
    # Read-only on courses. The order is renumbered 1..n inside each path by
    # (sequence_order, created_at, id), so it equals the existing order and
    # can never collide. Seeded data (orders 1 to 5) comes out identical.
    # The role rule is the only data decision: the course with the slug used by
    # seed_curriculum.py and seed_common.py (cybersecurity-foundations) is the
    # foundation-role course; every other existing course is core. The
    # self-check below refuses to continue if that course is missing or if the
    # slug is not unique, because courses.slug has no unique constraint.
    op.execute(sa.text("""
        INSERT INTO learning_path_courses (id, path_id, course_id, sequence_order, role)
        SELECT gen_random_uuid(),
               c.learning_path_id,
               c.id,
               ROW_NUMBER() OVER (
                   PARTITION BY c.learning_path_id
                   ORDER BY c.sequence_order, c.created_at, c.id
               ),
               CASE WHEN c.slug = 'cybersecurity-foundations'
                    THEN 'foundation' ELSE 'core' END
        FROM courses AS c
        ORDER BY c.learning_path_id, c.sequence_order, c.created_at, c.id
    """))

    # ---- 4. self-check: abort and roll back unless every course has exactly
    # its home placement and nothing else was created. When courses exist, the
    # expected Foundations course must be present exactly once, in its seed
    # home path, and must be the only course holding the foundation role.
    # An empty database (no courses yet) passes: the S3 seed creates them.
    op.execute(sa.text("""
        DO $$
        DECLARE
            course_count bigint;
            placement_count bigint;
            unmatched bigint;
            foundation_courses bigint;
            foundation_placements bigint;
            foundation_misplaced bigint;
        BEGIN
            SELECT count(*) INTO course_count FROM courses;
            SELECT count(*) INTO placement_count FROM learning_path_courses;
            SELECT count(*) INTO unmatched
            FROM courses AS c
            WHERE NOT EXISTS (
                SELECT 1 FROM learning_path_courses AS l
                WHERE l.course_id = c.id AND l.path_id = c.learning_path_id
            );
            SELECT count(*) INTO foundation_courses
            FROM courses AS c
            WHERE c.slug = 'cybersecurity-foundations';
            SELECT count(*) INTO foundation_placements
            FROM learning_path_courses AS l
            WHERE l.role = 'foundation';
            SELECT count(*) INTO foundation_misplaced
            FROM learning_path_courses AS l
            JOIN courses AS c ON c.id = l.course_id
            JOIN learning_paths AS p ON p.id = c.learning_path_id
            WHERE l.role = 'foundation'
              AND NOT (
                  c.slug = 'cybersecurity-foundations'
                  AND p.slug = 'ethical-hacking'
                  AND l.path_id = c.learning_path_id
              );
            IF placement_count <> course_count OR unmatched <> 0 THEN
                RAISE EXCEPTION USING MESSAGE =
                    'curriculum backfill check failed: ' || course_count
                    || ' courses, ' || placement_count || ' placements, '
                    || unmatched || ' unmatched';
            END IF;
            IF course_count > 0 AND (
                foundation_courses <> 1
                OR foundation_placements <> 1
                OR foundation_misplaced <> 0
            ) THEN
                RAISE EXCEPTION USING MESSAGE =
                    'curriculum backfill check failed: expected exactly one '
                    || 'cybersecurity-foundations course in ethical-hacking '
                    || 'with the foundation role, found '
                    || foundation_courses || ' courses with that slug, '
                    || foundation_placements || ' foundation placements, '
                    || foundation_misplaced || ' misplaced';
            END IF;
        END
        $$
    """))


def downgrade() -> None:
    """Downgrade schema.

    Drops the six new tables and the three new columns. Every existing table,
    row and id survives, but the following is DELETED for good:

    * every learner_profiles and learner_path_interests row (onboarding and
      pathway choices),
    * every skill, prerequisite and module-skill mapping, and every placement.
      These can be reconstructed ONLY once the S3 seed implementation exists
      and has been validated; before that, nothing re-creates them (only the
      original backfilled placements can be recreated, by running upgrade
      again),
    * learning_paths.kind, modules.slug and modules.kind values.

    Learner onboarding and pathway choices cannot be recreated from anything.
    Once any learner has used them, back up learner_profiles and
    learner_path_interests before downgrading.
    """
    op.drop_index('uq_learner_path_interests_one_primary', table_name='learner_path_interests', postgresql_where=sa.text('is_primary'))
    op.drop_index('ix_learner_path_interests_path_id', table_name='learner_path_interests')
    op.drop_table('learner_path_interests')
    op.drop_table('learner_profiles')
    op.drop_index('ix_learning_path_courses_course_id', table_name='learning_path_courses')
    op.drop_table('learning_path_courses')
    op.drop_index('ix_module_skills_skill_relation', table_name='module_skills')
    op.drop_table('module_skills')
    op.drop_index('uq_skill_prerequisites_pair', table_name='skill_prerequisites')
    op.drop_index('ix_skill_prerequisites_requires_skill_id', table_name='skill_prerequisites')
    op.drop_table('skill_prerequisites')
    op.drop_index('ix_skills_parent_id', table_name='skills')
    op.drop_table('skills')

    op.drop_constraint('uq_modules_course_slug', 'modules', type_='unique')
    op.drop_constraint('ck_modules_slug_format', 'modules', type_='check')
    op.drop_constraint('ck_modules_kind', 'modules', type_='check')
    op.drop_column('modules', 'kind')
    op.drop_column('modules', 'slug')
    op.drop_constraint('ck_learning_paths_kind', 'learning_paths', type_='check')
    op.drop_column('learning_paths', 'kind')

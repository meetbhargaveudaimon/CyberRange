"""The shape of the xp_awards table, read from the model. No database needed.

These checks pin the decisions from the Phase 2 assessment so a later edit
cannot quietly drop the once-only key or add a foreign key on source_id.
"""

from sqlalchemy import CheckConstraint, UniqueConstraint

import app.db.base  # noqa: F401  (registers every model)
from app.models.xp import XpAward, XpSourceType

TABLE = XpAward.__table__


def test_columns_and_nullability():
    columns = {c.name: c for c in TABLE.columns}
    assert set(columns) == {"id", "user_id", "source_type", "source_id", "amount", "created_at"}
    assert all(not c.nullable for c in columns.values())
    assert TABLE.primary_key.columns.keys() == ["id"]


def test_created_at_is_set_by_the_database_clock():
    created_at = TABLE.c.created_at
    assert created_at.server_default is not None
    assert created_at.type.timezone is True


def test_the_once_only_key_covers_user_source_type_and_source_id():
    uniques = [c for c in TABLE.constraints if isinstance(c, UniqueConstraint)]
    assert len(uniques) == 1
    assert uniques[0].name == "uq_xp_awards_user_source"
    assert uniques[0].columns.keys() == ["user_id", "source_type", "source_id"]


def test_amount_must_be_positive():
    checks = {c.name: str(c.sqltext) for c in TABLE.constraints if isinstance(c, CheckConstraint)}
    assert checks["ck_xp_awards_amount_positive"] == "amount > 0"


def test_source_type_is_limited_to_the_three_sources():
    assert [item.value for item in XpSourceType] == ["activity", "lesson", "assessment"]
    # Stored as a string with a CHECK constraint (no native PostgreSQL enum),
    # the same way every other enum in this project is stored.
    column_type = TABLE.c.source_type.type
    assert column_type.native_enum is False
    assert column_type.create_constraint is True
    assert column_type.enums == ["activity", "lesson", "assessment"]
    check_names = {c.name for c in TABLE.constraints if isinstance(c, CheckConstraint)}
    assert check_names == {"ck_xp_awards_amount_positive", "xpsourcetype"}


def test_only_user_id_is_a_foreign_key_and_it_cascades():
    foreign_keys = {fk.parent.name: fk for fk in TABLE.foreign_keys}
    assert set(foreign_keys) == {"user_id"}
    assert foreign_keys["user_id"].target_fullname == "users.id"
    assert foreign_keys["user_id"].ondelete == "CASCADE"


def test_index_for_todays_xp_and_streak_queries():
    indexes = {i.name: i.columns.keys() for i in TABLE.indexes}
    assert indexes == {"ix_xp_awards_user_created": ["user_id", "created_at"]}

import enum
import uuid

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class XpSourceType(str, enum.Enum):
    ACTIVITY = "activity"
    LESSON = "lesson"
    ASSESSMENT = "assessment"


class XpAward(Base):
    """One XP award. The table is the only record of XP: a learner's total,
    level, today's XP and streak are all calculated from these rows.

    Rows are only ever inserted, never updated or deleted by application code.

    ``source_id`` is the id of the content block, lesson or assessment that
    earned the award, depending on ``source_type``. It deliberately has no
    foreign key: it points at three different tables, and a learner must keep
    their XP if an instructor later deletes the content that earned it.
    """

    __tablename__ = "xp_awards"

    __table_args__ = (
        # The once-only guarantee: a learner is paid at most once for any
        # activity, lesson or assessment, however many requests arrive.
        UniqueConstraint(
            "user_id",
            "source_type",
            "source_id",
            name="uq_xp_awards_user_source",
        ),
        CheckConstraint(
            "amount > 0",
            name="ck_xp_awards_amount_positive",
        ),
        # For "XP earned today" and the streak.
        Index(
            "ix_xp_awards_user_created",
            "user_id",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    source_type: Mapped[XpSourceType] = mapped_column(
        Enum(
            XpSourceType,
            values_callable=lambda enum_cls: [item.value for item in enum_cls],
            native_enum=False,
            create_constraint=True,
        ),
        nullable=False,
    )

    source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    amount: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

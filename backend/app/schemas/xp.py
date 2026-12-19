from datetime import datetime

from pydantic import BaseModel, Field

from app.models.xp import XpSourceType


class XpAwardEntry(BaseModel):
    """One award that was just paid."""

    source_type: XpSourceType
    amount: int = Field(gt=0)


class XpAwardInfo(BaseModel):
    """What a single request earned. Added as ``xp`` to the activity-completion
    and assessment-result responses.

    ``awarded`` is 0 and ``awards`` is empty when nothing new was paid (a
    repeat, a wrong answer, a failed attempt, or a practice attempt). The
    level fields let the UI show a level-up without a second request.
    """

    awarded: int = Field(ge=0)
    awards: list[XpAwardEntry]
    total_xp: int = Field(ge=0)
    level_before: int = Field(ge=1)
    level_after: int = Field(ge=1)
    leveled_up: bool


class AssessmentXpInfo(XpAwardInfo):
    """The ``xp`` block of an assessment result: everything in XpAwardInfo, plus
    why this attempt did or did not have a chance to earn.

    ``xp_eligible`` depends only on the attempt number (the first
    ``xp_eligible_attempts`` submissions by this learner of this assessment).
    Whether anything is actually paid also needs a pass, and the 50 XP is paid
    once per assessment, so an eligible attempt can still award 0. Attempts
    after the eligible ones are unrewarded practice and are always allowed.
    The limit comes from the server so a client never hard-codes it.
    """

    attempt_number: int = Field(ge=1)
    xp_eligible: bool
    xp_eligible_attempts: int = Field(ge=1)


class XpSummaryResponse(BaseModel):
    """A learner's progression: ``GET /progress/xp``.

    Everything here is calculated on the server from the xp_awards table.
    Rank names are not included; they are presentation, derived from
    ``level`` in the frontend.
    """

    total_xp: int = Field(ge=0)
    level: int = Field(ge=1)
    level_start_xp: int = Field(ge=0)
    next_level_xp: int = Field(ge=1)
    xp_into_level: int = Field(ge=0)
    xp_to_next_level: int = Field(ge=1)
    daily_goal_xp: int = Field(ge=1)
    today_xp: int = Field(ge=0)
    goal_met: bool
    streak_days: int = Field(ge=0)
    day_timezone: str


class XpHistoryItem(BaseModel):
    """One past award, with a human-readable label."""

    source_type: XpSourceType
    amount: int = Field(gt=0)
    label: str
    created_at: datetime


class XpHistoryResponse(BaseModel):
    awards: list[XpHistoryItem]

"""The XP response shapes. No database needed.

These pin the field names the frontend will rely on, and make sure a bad
number (negative XP, level 0, a zero-value award) cannot be serialised.
"""

import pytest
from pydantic import ValidationError

from app.models.xp import XpSourceType
from app.schemas.xp import (
    XpAwardEntry,
    XpAwardInfo,
    XpHistoryItem,
    XpHistoryResponse,
    XpSummaryResponse,
)

SUMMARY = {
    "total_xp": 80,
    "level": 1,
    "level_start_xp": 0,
    "next_level_xp": 100,
    "xp_into_level": 80,
    "xp_to_next_level": 20,
    "daily_goal_xp": 50,
    "today_xp": 35,
    "goal_met": False,
    "streak_days": 1,
    "day_timezone": "Asia/Kolkata",
}

AWARD_INFO = {
    "awarded": 35,
    "awards": [
        {"source_type": "activity", "amount": 10},
        {"source_type": "lesson", "amount": 25},
    ],
    "total_xp": 80,
    "level_before": 1,
    "level_after": 1,
    "leveled_up": False,
}


def test_summary_fields_are_exactly_the_documented_ones():
    assert set(XpSummaryResponse.model_fields) == set(SUMMARY)
    assert XpSummaryResponse(**SUMMARY).model_dump() == SUMMARY


def test_award_info_fields_are_exactly_the_documented_ones():
    assert set(XpAwardInfo.model_fields) == set(AWARD_INFO)


def test_award_info_serialises_source_types_as_plain_strings():
    info = XpAwardInfo(**AWARD_INFO)
    assert info.awards[0].source_type is XpSourceType.ACTIVITY
    assert info.model_dump(mode="json") == AWARD_INFO


def test_nothing_awarded_is_a_valid_response():
    info = XpAwardInfo(
        awarded=0, awards=[], total_xp=40, level_before=1, level_after=1, leveled_up=False
    )
    assert info.awards == []


def test_rank_names_are_not_part_of_the_server_response():
    assert "rank" not in XpSummaryResponse.model_fields


@pytest.mark.parametrize(
    "field, value",
    [
        ("total_xp", -1),
        ("level", 0),
        ("xp_into_level", -1),
        ("xp_to_next_level", 0),
        ("today_xp", -5),
        ("streak_days", -1),
        ("daily_goal_xp", 0),
    ],
)
def test_summary_rejects_impossible_numbers(field, value):
    with pytest.raises(ValidationError):
        XpSummaryResponse(**{**SUMMARY, field: value})


@pytest.mark.parametrize("field, value", [("awarded", -1), ("total_xp", -1), ("level_before", 0), ("level_after", 0)])
def test_award_info_rejects_impossible_numbers(field, value):
    with pytest.raises(ValidationError):
        XpAwardInfo(**{**AWARD_INFO, field: value})


@pytest.mark.parametrize("amount", [0, -10])
def test_an_award_entry_must_be_worth_something(amount):
    with pytest.raises(ValidationError):
        XpAwardEntry(source_type="activity", amount=amount)


def test_an_unknown_source_type_is_rejected():
    with pytest.raises(ValidationError):
        XpAwardEntry(source_type="bonus", amount=5)


HISTORY_ITEM = {
    "source_type": "lesson",
    "amount": 25,
    "label": "Lesson: Phishing basics",
    "created_at": "2026-12-13T09:15:00+00:00",
}


def test_history_item_fields_are_exactly_the_documented_ones():
    assert set(XpHistoryItem.model_fields) == set(HISTORY_ITEM)
    item = XpHistoryItem(**HISTORY_ITEM)
    assert item.source_type is XpSourceType.LESSON
    assert item.created_at.utcoffset() is not None  # keeps its timezone


def test_history_response_is_a_list_of_awards():
    assert set(XpHistoryResponse.model_fields) == {"awards"}
    assert XpHistoryResponse(awards=[]).model_dump() == {"awards": []}
    assert len(XpHistoryResponse(awards=[HISTORY_ITEM]).awards) == 1


@pytest.mark.parametrize("amount", [0, -1])
def test_a_history_item_must_be_worth_something(amount):
    with pytest.raises(ValidationError):
        XpHistoryItem(**{**HISTORY_ITEM, "amount": amount})


def test_a_history_item_rejects_an_unknown_source_type():
    with pytest.raises(ValidationError):
        XpHistoryItem(**{**HISTORY_ITEM, "source_type": "quiz"})

"""Unit tests for the pure XP rules. No database, no network, no real clock.

The level table below pins the level formula. The backend is the only place
that formula lives: the frontend does not compute levels and shows the values
the API sends.
"""

from datetime import date, datetime, timedelta, timezone

import pytest

from app.services import xp

# (total XP, level) pairs. Level n begins at 50 * (n - 1) * n.
LEVEL_TABLE = [
    (0, 1),
    (1, 1),
    (99, 1),
    (100, 2),
    (299, 2),
    (300, 3),
    (599, 3),
    (600, 4),
    (999, 4),
    (1000, 5),
    (2799, 7),
    (2800, 8),
    (5500, 11),
    (10500, 15),
    (18999, 19),
    (19000, 20),
]

IST = timezone(timedelta(hours=5, minutes=30))


# --- constants --------------------------------------------------------------


def test_award_amounts_are_the_approved_positive_integers():
    assert xp.XP_TEXT_ACTIVITY == 5
    assert xp.XP_MULTIPLE_CHOICE_ACTIVITY == 10
    assert xp.XP_LESSON_COMPLETE == 25
    assert xp.XP_ASSESSMENT_FIRST_PASS == 50
    for amount in (
        xp.XP_TEXT_ACTIVITY,
        xp.XP_MULTIPLE_CHOICE_ACTIVITY,
        xp.XP_LESSON_COMPLETE,
        xp.XP_ASSESSMENT_FIRST_PASS,
    ):
        assert isinstance(amount, int) and not isinstance(amount, bool)
        assert amount > 0


def test_goal_attempts_and_timezone_are_the_approved_values():
    assert xp.DAILY_GOAL_XP == 50
    assert xp.XP_ELIGIBLE_ATTEMPTS == 3
    assert xp.XP_TIMEZONE_NAME == "Asia/Kolkata"


# --- levels -----------------------------------------------------------------


@pytest.mark.parametrize("total, level", LEVEL_TABLE)
def test_level_for_xp_matches_the_shared_table(total, level):
    assert xp.level_for_xp(total) == level


@pytest.mark.parametrize("level", range(1, 51))
def test_every_level_begins_exactly_at_its_threshold(level):
    start = xp.xp_to_reach(level)
    assert xp.level_for_xp(start) == level
    if level > 1:
        assert xp.level_for_xp(start - 1) == level - 1


def test_thresholds_are_the_approved_formula():
    assert [xp.xp_to_reach(n) for n in range(1, 6)] == [0, 100, 300, 600, 1000]
    assert [xp.xp_to_reach(n) for n in (8, 11, 15, 20)] == [2800, 5500, 10500, 19000]


def test_level_is_monotonic_and_never_skips():
    previous = 1
    for total in range(0, 25_000):
        current = xp.level_for_xp(total)
        assert current in (previous, previous + 1)
        previous = current


def test_very_large_xp_returns_immediately_without_a_loop():
    # Python integers do not overflow; the old browser loop would never finish.
    huge = 10**30
    level = xp.level_for_xp(huge)
    assert xp.xp_to_reach(level) <= huge < xp.xp_to_reach(level + 1)


@pytest.mark.parametrize("bad", [-1, -100])
def test_level_for_xp_rejects_negative_xp(bad):
    with pytest.raises(ValueError):
        xp.level_for_xp(bad)


@pytest.mark.parametrize("bad", [1.5, 100.0, "100", None, True, float("nan"), float("inf")])
def test_level_for_xp_rejects_non_integers(bad):
    with pytest.raises(TypeError):
        xp.level_for_xp(bad)


@pytest.mark.parametrize("bad", [0, -3])
def test_xp_to_reach_rejects_levels_below_one(bad):
    with pytest.raises(ValueError):
        xp.xp_to_reach(bad)


def test_level_progress_inside_a_level():
    progress = xp.level_progress(250)
    assert progress == xp.LevelProgress(
        level=2,
        level_start_xp=100,
        next_level_xp=300,
        xp_into_level=150,
        xp_to_next_level=50,
    )


def test_level_progress_at_zero_and_on_a_boundary():
    assert xp.level_progress(0) == xp.LevelProgress(1, 0, 100, 0, 100)
    assert xp.level_progress(300) == xp.LevelProgress(3, 300, 600, 0, 300)


def test_level_progress_parts_always_add_up():
    for total in (0, 1, 99, 100, 101, 325, 599, 600, 12345):
        p = xp.level_progress(total)
        assert p.level_start_xp + p.xp_into_level == total
        assert total + p.xp_to_next_level == p.next_level_xp
        assert p.xp_into_level >= 0 and p.xp_to_next_level > 0


# --- the demo content ceiling (documents the assessment's finding G15) -------


def test_all_seeded_content_pays_325_xp_which_is_level_3():
    # 5 lessons x (2 text + 1 multiple choice + lesson bonus) + 2 assessments.
    per_lesson = (
        2 * xp.XP_TEXT_ACTIVITY
        + xp.XP_MULTIPLE_CHOICE_ACTIVITY
        + xp.XP_LESSON_COMPLETE
    )
    total = 5 * per_lesson + 2 * xp.XP_ASSESSMENT_FIRST_PASS
    assert per_lesson == 45
    assert total == 325
    assert xp.level_for_xp(total) == 3


# --- daily goal -------------------------------------------------------------


@pytest.mark.parametrize("today, met", [(0, False), (49, False), (50, True), (51, True), (400, True)])
def test_daily_goal_is_met_at_fifty_xp(today, met):
    assert xp.daily_goal_met(today) is met


def test_daily_goal_rejects_negative_or_non_integer_xp():
    with pytest.raises(ValueError):
        xp.daily_goal_met(-1)
    with pytest.raises(TypeError):
        xp.daily_goal_met(12.5)


# --- the Asia/Kolkata day ---------------------------------------------------


def test_the_day_rolls_over_at_midnight_ist_not_midnight_utc():
    # 23:59:59 IST on 12 Dec is 18:29:59 UTC, still the 12th.
    before = datetime(2026, 12, 12, 18, 29, 59, tzinfo=timezone.utc)
    # One second later is 00:00:00 IST on 13 Dec.
    after = datetime(2026, 12, 12, 18, 30, 0, tzinfo=timezone.utc)
    assert xp.xp_day(before) == date(2026, 12, 12)
    assert xp.xp_day(after) == date(2026, 12, 13)


def test_utc_midnight_is_still_the_same_ist_morning():
    # 00:00 UTC is 05:30 IST: the IST day has been running for 5.5 hours.
    assert xp.xp_day(datetime(2026, 12, 13, 0, 0, tzinfo=timezone.utc)) == date(2026, 12, 13)
    assert xp.xp_day(datetime(2026, 12, 12, 23, 59, tzinfo=timezone.utc)) == date(2026, 12, 13)


def test_a_moment_in_any_zone_maps_to_the_same_ist_day():
    in_ist = datetime(2026, 12, 12, 23, 59, 59, tzinfo=IST)
    in_utc = in_ist.astimezone(timezone.utc)
    in_new_york = in_ist.astimezone(timezone(timedelta(hours=-5)))
    assert xp.xp_day(in_ist) == xp.xp_day(in_utc) == xp.xp_day(in_new_york) == date(2026, 12, 12)


def test_naive_datetimes_are_refused():
    with pytest.raises(ValueError):
        xp.xp_day(datetime(2026, 12, 12, 12, 0))


def test_day_bounds_cover_exactly_one_ist_day():
    start, end = xp.day_bounds(date(2026, 12, 12))
    assert start.utcoffset() == timedelta(hours=5, minutes=30)
    assert start.astimezone(timezone.utc) == datetime(2026, 12, 11, 18, 30, tzinfo=timezone.utc)
    assert end.astimezone(timezone.utc) == datetime(2026, 12, 12, 18, 30, tzinfo=timezone.utc)
    assert end - start == timedelta(hours=24)


def test_day_bounds_are_half_open_and_agree_with_xp_day():
    day = date(2026, 12, 12)
    start, end = xp.day_bounds(day)
    assert xp.xp_day(start) == day
    assert xp.xp_day(end - timedelta(microseconds=1)) == day
    assert xp.xp_day(end) == day + timedelta(days=1)


def test_day_bounds_tile_with_no_gap_across_a_month_and_year_end():
    for day in (date(2026, 12, 31), date(2027, 2, 28), date(2028, 2, 28)):
        _, end = xp.day_bounds(day)
        next_start, _ = xp.day_bounds(day + timedelta(days=1))
        assert end == next_start


def test_day_bounds_refuse_a_datetime():
    with pytest.raises(TypeError):
        xp.day_bounds(datetime(2026, 12, 12, 9, 0))


# --- streaks (any XP that day keeps it) -------------------------------------

TODAY = date(2026, 12, 12)


def days_ago(*offsets):
    return [TODAY - timedelta(days=n) for n in offsets]


def test_no_awards_means_no_streak():
    assert xp.streak_days([], TODAY) == 0


def test_xp_only_today_is_a_streak_of_one():
    assert xp.streak_days(days_ago(0), TODAY) == 1


def test_consecutive_days_ending_today():
    assert xp.streak_days(days_ago(0, 1, 2, 3), TODAY) == 4


def test_streak_is_still_alive_when_nothing_is_earned_yet_today():
    assert xp.streak_days(days_ago(1, 2, 3), TODAY) == 3
    assert xp.streak_days(days_ago(1), TODAY) == 1


def test_a_missed_day_ends_the_streak():
    assert xp.streak_days(days_ago(2, 3, 4), TODAY) == 0


def test_a_gap_stops_the_count_at_the_gap():
    assert xp.streak_days(days_ago(0, 1, 3, 4, 5), TODAY) == 2


def test_older_runs_do_not_extend_a_current_streak():
    assert xp.streak_days(days_ago(0, 10, 11, 12), TODAY) == 1


def test_duplicate_days_count_once():
    assert xp.streak_days(days_ago(0, 0, 1, 1, 1), TODAY) == 2


def test_input_order_does_not_matter():
    assert xp.streak_days(days_ago(3, 0, 2, 1), TODAY) == 4


def test_future_days_are_ignored():
    future = [TODAY + timedelta(days=1), TODAY + timedelta(days=2)]
    assert xp.streak_days(future, TODAY) == 0
    assert xp.streak_days(future + days_ago(0, 1), TODAY) == 2


def test_streak_accepts_any_iterable_including_a_generator():
    assert xp.streak_days((d for d in days_ago(0, 1)), TODAY) == 2


def test_streak_refuses_datetimes_instead_of_silently_miscounting():
    with pytest.raises(TypeError):
        xp.streak_days([datetime(2026, 12, 12, 10, 0)], TODAY)
    with pytest.raises(TypeError):
        xp.streak_days([TODAY], datetime(2026, 12, 12, 10, 0))


# --- assessment attempt eligibility (decision D5, option B) ------------------


@pytest.mark.parametrize("attempt, eligible", [(1, True), (2, True), (3, True), (4, False), (5, False), (100, False)])
def test_only_the_first_three_attempts_can_earn_xp(attempt, eligible):
    assert xp.is_xp_eligible_attempt(attempt) is eligible


@pytest.mark.parametrize("bad", [0, -1])
def test_attempt_numbers_start_at_one(bad):
    with pytest.raises(ValueError):
        xp.is_xp_eligible_attempt(bad)


@pytest.mark.parametrize("bad", [1.0, "1", None, True])
def test_attempt_numbers_must_be_integers(bad):
    with pytest.raises(TypeError):
        xp.is_xp_eligible_attempt(bad)


# --- award_info: what one request earned (pure) -------------------------------


def _entry(reward):
    return xp.XpAwardEntry(source_type=reward.source_type, amount=reward.amount)


def test_award_info_for_a_request_that_paid_nothing():
    info = xp.award_info(120, [])
    assert info.awarded == 0
    assert info.awards == []
    assert info.total_xp == 120
    assert info.level_before == info.level_after == 2
    assert info.leveled_up is False


def test_award_info_adds_up_everything_paid_in_one_request():
    paid = [_entry(xp.XpReward.MULTIPLE_CHOICE_ACTIVITY), _entry(xp.XpReward.LESSON_COMPLETE)]
    info = xp.award_info(0, paid)
    assert info.awarded == 35
    assert info.total_xp == 35
    assert [a.amount for a in info.awards] == [10, 25]
    assert info.leveled_up is False


@pytest.mark.parametrize(
    "before, reward, level_before, level_after, leveled_up",
    [
        (94, xp.XpReward.TEXT_ACTIVITY, 1, 1, False),  # 99 XP: one short
        (95, xp.XpReward.TEXT_ACTIVITY, 1, 2, True),  # exactly 100
        (100, xp.XpReward.TEXT_ACTIVITY, 2, 2, False),  # already level 2
        (275, xp.XpReward.LESSON_COMPLETE, 2, 3, True),  # exactly 300
        (250, xp.XpReward.ASSESSMENT_FIRST_PASS, 2, 3, True),  # 300 reached
    ],
)
def test_award_info_reports_a_level_up_only_when_the_level_changes(
    before, reward, level_before, level_after, leveled_up
):
    info = xp.award_info(before, [_entry(reward)])
    assert info.level_before == level_before
    assert info.level_after == level_after
    assert info.leveled_up is leveled_up
    assert info.total_xp == before + reward.amount


def test_award_info_can_cross_more_than_one_level_at_once():
    info = xp.award_info(0, [_entry(xp.XpReward.ASSESSMENT_FIRST_PASS)] * 7)  # 350 XP
    assert (info.level_before, info.level_after, info.leveled_up) == (1, 3, True)


def test_award_info_accepts_any_iterable_once():
    info = xp.award_info(0, (e for e in [_entry(xp.XpReward.TEXT_ACTIVITY)]))
    assert info.awarded == 5 and len(info.awards) == 1


# --- assessment rewards (Step 8) -------------------------------------------------


@pytest.mark.parametrize("attempt", [1, 2, 3])
def test_a_pass_within_the_first_three_attempts_earns_the_assessment_reward(attempt):
    assert xp.assessment_reward(attempt, True) is xp.XpReward.ASSESSMENT_FIRST_PASS


@pytest.mark.parametrize("attempt", [4, 5, 10, 1000])
def test_a_pass_after_the_third_attempt_earns_nothing(attempt):
    assert xp.assessment_reward(attempt, True) is None


@pytest.mark.parametrize("attempt", [1, 2, 3, 4, 50])
def test_a_failed_attempt_never_earns(attempt):
    assert xp.assessment_reward(attempt, False) is None


def test_the_assessment_reward_is_the_fixed_50():
    assert xp.XpReward.ASSESSMENT_FIRST_PASS.amount == 50
    assert xp.XpReward.ASSESSMENT_FIRST_PASS.source_type is xp.XpSourceType.ASSESSMENT


@pytest.mark.parametrize("attempt", [0, -1, 1.0, "1", None, True])
def test_the_assessment_reward_rejects_a_bad_attempt_number(attempt):
    with pytest.raises((TypeError, ValueError)):
        xp.assessment_reward(attempt, True)


@pytest.mark.parametrize("passed", [1, 0, None, "yes"])
def test_the_assessment_reward_needs_a_real_boolean_for_passed(passed):
    with pytest.raises(TypeError):
        xp.assessment_reward(1, passed)


def test_a_bad_attempt_number_is_rejected_even_when_the_attempt_failed():
    with pytest.raises((TypeError, ValueError)):
        xp.assessment_reward(0, False)

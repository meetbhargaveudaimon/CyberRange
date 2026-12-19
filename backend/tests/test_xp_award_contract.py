"""The activity-completion API contract and the pure XP rules around it.

No database needed. These tests keep the response additive (nothing the
frontend or other clients read may change), pin the backend-only reward
choice, and check the database-error translation without a database.
"""

import re
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError

from app.api.routes import progress
from app.main import app
from app.models.lesson_content import ContentBlockType
from app.services import xp
from app.services.xp import XpReward, reward_for_activity

# ActivityCompletionResponse exactly as it was at commit d5b0980, before XP.
# Copied from that commit's generated OpenAPI document, not written by hand.
ORIGINAL_PROPERTIES = {'activity_id': {'format': 'uuid', 'title': 'Activity Id', 'type': 'string'},
 'attempts_count': {'title': 'Attempts Count', 'type': 'integer'},
 'explanation': {'anyOf': [{'type': 'string'}, {'type': 'null'}],
                 'title': 'Explanation'},
 'is_completed': {'title': 'Is Completed', 'type': 'boolean'},
 'is_correct': {'anyOf': [{'type': 'boolean'}, {'type': 'null'}],
                'title': 'Is Correct'},
 'lesson_completion_percentage': {'title': 'Lesson Completion Percentage',
                                  'type': 'integer'},
 'lesson_status': {'$ref': '#/components/schemas/LessonProgressStatus'}}
ORIGINAL_REQUIRED = ['activity_id', 'is_correct', 'is_completed', 'attempts_count', 'explanation', 'lesson_completion_percentage', 'lesson_status']
ORIGINAL_RESPONSE_CODES = ['200', '422']  # before the documented 503

COMPLETE_PATH = "/api/v1/progress/lessons/{lesson_id}/activities/{block_id}/complete"
FRONTEND_TYPES = Path(__file__).resolve().parents[2] / "frontend" / "src" / "api" / "types.ts"


@pytest.fixture(scope="module")
def openapi() -> dict:
    return app.openapi()


@pytest.fixture(scope="module")
def completion_schema(openapi) -> dict:
    return openapi["components"]["schemas"]["ActivityCompletionResponse"]


# --- response compatibility ---------------------------------------------------


def test_every_original_field_is_unchanged(completion_schema):
    for name, original in ORIGINAL_PROPERTIES.items():
        assert completion_schema["properties"][name] == original, name


def test_the_only_new_field_is_xp(completion_schema):
    assert set(completion_schema["properties"]) - set(ORIGINAL_PROPERTIES) == {"xp"}
    assert completion_schema["properties"]["xp"] == {"$ref": "#/components/schemas/XpAwardInfo"}


def test_the_original_fields_are_all_still_required(completion_schema):
    assert set(ORIGINAL_REQUIRED) <= set(completion_schema["required"])
    assert set(completion_schema["required"]) - set(ORIGINAL_REQUIRED) == {"xp"}


def test_the_route_keeps_its_path_method_and_success_response(openapi):
    post = openapi["paths"][COMPLETE_PATH]["post"]

    assert set(ORIGINAL_RESPONSE_CODES) <= set(post["responses"])
    assert set(post["responses"]) - set(ORIGINAL_RESPONSE_CODES) == {"503"}
    assert post["responses"]["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/ActivityCompletionResponse"
    }


def test_the_request_still_rejects_unknown_fields_so_no_amount_can_be_sent(openapi):
    request = openapi["components"]["schemas"]["CompleteActivityRequest"]

    assert set(request["properties"]) == {"answer"}
    assert request["additionalProperties"] is False


def test_the_frontend_type_only_uses_fields_the_backend_still_sends(completion_schema):
    """frontend/src/api/types.ts ActivityCompletion must stay a subset."""
    if not FRONTEND_TYPES.exists():
        pytest.skip("the frontend is not checked out next to the backend")
    source = FRONTEND_TYPES.read_text()
    block = re.search(r"export interface ActivityCompletion \{(.*?)\n\}", source, re.S).group(1)
    fields = set(re.findall(r"^\s*(\w+)\??:", block, re.M))

    assert fields, "could not read the interface"
    assert fields <= set(completion_schema["properties"])
    assert fields - {"xp"} == set(ORIGINAL_PROPERTIES)  # and it lists every original field; `xp` is the one added field


# --- the reward is chosen by the backend ----------------------------------------


def test_a_text_activity_pays_the_text_reward():
    assert reward_for_activity(ContentBlockType.TEXT, None) is XpReward.TEXT_ACTIVITY
    assert reward_for_activity(ContentBlockType.TEXT, "anything") is XpReward.TEXT_ACTIVITY


def test_a_multiple_choice_activity_pays_the_question_reward():
    reward = reward_for_activity(ContentBlockType.INTERACTIVE, "multiple_choice")
    assert reward is XpReward.MULTIPLE_CHOICE_ACTIVITY


@pytest.mark.parametrize("interaction", [None, "", "drag_and_drop", "Multiple_Choice"])
def test_an_unsupported_interaction_has_no_reward(interaction):
    with pytest.raises(ValueError):
        reward_for_activity(ContentBlockType.INTERACTIVE, interaction)


@pytest.mark.parametrize(
    "block_type", [t for t in ContentBlockType if t not in (ContentBlockType.TEXT, ContentBlockType.INTERACTIVE)]
)
def test_block_types_that_cannot_be_completed_have_no_reward(block_type):
    with pytest.raises(ValueError):
        reward_for_activity(block_type, "multiple_choice")


def test_the_reward_amounts_are_the_approved_ones():
    assert reward_for_activity(ContentBlockType.TEXT, None).amount == 5
    assert reward_for_activity(ContentBlockType.INTERACTIVE, "multiple_choice").amount == 10
    assert XpReward.LESSON_COMPLETE.amount == 25


# --- database error translation (no database needed) ----------------------------


class FakeDriverError(Exception):
    def __init__(self, sqlstate: str | None, text: str = "driver detail"):
        super().__init__(text)
        self.sqlstate = sqlstate


SECRET = "SELECT password FROM users WHERE token='hunter2' at 127.0.0.1"


def operational(sqlstate: str | None) -> OperationalError:
    return OperationalError(SECRET, {"p": "hunter2"}, FakeDriverError(sqlstate, SECRET))


def test_the_lock_timeout_is_recognised_by_its_sqlstate_only():
    assert progress.is_lock_timeout(operational("55P03")) is True
    assert progress.is_lock_timeout(operational("40P01")) is False  # deadlock, a different error
    assert progress.is_lock_timeout(operational(None)) is False
    assert progress.is_lock_timeout(RuntimeError("55P03")) is False
    assert progress.LOCK_NOT_AVAILABLE == "55P03"


def test_the_documented_timeout_matches_the_constant_the_service_uses():
    assert xp.XP_LOCK_TIMEOUT == "10s"


@pytest.mark.parametrize("sqlstate", ["55P03", "40P01", "40001", "08006", None])
def test_transient_errors_roll_back_and_become_the_retryable_503(sqlstate):
    db = MagicMock()

    error = progress.translate_write_error(db, operational(sqlstate), "record activity progress")

    db.rollback.assert_called_once()
    assert error.status_code == 503
    assert error.detail == progress.XP_UNAVAILABLE_DETAIL
    assert error.headers == {"Retry-After": progress.XP_RETRY_AFTER_SECONDS}


@pytest.mark.parametrize(
    "raised",
    [
        IntegrityError(SECRET, {"p": "hunter2"}, FakeDriverError("23505")),
        SQLAlchemyError(SECRET),
    ],
)
def test_other_database_errors_roll_back_and_become_a_fixed_500(raised):
    db = MagicMock()

    error = progress.translate_write_error(db, raised, "record activity progress")

    db.rollback.assert_called_once()
    assert error.status_code == 500
    assert error.detail == "Unable to record activity progress."
    assert not error.headers  # a retry would fail the same way, so no Retry-After


@pytest.mark.parametrize("raised", [operational("55P03"), operational("08006"), IntegrityError(SECRET, {}, FakeDriverError("23505"))])
def test_no_error_ever_carries_database_details(raised):
    error = progress.translate_write_error(MagicMock(), raised, "record activity progress")

    text = f"{error.detail} {error.headers}"
    for fragment in ("SELECT", "password", "hunter2", "127.0.0.1", "users", "driver detail", "55P03"):
        assert fragment not in text


def test_a_failing_rollback_does_not_hide_the_original_translation():
    db = MagicMock()
    db.rollback.side_effect = OperationalError("ROLLBACK", {}, FakeDriverError(None))

    error = progress.translate_write_error(db, operational("55P03"), "record activity progress")

    assert error.status_code == 503


# --- the retryable 503 says nothing about XP or about what was saved -------------


def test_the_retryable_503_wording_is_neutral():
    detail = progress.XP_UNAVAILABLE_DETAIL

    assert detail == "The service is temporarily unavailable. Please try again shortly."
    lowered = detail.lower()
    for word in ("xp", "saved", "nothing", "lost", "rolled", "recorded", "progress"):
        assert word not in lowered, word


def test_the_503_description_does_not_claim_that_nothing_was_saved():
    """A failure while committing leaves the outcome uncertain, so the
    documented 503 must not promise that nothing was saved."""
    description = progress.XP_WRITE_RESPONSES[503]["description"].lower()

    assert "nothing was saved" not in description
    assert "not saved" not in description
    assert "confirmed" in description  # says the outcome could not be confirmed
    assert "retry" in description and "idempotent" in description
    # The published OpenAPI document carries the same text on both write routes.
    document = app.openapi()["paths"]
    for path in (
        "/api/v1/progress/lessons/{lesson_id}/activities/{block_id}/complete",
        "/api/v1/assessments/{assessment_id}/submit",
    ):
        assert document[path]["post"]["responses"]["503"]["description"].lower() == description

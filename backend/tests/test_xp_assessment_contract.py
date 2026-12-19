"""The assessment-submission API contract (Step 8). No database needed.

Keeps the result additive: every field that existed at commit d5b0980 is
unchanged, the only new field is ``xp``, and the frontend's AssessmentResult
type stays a subset of what the backend sends.
"""

import re
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError, OperationalError

from app.api.routes import progress
from app.main import app
from app.schemas.xp import AssessmentXpInfo, XpAwardInfo
from app.services import xp

# AssessmentResultResponse exactly as it was at commit d5b0980, copied from that
# commit's generated OpenAPI document, not written by hand.
ORIGINAL_PROPERTIES = {
    "answers": {"items": {"$ref": "#/components/schemas/AnswerResult"}, "title": "Answers", "type": "array"},
    "assessment_id": {"format": "uuid", "title": "Assessment Id", "type": "string"},
    "attempt_id": {"format": "uuid", "title": "Attempt Id", "type": "string"},
    "earned_points": {"title": "Earned Points", "type": "integer"},
    "passed": {"title": "Passed", "type": "boolean"},
    "score": {"title": "Score", "type": "number"},
    "submitted_at": {"format": "date-time", "title": "Submitted At", "type": "string"},
    "total_points": {"title": "Total Points", "type": "integer"},
}
ORIGINAL_REQUIRED = [
    "attempt_id", "assessment_id", "score", "total_points", "earned_points",
    "passed", "submitted_at", "answers",
]
ORIGINAL_RESPONSE_CODES = ["200", "422"]  # before the documented 503

SUBMIT_PATH = "/api/v1/assessments/{assessment_id}/submit"
FRONTEND_TYPES = Path(__file__).resolve().parents[2] / "frontend" / "src" / "api" / "types.ts"


@pytest.fixture(scope="module")
def openapi() -> dict:
    return app.openapi()


@pytest.fixture(scope="module")
def result_schema(openapi) -> dict:
    return openapi["components"]["schemas"]["AssessmentResultResponse"]


# --- response compatibility ---------------------------------------------------


def test_every_original_field_is_unchanged(result_schema):
    for name, original in ORIGINAL_PROPERTIES.items():
        assert result_schema["properties"][name] == original, name


def test_the_only_new_field_is_xp(result_schema):
    assert set(result_schema["properties"]) - set(ORIGINAL_PROPERTIES) == {"xp"}
    assert result_schema["properties"]["xp"] == {"$ref": "#/components/schemas/AssessmentXpInfo"}


def test_the_original_fields_are_all_still_required(result_schema):
    assert set(ORIGINAL_REQUIRED) <= set(result_schema["required"])
    assert set(result_schema["required"]) - set(ORIGINAL_REQUIRED) == {"xp"}


def test_the_route_keeps_its_path_method_and_success_response(openapi):
    post = openapi["paths"][SUBMIT_PATH]["post"]

    assert set(ORIGINAL_RESPONSE_CODES) <= set(post["responses"])
    assert set(post["responses"]) - set(ORIGINAL_RESPONSE_CODES) == {"503"}
    assert post["responses"]["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/AssessmentResultResponse"
    }


def test_the_submission_request_is_unchanged(openapi):
    """No XP-related input exists. (Unknown fields are ignored, never read.)"""
    submission = openapi["components"]["schemas"]["AssessmentSubmission"]
    assert set(submission["properties"]) == {"answers"}


def test_the_xp_block_extends_the_approved_xp_award_info(openapi):
    info = openapi["components"]["schemas"]["AssessmentXpInfo"]
    base = openapi["components"]["schemas"]["XpAwardInfo"]

    assert set(info["properties"]) - set(base["properties"]) == {
        "attempt_number",
        "xp_eligible",
        "xp_eligible_attempts",
    }
    for name, definition in base["properties"].items():
        assert info["properties"][name] == definition, name  # nothing redefined
    assert set(info["required"]) >= set(base["required"])


def test_the_activity_response_block_is_not_changed_by_step_8(openapi):
    """Step 7's xp block must stay exactly XpAwardInfo."""
    activity = openapi["components"]["schemas"]["ActivityCompletionResponse"]
    assert activity["properties"]["xp"] == {"$ref": "#/components/schemas/XpAwardInfo"}


def test_the_frontend_type_only_uses_fields_the_backend_still_sends(result_schema):
    """frontend/src/api/types.ts AssessmentResult must stay a subset."""
    if not FRONTEND_TYPES.exists():
        pytest.skip("the frontend is not checked out next to the backend")
    source = FRONTEND_TYPES.read_text()
    block = re.search(r"export interface AssessmentResult \{(.*?)\n\}", source, re.S).group(1)
    fields = set(re.findall(r"^\s*(\w+)\??:", block, re.M))

    assert fields, "could not read the interface"
    assert fields <= set(result_schema["properties"])
    assert fields - {"xp"} == set(ORIGINAL_PROPERTIES)  # and it lists every original field; `xp` is the one added field


# --- the xp block's own validation -------------------------------------------------


def info(**changes) -> dict:
    values = dict(
        awarded=50, awards=[{"source_type": "assessment", "amount": 50}], total_xp=50,
        level_before=1, level_after=1, leveled_up=False,
        attempt_number=1, xp_eligible=True, xp_eligible_attempts=3,
    )
    values.update(changes)
    return values


def test_a_valid_block_is_accepted():
    block = AssessmentXpInfo(**info())
    assert isinstance(block, XpAwardInfo)  # a client reading XpAwardInfo fields keeps working


@pytest.mark.parametrize(
    "changes",
    [{"attempt_number": 0}, {"attempt_number": -1}, {"xp_eligible_attempts": 0}, {"awarded": -1}],
)
def test_impossible_values_are_rejected(changes):
    with pytest.raises(ValidationError):
        AssessmentXpInfo(**info(**changes))


@pytest.mark.parametrize("missing", ["attempt_number", "xp_eligible", "xp_eligible_attempts"])
def test_the_extra_fields_are_required(missing):
    values = info()
    del values[missing]
    with pytest.raises(ValidationError):
        AssessmentXpInfo(**values)


# --- the route's error translation keeps the route's own 500 text ----------------------------


def fake_db() -> MagicMock:
    return MagicMock()


def test_a_busy_lock_gives_the_documented_503():
    error = OperationalError("stmt", {}, MagicMock(sqlstate="55P03"))
    result = progress.translate_write_error(fake_db(), error, "submit assessment", detail="Unable to submit assessment")

    assert result.status_code == 503
    assert result.detail == progress.XP_UNAVAILABLE_DETAIL
    assert result.headers["Retry-After"] == progress.XP_RETRY_AFTER_SECONDS


def test_another_database_error_keeps_the_original_500_text_without_a_full_stop():
    error = IntegrityError("SELECT secret FROM t", {"p": 1}, Exception("duplicate key"))
    db = fake_db()
    result = progress.translate_write_error(db, error, "submit assessment", detail="Unable to submit assessment")

    assert result.status_code == 500
    assert result.detail == "Unable to submit assessment"
    db.rollback.assert_called_once()


def test_without_a_detail_the_generic_500_text_is_unchanged():
    error = IntegrityError("stmt", {}, Exception("x"))
    result = progress.translate_write_error(fake_db(), error, "record activity progress")
    assert result.detail == "Unable to record activity progress."


def test_the_attempt_limit_is_exposed_from_one_place():
    assert xp.XP_ELIGIBLE_ATTEMPTS == 3

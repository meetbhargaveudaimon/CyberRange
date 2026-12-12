"""The seeded journey, read through the public API (needs a *_test database)."""

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import SessionLocal
from app.main import app
from app.models.assessment import Assessment
from app.models.learning import Lesson
from app.services.seed_all import seed_all

pytestmark = pytest.mark.db


@pytest.fixture
def client(clean_db):
    seed_all()
    return TestClient(app)


def learner_headers(client: TestClient) -> dict[str, str]:
    credentials = {
        "full_name": "Test Learner",
        "email": "learner@example.com",
        "password": "a-long-test-password",
    }

    assert client.post("/api/v1/auth/register", json=credentials).status_code == 201

    response = client.post(
        "/api/v1/auth/login",
        json={"email": credentials["email"], "password": credentials["password"]},
    )

    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_learning_paths_endpoint_returns_the_seeded_paths(client):
    response = client.get("/api/v1/learning-paths/")

    assert response.status_code == 200
    slugs = {path["slug"] for path in response.json()}
    assert {"ethical-hacking", "defensive-security"} <= slugs


def test_path_detail_lists_the_demo_course_and_modules(client):
    paths = client.get("/api/v1/learning-paths/").json()
    path_id = next(p["id"] for p in paths if p["slug"] == "ethical-hacking")

    detail = client.get(f"/api/v1/learning-paths/{path_id}").json()
    foundations = next(
        course
        for course in detail["courses"]
        if course["slug"] == "cybersecurity-foundations"
    )
    titles = {module["title"] for module in foundations["modules"]}

    assert {"Computer Fundamentals", "Networking Fundamentals"} <= titles


def test_every_lesson_is_served_with_three_variants_and_no_answers(client):
    with SessionLocal() as db:
        lesson_ids = [str(i) for i in db.scalars(select(Lesson.id)).all()]

    assert len(lesson_ids) == 6

    for lesson_id in lesson_ids:
        response = client.get(f"/api/v1/lessons/{lesson_id}")

        assert response.status_code == 200
        variants = response.json()["variants"]
        assert [v["level"] for v in variants] == [
            "beginner",
            "intermediate",
            "advanced",
        ]

        for variant in variants:
            assert len(variant["content_blocks"]) == 3

            for block in variant["content_blocks"]:
                if block["block_type"] == "interactive":
                    assert "correct_answer" not in block["content"]
                    assert "explanation" not in block["content"]


def test_a_learner_can_fetch_each_seeded_assessment_without_answers(client):
    headers = learner_headers(client)

    with SessionLocal() as db:
        assessment_ids = [str(i) for i in db.scalars(select(Assessment.id)).all()]

    assert len(assessment_ids) == 2

    for assessment_id in assessment_ids:
        response = client.get(f"/api/v1/assessments/{assessment_id}", headers=headers)

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "published"
        assert len(body["questions"]) == 5

        raw = json.dumps(body)
        assert "is_correct" not in raw
        assert "explanation" not in raw


def test_assessments_require_authentication(client):
    with SessionLocal() as db:
        assessment_id = db.scalars(select(Assessment.id)).first()

    assert client.get(f"/api/v1/assessments/{assessment_id}").status_code == 401

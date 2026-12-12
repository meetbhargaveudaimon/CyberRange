"""Checks on the seed data itself. No database is needed."""

import pytest

from app.models.lesson_content import ContentBlockType, ContentLevel
from app.services.seed_curriculum import CURRICULUM
from app.services.seed_common import COURSE_SLUG, PATH_SLUG
from app.services.seed_demo_content import DEMO_ASSESSMENTS
from app.services.seed_lessons import LESSONS


def module_titles_in_course() -> set[str]:
    courses = CURRICULUM[PATH_SLUG]
    course = next(item for item in courses if item["slug"] == COURSE_SLUG)
    return {title for title, _description, _minutes in course["modules"]}


def lesson_id(entry: dict) -> str:
    return f"{entry['module_title']} / {entry['lesson']['slug']}"


@pytest.mark.parametrize("entry", LESSONS, ids=lesson_id)
def test_lesson_has_all_three_variants_with_valid_blocks(entry):
    assert set(entry["variants"]) == set(ContentLevel)

    for variant in entry["variants"].values():
        blocks = variant["blocks"]
        orders = [block["sequence_order"] for block in blocks]

        assert orders == list(range(1, len(blocks) + 1))
        assert variant["estimated_minutes"] > 0
        assert any(b["block_type"] == ContentBlockType.TEXT for b in blocks)
        assert any(b["block_type"] == ContentBlockType.INTERACTIVE for b in blocks)

        for block in blocks:
            content = block["content"]

            if block["block_type"] == ContentBlockType.TEXT:
                assert content["body"].strip()
            else:
                # The progress route requires exactly this shape.
                options = content["options"]

                assert content["interaction"] == "multiple_choice"
                assert all(isinstance(option, str) for option in options)
                assert len(options) >= 2
                assert len(set(options)) == len(options)
                assert options.count(content["correct_answer"]) == 1
                assert content["question"].strip()
                assert content["explanation"].strip()


def test_lessons_reference_real_modules_and_have_unique_ordering():
    titles = module_titles_in_course()
    seen = {}

    for entry in LESSONS:
        assert entry["module_title"] in titles
        seen.setdefault(entry["module_title"], []).append(entry["lesson"])

    for module_title, lessons in seen.items():
        slugs = [lesson["slug"] for lesson in lessons]
        orders = sorted(lesson["sequence_order"] for lesson in lessons)

        assert len(set(slugs)) == len(slugs), module_title
        assert orders == list(range(1, len(lessons) + 1)), module_title


def test_demo_journey_has_two_modules_with_three_lessons_each():
    counts = {}

    for entry in LESSONS:
        counts[entry["module_title"]] = counts.get(entry["module_title"], 0) + 1

    assert counts == {"Computer Fundamentals": 3, "Networking Fundamentals": 3}


@pytest.mark.parametrize("spec", DEMO_ASSESSMENTS, ids=lambda spec: spec["title"])
def test_assessment_data_follows_the_publish_rules(spec):
    lessons = {
        (entry["module_title"], entry["lesson"]["slug"]) for entry in LESSONS
    }

    assert (spec["module_title"], spec["lesson_slug"]) in lessons
    assert 0 < spec["passing_score"] <= 100
    assert spec["questions"]

    for question in spec["questions"]:
        options = question["options"]

        assert len(options) >= 2
        assert len(set(options)) == len(options)
        assert options.count(question["correct"]) == 1
        assert question["explanation"].strip()
        assert question["points"] >= 1


def test_each_demo_module_has_one_assessment_on_its_last_lesson():
    last_lesson = {}

    for entry in LESSONS:
        module = entry["module_title"]
        order = entry["lesson"]["sequence_order"]

        if module not in last_lesson or order > last_lesson[module][0]:
            last_lesson[module] = (order, entry["lesson"]["slug"])

    attached = {spec["module_title"]: spec["lesson_slug"] for spec in DEMO_ASSESSMENTS}

    assert attached == {module: slug for module, (_o, slug) in last_lesson.items()}


# --- Accuracy corrections requested in review ------------------------------
# These pin the corrected wording so it cannot quietly regress.


def block_text(slug: str, level: ContentLevel, order: int) -> str:
    """Return all the words of one block, lower-cased, for wording checks."""
    entry = next(item for item in LESSONS if item["lesson"]["slug"] == slug)
    block = entry["variants"][level]["blocks"][order - 1]

    return " ".join(
        str(part) for part in _flatten(block["content"])
    ).lower()


def _flatten(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from _flatten(item)
    elif isinstance(value, list):
        for item in value:
            yield from _flatten(item)
    else:
        yield value


def test_udp_is_not_described_as_simply_faster():
    words = block_text("tcp-udp-http-and-https", ContentLevel.BEGINNER, 1)

    assert "it is faster" not in words
    assert "overhead" in words
    assert "checksum" in words
    assert "own reliability" in words


def test_directory_changes_need_write_and_execute_on_the_directory():
    words = block_text(
        "files-users-and-permissions", ContentLevel.INTERMEDIATE, 2
    )

    assert "both write and execute" in words
    assert "write alone is not enough" in words


def test_tls_explains_chain_validation_and_hostname_matching():
    slug = "tcp-udp-http-and-https"
    explanation = block_text(slug, ContentLevel.ADVANCED, 1)
    limits = block_text(slug, ContentLevel.ADVANCED, 2)

    assert "certificate chain" in explanation
    assert "root certificate authority" in explanation
    assert "hostname" in explanation
    assert "private key" in explanation
    # A certificate must not be presented as proof of real-world identity.
    assert "proves its identity" not in explanation
    assert "does not show who runs the site" in limits


def test_beginner_dns_is_not_limited_to_ipv4_translation():
    words = block_text(
        "ip-addresses-ports-and-dns", ContentLevel.BEGINNER, 2
    )

    assert "ipv6" in words
    assert "other information" in words
    assert "name to address" not in words

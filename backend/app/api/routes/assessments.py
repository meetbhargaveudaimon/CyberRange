from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_db, get_current_user, require_roles
from app.api.routes.progress import XP_WRITE_RESPONSES, translate_write_error
from app.models.user import User, UserRole
from app.models.learning import Lesson, Module, Course, LearningPath
from app.models.assessment import (
    Assessment,
    AssessmentQuestion,
    QuestionOption,
    AssessmentAttempt,
    AttemptAnswer,
    AssessmentStatus,
)
from app.schemas.assessments import (
    AssessmentCreate,
    AssessmentResponse,
    AssessmentSubmission,
    AssessmentResultResponse,
    AnswerResult,
    AssessmentAttemptHistoryItem,
    AssessmentAttemptHistoryResponse,
)
from app.schemas.xp import AssessmentXpInfo
from app.services.xp import (
    XP_ELIGIBLE_ATTEMPTS,
    assessment_reward,
    award_info,
    award_xp,
    get_total_xp,
    is_xp_eligible_attempt,
    lock_user_for_xp,
    next_attempt_number,
)

router = APIRouter(
    prefix="/assessments",
    tags=["Assessments"],
)


@router.post(
    "/",
    response_model=AssessmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_assessment(
    assessment_data: AssessmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.INSTRUCTOR, UserRole.ADMIN)),
):
    lesson_statement = (
        select(Lesson)
        .join(Module, Lesson.module_id == Module.id)
        .join(Course, Module.course_id == Course.id)
        .join(LearningPath, Course.learning_path_id == LearningPath.id)
        .where(
            Lesson.id == assessment_data.lesson_id,
            Lesson.is_published.is_(True),
            Module.is_published.is_(True),
            Course.is_published.is_(True),
            LearningPath.is_published.is_(True),
        )
    )

    lesson = db.scalars(lesson_statement).first()

    if lesson is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Published lesson not found",
        )

    assessment = Assessment(
        lesson_id=lesson.id,
        title=assessment_data.title,
        description=assessment_data.description,
        passing_score=assessment_data.passing_score,
        status=AssessmentStatus.DRAFT,
    )

    for question_data in assessment_data.questions:
        question = AssessmentQuestion(
            question_text=question_data.question_text,
            explanation=question_data.explanation,
            points=question_data.points,
            sequence_order=question_data.sequence_order,
        )

        for index, option_data in enumerate(question_data.options):
            option = QuestionOption(
                option_text=option_data.option_text,
                sequence_order=option_data.sequence_order,
                is_correct=(index == question_data.correct_option_index),
            )

            question.options.append(option)

        assessment.questions.append(question)

    try:
        db.add(assessment)
        db.commit()

        assessment_id = assessment.id

        created_assessment = db.scalars(
            select(Assessment)
            .options(
                selectinload(Assessment.questions).selectinload(
                    AssessmentQuestion.options
                )
            )
            .where(Assessment.id == assessment_id)
        ).first()

        return created_assessment

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create assessment",
        )


@router.patch(
    "/{assessment_id}/publish",
)
def publish_assessment(
    assessment_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.INSTRUCTOR, UserRole.ADMIN)),
):
    statement = (
        select(Assessment)
        .options(
            selectinload(Assessment.questions).selectinload(AssessmentQuestion.options)
        )
        .where(Assessment.id == assessment_id)
    )

    assessment = db.scalars(statement).first()

    if assessment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment not found",
        )

    if assessment.status == AssessmentStatus.PUBLISHED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assessment is already published",
        )

    if not assessment.questions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assessment must contain at least one question",
        )

    for question in assessment.questions:
        if len(question.options) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Every question must have at least two options",
            )

        correct_options = [option for option in question.options if option.is_correct]

        if len(correct_options) != 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Every question must have exactly one correct option",
            )

    assessment.status = AssessmentStatus.PUBLISHED
    db.commit()

    return {
        "message": "Assessment published successfully",
        "assessment_id": str(assessment.id),
        "status": assessment.status.value,
    }


@router.get(
    "/my-attempts",
    response_model=AssessmentAttemptHistoryResponse,
)
def get_my_assessment_attempts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        select(AssessmentAttempt, Assessment.title)
        .join(
            Assessment,
            AssessmentAttempt.assessment_id == Assessment.id,
        )
        .where(AssessmentAttempt.user_id == current_user.id)
        .order_by(AssessmentAttempt.submitted_at.desc())
    )

    rows = db.execute(statement).all()

    attempts = [
        AssessmentAttemptHistoryItem(
            attempt_id=attempt.id,
            assessment_id=attempt.assessment_id,
            assessment_title=title,
            score=attempt.score,
            total_points=attempt.total_points,
            earned_points=attempt.earned_points,
            passed=attempt.passed,
            submitted_at=attempt.submitted_at,
        )
        for attempt, title in rows
    ]

    return AssessmentAttemptHistoryResponse(
        attempts=attempts,
        total_attempts=len(attempts),
    )


@router.get(
    "/attempts/{attempt_id}",
    response_model=AssessmentResultResponse,
)
def get_assessment_attempt_details(
    attempt_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 1. Find the attempt belonging to the current user.
    attempt = db.scalars(
        select(AssessmentAttempt).where(
            AssessmentAttempt.id == attempt_id,
            AssessmentAttempt.user_id == current_user.id,
        )
    ).first()

    if attempt is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assessment attempt not found",
        )

    # 2. Retrieve the saved answers and their explanations.
    statement = (
        select(AttemptAnswer, AssessmentQuestion.explanation)
        .join(
            AssessmentQuestion,
            AttemptAnswer.question_id == AssessmentQuestion.id,
        )
        .where(AttemptAnswer.attempt_id == attempt.id)
    )

    rows = db.execute(statement).all()

    # 3. Build the answer review.
    answer_results = [
        AnswerResult(
            question_id=answer.question_id,
            selected_option_id=answer.selected_option_id,
            is_correct=answer.is_correct,
            points_earned=answer.points_earned,
            explanation=explanation,
        )
        for answer, explanation in rows
    ]

    # 4. Return the original attempt result.
    return AssessmentResultResponse(
        attempt_id=attempt.id,
        assessment_id=attempt.assessment_id,
        score=attempt.score,
        total_points=attempt.total_points,
        earned_points=attempt.earned_points,
        passed=attempt.passed,
        submitted_at=attempt.submitted_at,
        answers=answer_results,
    )


@router.get(
    "/{assessment_id}",
    response_model=AssessmentResponse,
)
def get_assessment(
    assessment_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        select(Assessment)
        .options(
            selectinload(Assessment.questions).selectinload(AssessmentQuestion.options)
        )
        .where(
            Assessment.id == assessment_id,
            Assessment.status == AssessmentStatus.PUBLISHED,
        )
    )

    assessment = db.scalars(statement).first()

    if assessment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Published assessment not found",
        )

    return assessment


@router.post(
    "/{assessment_id}/submit",
    response_model=AssessmentResultResponse,
    responses=XP_WRITE_RESPONSES,
)
def submit_assessment(
    assessment_id: UUID,
    submission: AssessmentSubmission,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.LEARNER)),
):
    # Database errors (including the XP lock timeout) become a clean 503/500
    # and nothing from the error reaches the client. See "XP error handling" in
    # app/api/routes/progress.py. The 500 text is the one this route already had.
    try:
        return _submit_assessment(assessment_id, submission, db, current_user)
    except SQLAlchemyError as error:
        raise translate_write_error(
            db, error, "submit assessment", detail="Unable to submit assessment"
        )


def _submit_assessment(
    assessment_id: UUID,
    submission: AssessmentSubmission,
    db: Session,
    current_user: User,
):
    # 1. Retrieve the published assessment and its questions.
    statement = (
        select(Assessment)
        .options(
            selectinload(Assessment.questions).selectinload(AssessmentQuestion.options)
        )
        .where(
            Assessment.id == assessment_id,
            Assessment.status == AssessmentStatus.PUBLISHED,
        )
    )

    assessment = db.scalars(statement).first()

    if assessment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Published assessment not found",
        )

    # 2. Ensure every question is answered exactly once.
    question_map = {question.id: question for question in assessment.questions}

    submitted_question_ids = [answer.question_id for answer in submission.answers]

    if len(submitted_question_ids) != len(set(submitted_question_ids)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Duplicate question answers are not allowed",
        )

    if set(submitted_question_ids) != set(question_map.keys()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Submit exactly one answer for every assessment question",
        )

    # 3. Grade the submitted answers.
    total_points = 0
    earned_points = 0
    answer_results = []
    stored_answers = []

    for submitted_answer in submission.answers:
        question = question_map[submitted_answer.question_id]

        selected_option = next(
            (
                option
                for option in question.options
                if option.id == submitted_answer.selected_option_id
            ),
            None,
        )

        if selected_option is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected option does not belong to this question",
            )

        correct_option = next(
            (option for option in question.options if option.is_correct),
            None,
        )

        if correct_option is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Assessment question has no correct answer configured",
            )

        is_correct = selected_option.id == correct_option.id
        points_earned = question.points if is_correct else 0

        total_points += question.points
        earned_points += points_earned

        stored_answers.append(
            AttemptAnswer(
                question_id=question.id,
                selected_option_id=selected_option.id,
                is_correct=is_correct,
                points_earned=points_earned,
            )
        )

        answer_results.append(
            AnswerResult(
                question_id=question.id,
                selected_option_id=selected_option.id,
                is_correct=is_correct,
                points_earned=points_earned,
                explanation=question.explanation,
            )
        )

    # 4. Calculate score and pass/fail.
    score = (earned_points / total_points) * 100 if total_points > 0 else 0

    passed = score >= assessment.passing_score

    # 5. Create and store the attempt.
    attempt = AssessmentAttempt(
        assessment_id=assessment.id,
        user_id=current_user.id,
        score=score,
        total_points=total_points,
        earned_points=earned_points,
        passed=passed,
        submitted_at=datetime.now(timezone.utc),
        answers=stored_answers,
    )

    try:
        # 6. XP. Everything below is one transaction. The learner's user-row
        # lock is taken first, so this learner's submissions take turns: the
        # attempt number is counted after the lock, and no two submissions can
        # get the same number or both be paid. (Lock order: a submission
        # takes only this lock, so it cannot deadlock with lesson progress.)
        lock_user_for_xp(db, current_user.id)
        attempt_number = next_attempt_number(db, current_user.id, assessment.id)
        total_before = get_total_xp(db, current_user.id)

        db.add(attempt)
        db.flush()

        # The reward comes from the server's rules, never from the request: a
        # pass among the first XP_ELIGIBLE_ATTEMPTS attempts. The ledger pays
        # it once per learner and assessment (award_xp returns None if paid).
        paid = []
        reward = assessment_reward(attempt_number, passed)
        if reward is not None:
            entry = award_xp(db, current_user.id, reward, assessment.id)
            if entry is not None:
                paid.append(entry)

        base_info = award_info(total_before, paid)
        xp_info = AssessmentXpInfo(
            **base_info.model_dump(),
            attempt_number=attempt_number,
            xp_eligible=is_xp_eligible_attempt(attempt_number),
            xp_eligible_attempts=XP_ELIGIBLE_ATTEMPTS,
        )

        # The response is built BEFORE the commit and nothing touches the
        # database afterwards, so a failure after a successful commit can
        # never be reported as "nothing was saved".
        result = AssessmentResultResponse(
            attempt_id=attempt.id,
            assessment_id=assessment.id,
            score=score,
            total_points=total_points,
            earned_points=earned_points,
            passed=passed,
            submitted_at=attempt.submitted_at,
            answers=answer_results,
            xp=xp_info,
        )

        db.commit()

        return result

    except SQLAlchemyError:
        # Rolled back and translated by submit_assessment().
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to submit assessment",
        )

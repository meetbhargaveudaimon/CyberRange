from app.db.session import Base

from app.models.user import User

from app.models.learning import (
    LearningPath,
    LearningPathKind,
    Course,
    Module,
    ModuleKind,
    Lesson,
)

from app.models.curriculum import (
    LearningPathCourse,
    CoursePathRole,
    Skill,
    SkillKind,
    SkillEvidenceMode,
    SkillPrerequisite,
    SkillPrerequisiteStrength,
    ModuleSkill,
    ModuleSkillRelation,
    LearnerProfile,
    OnboardingStatus,
    DiagnosticStatus,
    LearnerPathInterest,
    PathInterestState,
    StartMode,
)

from app.models.lesson_content import (
    LessonVariant,
    LessonContentBlock,
)

from app.models.assessment import (
    Assessment,
    AssessmentQuestion,
    QuestionOption,
    AssessmentAttempt,
    AttemptAnswer,
)

from app.models.progress import (
    LessonProgress,
    LessonProgressStatus,
    LessonActivityProgress,
)

from app.models.xp import (
    XpAward,
    XpSourceType,
)

__all__ = [
    "Base",
    "User",
    "LearningPath",
    "LearningPathKind",
    "Course",
    "Module",
    "ModuleKind",
    "Lesson",
    "LearningPathCourse",
    "CoursePathRole",
    "Skill",
    "SkillKind",
    "SkillEvidenceMode",
    "SkillPrerequisite",
    "SkillPrerequisiteStrength",
    "ModuleSkill",
    "ModuleSkillRelation",
    "LearnerProfile",
    "OnboardingStatus",
    "DiagnosticStatus",
    "LearnerPathInterest",
    "PathInterestState",
    "StartMode",
    "LessonVariant",
    "LessonContentBlock",
    "Assessment",
    "AssessmentQuestion",
    "QuestionOption",
    "AssessmentAttempt",
    "AttemptAnswer",
    "LessonProgress",
    "LessonActivityProgress",
    "LessonProgressStatus",
    "XpAward",
    "XpSourceType",
]

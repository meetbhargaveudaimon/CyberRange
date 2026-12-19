/**
 * TypeScript shapes of the backend's JSON, copied from backend/app/schemas/* and the
 * learning-paths route. If the backend changes, change these first and let the compiler
 * show every page that needs updating.
 *
 * UUIDs and datetimes arrive as strings.
 */

export type Uuid = string;
/** ISO 8601, for example "2026-11-28T10:15:00.123456Z". */
export type IsoDateTime = string;

// ---- Shared enums (backend models) ---------------------------------------------------------

export type UserRole = 'learner' | 'instructor' | 'admin';
export type ContentLevel = 'beginner' | 'intermediate' | 'advanced';
export type LearningPathLevel = 'beginner' | 'intermediate' | 'advanced';
export type ContentBlockType = 'text' | 'code' | 'image' | 'video' | 'interactive' | 'terminal' | 'callout';
export type LessonProgressStatus = 'not_started' | 'in_progress' | 'completed';
export type AssessmentStatus = 'draft' | 'published';

// ---- Auth and users (schemas/auth.py) ------------------------------------------------------

export interface RegisterRequest { full_name: string; email: string; password: string }
export interface LoginRequest { email: string; password: string }

export interface UserResponse {
  id: Uuid;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: IsoDateTime;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: UserResponse;
}

// ---- Admin (schemas/admin.py) --------------------------------------------------------------
// Note: the admin list does not include created_at, and its id is a plain string.

export interface AdminUserResponse {
  id: string;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
}
export interface UserRoleUpdate { role: UserRole }
export interface UserStatusUpdate { is_active: boolean }

// ---- Learning paths (api/routes/learning.py, plain dicts) ----------------------------------

export interface LearningPathSummary {
  id: Uuid;
  title: string;
  slug: string;
  description: string;
  level: LearningPathLevel;
  estimated_hours: number;
}

export interface ModuleSummary {
  id: Uuid;
  title: string;
  description: string;
  sequence_order: number;
  estimated_minutes: number;
}

export interface CourseSummary {
  id: Uuid;
  title: string;
  slug: string;
  description: string;
  sequence_order: number;
  modules: ModuleSummary[];
}

export interface LearningPathDetail extends LearningPathSummary {
  courses: CourseSummary[];
}

// ---- Lessons (schemas/lessons.py) ----------------------------------------------------------

export interface LessonContentBlock {
  id: Uuid;
  block_type: ContentBlockType;
  title: string | null;
  /** Shape depends on block_type; the lesson player (Phase 5) narrows it. */
  content: Record<string, unknown>;
  sequence_order: number;
}

export interface LessonVariant {
  id: Uuid;
  level: ContentLevel;
  estimated_minutes: number;
  content_blocks: LessonContentBlock[];
}

export interface HierarchyRef { id: Uuid; title: string }

export interface LessonResponse {
  id: Uuid;
  title: string;
  slug: string;
  short_description: string;
  estimated_minutes: number;
  module: HierarchyRef;
  course: HierarchyRef;
  learning_path: HierarchyRef;
  variants: LessonVariant[];
}

// ---- Progress (schemas/progress.py) --------------------------------------------------------

export interface StartLessonRequest { level: ContentLevel }
/** The backend rejects unknown fields, so send only `answer`. */
export interface CompleteActivityRequest { answer?: string }

export interface LessonProgress {
  id: Uuid;
  lesson_id: Uuid;
  selected_variant_id: Uuid | null;
  status: LessonProgressStatus;
  completion_percentage: number;
  started_at: IsoDateTime | null;
  last_activity_at: IsoDateTime | null;
  completed_at: IsoDateTime | null;
  created_at: IsoDateTime;
  updated_at: IsoDateTime;
}

export interface LessonProgressSummary {
  total_lessons: number;
  not_started: number;
  in_progress: number;
  completed: number;
  average_completion_percentage: number;
}

export interface ActivityCompletion {
  activity_id: Uuid;
  /** null for activities with no right or wrong answer (plain text blocks). */
  is_correct: boolean | null;
  is_completed: boolean;
  attempts_count: number;
  explanation: string | null;
  lesson_completion_percentage: number;
  lesson_status: LessonProgressStatus;
  /** What this request earned. Read by nothing yet: awards are re-fetched from GET /progress/xp. */
  xp: XpAwardInfo;
}

// ---- Assessments (schemas/assessments.py) --------------------------------------------------

export interface QuestionOption { id: Uuid; option_text: string; sequence_order: number }

export interface AssessmentQuestion {
  id: Uuid;
  question_text: string;
  points: number;
  sequence_order: number;
  /** The correct option is never included. */
  options: QuestionOption[];
}

export interface Assessment {
  id: Uuid;
  lesson_id: Uuid;
  title: string;
  description: string | null;
  passing_score: number;
  status: AssessmentStatus;
  questions: AssessmentQuestion[];
}

export interface AnswerSubmission { question_id: Uuid; selected_option_id: Uuid }
export interface AssessmentSubmission { answers: AnswerSubmission[] }

export interface AnswerResult {
  question_id: Uuid;
  selected_option_id: Uuid | null;
  is_correct: boolean;
  points_earned: number;
  explanation: string | null;
}

export interface AssessmentResult {
  attempt_id: Uuid;
  assessment_id: Uuid;
  score: number;
  total_points: number;
  earned_points: number;
  passed: boolean;
  submitted_at: IsoDateTime;
  answers: AnswerResult[];
  /** What this attempt earned, and whether it was one of the XP-eligible attempts. */
  xp: AssessmentXpInfo;
}

export interface AssessmentAttemptHistoryItem {
  attempt_id: Uuid;
  assessment_id: Uuid;
  assessment_title: string;
  score: number;
  total_points: number;
  earned_points: number;
  passed: boolean;
  submitted_at: IsoDateTime;
}

export interface AssessmentAttemptHistory {
  attempts: AssessmentAttemptHistoryItem[];
  total_attempts: number;
}

// ---- XP, levels, streaks (schemas/xp.py, routes/progress.py) -------------------------------

export type XpSourceType = 'activity' | 'lesson' | 'assessment';

/** One award that was just paid. */
export interface XpAwardEntry { source_type: XpSourceType; amount: number }

/** The `xp` block of an activity-completion response. `awarded` is 0 for a repeat or an unrewarded answer. */
export interface XpAwardInfo {
  awarded: number;
  awards: XpAwardEntry[];
  total_xp: number;
  level_before: number;
  level_after: number;
  leveled_up: boolean;
}

/** The `xp` block of an assessment result. The eligible-attempts limit comes from the server. */
export interface AssessmentXpInfo extends XpAwardInfo {
  attempt_number: number;
  xp_eligible: boolean;
  xp_eligible_attempts: number;
}

/**
 * GET /progress/xp. Everything is calculated on the server from the XP ledger.
 * Rank names are not part of it: they are presentation, derived from `level` in the frontend.
 */
export interface XpSummary {
  total_xp: number;
  level: number;
  level_start_xp: number;
  next_level_xp: number;
  xp_into_level: number;
  xp_to_next_level: number;
  daily_goal_xp: number;
  today_xp: number;
  goal_met: boolean;
  /** Consecutive days with any XP, ending today or (if nothing earned yet today) yesterday. */
  streak_days: number;
  /** The zone the server uses for "today" and the streak, for example "Asia/Kolkata". */
  day_timezone: string;
}

/** One past award with a readable label. */
export interface XpHistoryItem {
  source_type: XpSourceType;
  amount: number;
  label: string;
  created_at: IsoDateTime;
}

/** GET /progress/xp/history, newest first. */
export interface XpHistory { awards: XpHistoryItem[] }

// ---- Health (main.py) ----------------------------------------------------------------------

export interface HealthResponse { status: string; service: string }
export interface DatabaseHealthResponse { status: string; database: string }

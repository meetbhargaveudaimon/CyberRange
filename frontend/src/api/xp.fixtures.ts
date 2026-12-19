import type { XpHistory, XpSummary } from './types';

/**
 * Response bodies for GET /progress/xp and GET /progress/xp/history, produced by serialising the
 * backend's own pydantic classes (app/schemas/xp.py with app/services/xp.py level_progress), not typed by hand.
 * Field names, types, key order and the datetime format therefore match what the server sends.
 * The numbers and the titles in the history labels are illustrative; the "<Noun>: <title>" label
 * format is the one get_xp_history builds. If the backend schema changes, these stop compiling or
 * stop parsing, which is the point.
 */

export const XP_FRESH_LEARNER: XpSummary = {
  "total_xp": 0,
  "level": 1,
  "level_start_xp": 0,
  "next_level_xp": 100,
  "xp_into_level": 0,
  "xp_to_next_level": 100,
  "daily_goal_xp": 50,
  "today_xp": 0,
  "goal_met": false,
  "streak_days": 0,
  "day_timezone": "Asia/Kolkata"
};

export const XP_ACTIVE_TODAY: XpSummary = {
  "total_xp": 130,
  "level": 2,
  "level_start_xp": 100,
  "next_level_xp": 300,
  "xp_into_level": 30,
  "xp_to_next_level": 170,
  "daily_goal_xp": 50,
  "today_xp": 25,
  "goal_met": false,
  "streak_days": 3,
  "day_timezone": "Asia/Kolkata"
};

export const XP_STREAK_AT_RISK: XpSummary = {
  "total_xp": 130,
  "level": 2,
  "level_start_xp": 100,
  "next_level_xp": 300,
  "xp_into_level": 30,
  "xp_to_next_level": 170,
  "daily_goal_xp": 50,
  "today_xp": 0,
  "goal_met": false,
  "streak_days": 3,
  "day_timezone": "Asia/Kolkata"
};

export const XP_GOAL_MET: XpSummary = {
  "total_xp": 160,
  "level": 2,
  "level_start_xp": 100,
  "next_level_xp": 300,
  "xp_into_level": 60,
  "xp_to_next_level": 140,
  "daily_goal_xp": 50,
  "today_xp": 60,
  "goal_met": true,
  "streak_days": 4,
  "day_timezone": "Asia/Kolkata"
};

export const XP_HISTORY: XpHistory = {
  "awards": [
    {
      "source_type": "assessment",
      "amount": 50,
      "label": "Assessment: Example quiz",
      "created_at": "2026-12-15T09:30:05.123456Z"
    },
    {
      "source_type": "lesson",
      "amount": 25,
      "label": "Lesson: Example lesson",
      "created_at": "2026-12-15T09:10:00Z"
    },
    {
      "source_type": "activity",
      "amount": 10,
      "label": "Activity: Example activity",
      "created_at": "2026-12-14T18:02:44.987654Z"
    }
  ]
};

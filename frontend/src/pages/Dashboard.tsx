import { Link } from "react-router-dom";
import { ArrowRight, Check, Circle, Flame } from "lucide-react";
import { ProgressBar, PageHeader } from "../components/ui";
import {
  DailyGoal,
  RankBadge,
  StepProgress,
  WeekRow,
  XpTag,
} from "../components/game";
import SkillPreview from "../components/SkillPreview";
import { useAuth } from "../context/auth";
import { resolveSkills } from "../lib/skills";
import {
  resolveRoadmap,
  flatModules,
  nextUp,
  overallProgress,
  activityProgress,
} from "../lib/progress";
import { useGame } from "../context/game";
import { levelFor, nextRank, rankFor, DAILY_GOAL } from "../lib/game";
import { BADGES, isEarned } from "../lib/badges";

export default function Dashboard() {
  const g = useGame();
  const { user: authUser } = useAuth();
  const firstName = authUser?.full_name?.trim().split(/\s+/)[0] ?? "Learner";
  const lv = levelFor(g.xp);
  const rank = rankFor(lv.level);
  const upcoming = nextRank(lv.level);
  const map = resolveRoadmap(g.done);
  const modules = flatModules(map);
  const done = modules.filter((m) => m.status === "Completed").length;
  const next = nextUp(map);
  const steps = next ? activityProgress(next, g.done) : null;
  const cta =
    steps?.next?.cta ??
    (next?.to?.includes("labs") ? "Open lab" : "Continue lesson");
  const ctaTo = steps?.next?.to ?? next?.to ?? "/app/roadmap";
  const skills = resolveSkills(g.done, g.solved);
  const corePick = ["Networking", "Linux", "Security Fundamentals"].map(
    (c) => skills.find((x) => x.category === c)!.skills[0],
  );
  const atRisk = g.todayXp === 0 && g.streak > 0;

  const quests = [
    ...(next
      ? [
          {
            id: next.completesWith!,
            label: `${cta}: ${steps?.next?.label ?? next.title}`,
            xp: next.xp ?? 40,
            to: ctaTo,
            done: false,
          },
        ]
      : []),
    {
      id: "flag:c2",
      label: "Capture the Port Detective flag",
      xp: 75,
      to: "/app/ctf",
      done: g.solved.includes("c2"),
    },
    ...(next?.completesWith !== "lab:linux-basics"
      ? [
          {
            id: "lab:linux-basics",
            label: "Complete the Linux Basics lab",
            xp: 80,
            to: "/app/labs/linux-basics",
            done: g.done.includes("lab:linux-basics"),
          },
        ]
      : []),
  ];

  // Quickest way to finish the daily goal: the smallest open quest that covers what is left, else the biggest one.
  const left = Math.max(DAILY_GOAL - g.todayXp, 0);
  const open = quests.filter((q) => !q.done).sort((a, b) => a.xp - b.xp);
  const pick = open.find((q) => q.xp >= left) ?? open[open.length - 1];
  const suggestion = pick && { label: pick.label, to: pick.to, xp: pick.xp };

  // Badges you are closest to earning: motivates the next action better than a list of what you already have.
  const close = BADGES.filter((b) => !isEarned(b, g))
    .map((b) => ({ b, p: b.progress(g) }))
    .sort((a, c) => c.p.have / c.p.need - a.p.have / a.p.need)
    .slice(0, 3);

  return (
    <>
      <PageHeader
        title={`Hey ${firstName}, ready for today?`}
        subtitle={
          atRisk
            ? `Your ${g.streak}-day streak is waiting. Earn any XP today to keep it.`
            : "Streak safe for today. Anything more is a bonus."
        }
      />

      <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
        {/* One dominant action. */}
        <section
          aria-labelledby="next-h"
          className="relative overflow-hidden rounded-3xl bg-accent p-6 text-white shadow-[0_6px_0_rgb(var(--c-ink)/0.25)] dark:text-bg md:p-8"
        >
          <svg
            aria-hidden
            className="pointer-events-none absolute -right-10 -top-10 h-64 w-64 opacity-15"
            viewBox="0 0 100 100"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.5"
          >
            <circle cx="50" cy="50" r="46" />
            <circle cx="50" cy="50" r="32" />
            <circle cx="50" cy="50" r="18" />
            <path d="M50 4v92M4 50h92" />
          </svg>
          {next ? (
            <>
              <p className="text-sm font-semibold opacity-90">
                {next.path} · up next
              </p>
              <h2
                id="next-h"
                className="mt-1 max-w-xl text-3xl font-extrabold md:text-4xl"
              >
                {next.title}
              </h2>
              <p className="mt-2 max-w-xl opacity-90">{next.objectives[0]}.</p>
              <div className="mt-4 flex flex-wrap items-center gap-3 text-sm">
                <span className="rounded-full bg-white/20 px-3 py-1 font-semibold dark:bg-black/15">
                  Beginner
                </span>
                <span>About {next.minutes ?? 25} min</span>
                <span className="rounded-full bg-white px-3 py-1 font-bold text-ember dark:bg-bg">
                  +{next.xp ?? 40} XP
                </span>
              </div>
              {steps && steps.total > 1 && (
                <div className="mt-5">
                  <StepProgress
                    done={steps.done}
                    total={steps.total}
                    onAccent
                  />
                </div>
              )}
              <Link
                to={ctaTo}
                className="mt-6 inline-flex items-center gap-2 rounded-xl bg-white px-6 py-3 font-bold text-accent shadow-[0_3px_0_rgb(0_0_0/0.25)] transition hover:brightness-95 active:translate-y-0.5 dark:bg-bg dark:text-accent"
              >
                {cta} <ArrowRight size={18} aria-hidden />
              </Link>
            </>
          ) : (
            <>
              <h2 id="next-h" className="text-3xl font-extrabold md:text-4xl">
                You have finished everything available
              </h2>
              <p className="mt-2 max-w-xl opacity-90">
                New modules are on the way. Meanwhile, hunt flags in the CTF
                Arena.
              </p>
              <Link
                to="/app/ctf"
                className="mt-6 inline-flex items-center gap-2 rounded-xl bg-white px-6 py-3 font-bold text-accent dark:bg-bg"
              >
                Open the CTF Arena <ArrowRight size={18} aria-hidden />
              </Link>
            </>
          )}
        </section>

        {/* Rank + streak in one card: the two things learners check most. */}
        <section
          className="card flex flex-col gap-5"
          aria-label="Your progress"
        >
          <div className="flex items-center gap-4">
            <RankBadge xp={g.xp} size={96} />
            <div className="min-w-0">
              <p className="font-display text-2xl font-extrabold leading-tight">
                {rank.name}
              </p>
              <p className="text-sm text-muted">
                Level {lv.level} · {g.xp.toLocaleString()} XP
              </p>
              <p className="mt-1 text-xs text-muted">
                {lv.toNext} XP to level {lv.level + 1}
                {upcoming &&
                  ` · next rank ${upcoming.name} at level ${upcoming.from}`}
              </p>
            </div>
          </div>
          <div>
            <div className="mb-3 flex items-center gap-2">
              <Flame
                size={20}
                className="text-ember"
                fill="currentColor"
                aria-hidden
              />
              <span className="font-display text-xl font-extrabold">
                {g.streak}-day streak
              </span>
              {g.freezes > 0 && (
                <span
                  className="ml-auto text-xs text-muted"
                  title="A freeze saves your streak if you miss a day"
                >
                  {g.freezes} freeze ready
                </span>
              )}
            </div>
            <WeekRow streak={g.streak} todayXp={g.todayXp} />
          </div>
          <DailyGoal
            todayXp={g.todayXp}
            streak={g.streak}
            suggestion={suggestion}
          />
        </section>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <section className="card lg:col-span-2" aria-labelledby="q-h">
          <h2 id="q-h" className="text-xl font-bold">
            Today’s quests
          </h2>
          <p className="text-sm text-muted">
            Finish any of these to reach your daily goal.
          </p>
          <ul className="mt-4 space-y-2">
            {quests.map((q) => (
              <li key={q.id}>
                <Link
                  to={q.to}
                  className={`flex items-center gap-3 rounded-xl border border-line p-3 transition hover:border-accent/60 ${q.done ? "bg-surface2" : ""}`}
                >
                  {q.done ? (
                    <Check size={20} className="text-success" aria-hidden />
                  ) : (
                    <Circle size={20} className="text-muted" aria-hidden />
                  )}
                  <span
                    className={`flex-1 font-medium ${q.done ? "line-through" : ""}`}
                  >
                    {q.label}
                    <span className="sr-only">
                      {q.done ? " (completed)" : ""}
                    </span>
                  </span>
                  <XpTag amount={q.xp} />
                </Link>
              </li>
            ))}
          </ul>
        </section>

        <section className="card" aria-labelledby="b-h">
          <h2 id="b-h" className="text-xl font-bold">
            Almost unlocked
          </h2>
          <ul className="mt-4 space-y-4">
            {close.map(({ b, p }) => (
              <li key={b.id}>
                <div className="flex justify-between text-sm">
                  <span className="font-semibold">{b.title}</span>
                  <span className="text-muted">
                    {Math.min(p.have, p.need)}/{p.need}
                  </span>
                </div>
                <p className="text-xs text-muted">{b.text}</p>
                <div className="mt-1.5">
                  <ProgressBar
                    name={`${b.title} progress`}
                    value={Math.round(
                      (Math.min(p.have, p.need) / p.need) * 100,
                    )}
                  />
                </div>
              </li>
            ))}
          </ul>
          <Link
            to="/app/achievements"
            className="mt-4 inline-block text-sm font-semibold text-accent"
          >
            See all badges
          </Link>
        </section>
      </div>

      <div className="mt-4">
        <section className="card" aria-labelledby="sk-h">
          <div className="flex items-baseline justify-between gap-3">
            <h2 id="sk-h" className="text-xl font-bold">
              Skill development
            </h2>
            <Link
              to="/app/skills"
              className="text-sm font-semibold text-accent"
            >
              All skills
            </Link>
          </div>
          <div className="mt-4 grid gap-6 md:grid-cols-[1fr_2fr]">
            <div>
              <p className="mb-2 text-sm font-medium">Roadmap progress</p>
              <ProgressBar
                value={overallProgress(map)}
                label={`${done} of ${modules.length} modules completed`}
              />
              <p className="mt-3 text-xs text-muted">
                Skills rise when you show them in quizzes, flags and labs, not
                by reading lessons.
              </p>
            </div>
            <SkillPreview skills={corePick} />
          </div>
        </section>
      </div>
    </>
  );
}

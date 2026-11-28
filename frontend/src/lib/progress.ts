import { roadmap, type Module, type Stage } from '../data/mock';
import type { Status } from '../components/ui';

/** Roadmap with live status: a module is complete when its activity key is in `done`, and unlocks when its prerequisites are complete. */
export interface ResolvedModule extends Module { status: Status; path: string }
export interface ResolvedStage extends Omit<Stage, 'modules'> { modules: ResolvedModule[] }

export function resolveRoadmap(done: string[]): Record<string, ResolvedStage[]> {
  const all = Object.entries(roadmap).flatMap(([path, st]) => st.flatMap((s) => s.modules.map((m) => ({ m, path }))));
  const complete = new Set<string>();
  for (const { m } of all) if (m.status === 'Completed' || (m.completesWith && done.includes(m.completesWith))) complete.add(m.title);

  const out: Record<string, ResolvedStage[]> = {};
  for (const [path, stages] of Object.entries(roadmap)) {
    out[path] = stages.map((s) => {
      const modules = s.modules.map((m): ResolvedModule => {
        let status: Status;
        if (complete.has(m.title)) status = 'Completed';
        else if (!m.prerequisites.every((p) => complete.has(p))) status = 'Locked';
        else status = m.status === 'In Progress' ? 'In Progress' : 'Available';
        return { ...m, status, path };
      });
      const doneCount = modules.filter((m) => m.status === 'Completed').length;
      return { ...s, modules, progress: Math.round((doneCount / modules.length) * 100) };
    });
  }
  return out;
}

export const flatModules = (r: Record<string, ResolvedStage[]>) => Object.values(r).flat().flatMap((s) => s.modules);

export const overallProgress = (r: Record<string, ResolvedStage[]>) => {
  const mods = flatModules(r);
  return Math.round((mods.filter((m) => m.status === 'Completed').length / mods.length) * 100);
};

/** How many tracked steps of a module are finished, and which one comes next. */
export function activityProgress(m: Module, done: string[]) {
  const acts = m.trackedActivities ?? [];
  return { done: acts.filter((a) => done.includes(a.key)).length, total: acts.length, next: acts.find((a) => !done.includes(a.key)) };
}

/** The first unlocked module that has real content, in roadmap order. */
export const nextUp = (r: Record<string, ResolvedStage[]>) =>
  flatModules(r).find((m) => m.status !== 'Completed' && m.status !== 'Locked' && m.completesWith && m.to);

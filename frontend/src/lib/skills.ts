import { skillGroups, type SkillDef } from '../data/mock';
import { PROFICIENCY, type Proficiency } from './proficiency';

export interface ResolvedSkill { category: string; name: string; level: Proficiency; evidence: string; next: string }

/** Skills rise only through demonstrated evidence (a passed quiz, a captured flag, a finished lab), never by reading lessons. */
export function resolveSkills(done: string[], solved: string[]): { category: string; skills: ResolvedSkill[] }[] {
  const have = new Set([...done, ...solved.map((id) => `flag:${id}`)]);
  return skillGroups.map((g) => ({
    category: g.category,
    skills: g.skills.map((s: SkillDef): ResolvedSkill => {
      const met = (s.raises ?? []).filter((r) => have.has(r.key));
      const top = met.reduce((best, r) => (PROFICIENCY.indexOf(r.to) > PROFICIENCY.indexOf(best.level) ? { level: r.to, evidence: r.evidence } : best), { level: s.level, evidence: s.evidence });
      const topRaise = met.find((r) => r.to === top.level);
      return { category: g.category, name: s.name, level: top.level, evidence: top.evidence, next: topRaise ? topRaise.next : s.next };
    }),
  }));
}

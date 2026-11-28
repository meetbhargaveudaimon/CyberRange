import { SkillIndicator } from './ui';
import type { ResolvedSkill } from '../lib/skills';

/** Compact skill list: name, proficiency (bars plus word) and the single next action. Takes plain data so an API can feed it later. */
export default function SkillPreview({ skills }: { skills: ResolvedSkill[] }) {
  return (
    <ul className="space-y-3">
      {skills.map((s) => (
        <li key={s.category}>
          <p className="text-sm font-semibold">{s.category}</p>
          <SkillIndicator level={s.level} />
          <p className="mt-0.5 text-xs text-muted">Next: {s.next}</p>
        </li>
      ))}
    </ul>
  );
}

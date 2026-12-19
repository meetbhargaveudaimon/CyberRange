/**
 * A small "Demo" label for anything that is sample data or kept only in this browser,
 * so it is never mistaken for progress verified on the learner's account.
 */
export function DemoTag({ className = '' }: { className?: string }) {
  return (
    <span className={`inline-flex items-center rounded-full border border-line px-2 py-0.5 text-xs font-semibold text-muted ${className}`}
      title="Demo content. It is kept in this browser and earns no XP.">
      Demo
    </span>
  );
}

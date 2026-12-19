/**
 * One quiet line for pages that are demo content (the mock lesson, quiz, lab, CTF and skills).
 * It says where the progress lives and that it earns no XP, so nobody mistakes it for the server's XP.
 */
export const DEMO_NOTICE_TEXT = 'Demo content. Progress is stored locally in this browser and earns no XP.';

export function DemoNotice({ className = '' }: { className?: string }) {
  return (
    <p className={`mb-4 text-sm text-muted ${className}`} data-demo-notice>
      {DEMO_NOTICE_TEXT}
    </p>
  );
}

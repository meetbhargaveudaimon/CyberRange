import { Sun, Moon, Monitor } from 'lucide-react';
import { useTheme, type ThemeSetting } from '../context/theme';

export default function ThemeSelector() {
  const { setting, setSetting } = useTheme();
  const opts: { v: ThemeSetting; Icon: typeof Sun; label: string }[] = [
    { v: 'light', Icon: Sun, label: 'Light' },
    { v: 'dark', Icon: Moon, label: 'Dark' },
    { v: 'system', Icon: Monitor, label: 'System' },
  ];
  // Toggle buttons (aria-pressed): each is a normal tab stop and works with Enter/Space.
  return (
    <div className="flex rounded-lg border border-line bg-surface p-0.5" role="group" aria-label="Theme">
      {opts.map(({ v, Icon, label }) => (
        <button
          key={v} type="button" aria-pressed={setting === v} aria-label={`${label} theme`} title={`${label} theme`}
          onClick={() => setSetting(v)}
          className={`rounded-md p-1.5 ${setting === v ? 'bg-accent/15 text-accent' : 'text-muted hover:text-ink'}`}
        >
          <Icon size={16} aria-hidden />
        </button>
      ))}
    </div>
  );
}

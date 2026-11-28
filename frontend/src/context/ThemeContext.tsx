import { useEffect, useState, type ReactNode } from 'react';
import { ThemeContext, type ThemeSetting } from './theme';

const STORAGE_KEY = 'cr-theme';

function apply(setting: ThemeSetting) {
  const dark =
    setting === 'dark' || (setting === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
}

function readSaved(): ThemeSetting {
  try {
    const v = localStorage.getItem(STORAGE_KEY);
    return v === 'light' || v === 'dark' || v === 'system' ? v : 'system';
  } catch {
    return 'system';
  }
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [setting, setSetting] = useState<ThemeSetting>(readSaved);

  useEffect(() => {
    apply(setting);
    try {
      localStorage.setItem(STORAGE_KEY, setting);
    } catch {
      /* storage unavailable (private mode) — theme still applies for this session */
    }
    if (setting !== 'system') return;
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const onChange = () => apply('system');
    mq.addEventListener('change', onChange);
    return () => mq.removeEventListener('change', onChange);
  }, [setting]);

  return <ThemeContext.Provider value={{ setting, setSetting }}>{children}</ThemeContext.Provider>;
}

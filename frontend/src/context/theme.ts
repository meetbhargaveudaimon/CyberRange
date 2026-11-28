import { createContext, useContext } from 'react';

export type ThemeSetting = 'light' | 'dark' | 'system';

export interface ThemeCtx {
  setting: ThemeSetting;
  setSetting: (s: ThemeSetting) => void;
}

export const ThemeContext = createContext<ThemeCtx>({ setting: 'system', setSetting: () => {} });

export const useTheme = () => useContext(ThemeContext);

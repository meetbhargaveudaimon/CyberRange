import { fileURLToPath } from "node:url";

// Tailwind resolves relative `content` paths from the folder the command was started in, not from
// this file. Started from a parent folder (a monorepo root, an IDE), it would find no source files,
// generate no utility classes, and the app would render as unstyled HTML. Absolute paths avoid that.
const here = (path) => fileURLToPath(new URL(path, import.meta.url));

/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ["class", '[data-theme="dark"]'],
  content: [here("./index.html"), here("./src") + "/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "rgb(var(--c-bg) / <alpha-value>)",
        surface: "rgb(var(--c-surface) / <alpha-value>)",
        surface2: "rgb(var(--c-surface2) / <alpha-value>)",
        ink: "rgb(var(--c-ink) / <alpha-value>)",
        muted: "rgb(var(--c-muted) / <alpha-value>)",
        accent: "rgb(var(--c-accent) / <alpha-value>)",
        success: "rgb(var(--c-success) / <alpha-value>)",
        warning: "rgb(var(--c-warning) / <alpha-value>)",
        danger: "rgb(var(--c-danger) / <alpha-value>)",
        line: "rgb(var(--c-line) / <alpha-value>)",
        ember: "rgb(var(--c-ember) / <alpha-value>)",
      },
      fontFamily: {
        sans: ['"Inter Variable"', "Inter", "system-ui", "sans-serif"],
        display: [
          '"Bricolage Grotesque Variable"',
          "Inter",
          "system-ui",
          "sans-serif",
        ],
        mono: [
          '"JetBrains Mono Variable"',
          '"JetBrains Mono"',
          "ui-monospace",
          "monospace",
        ],
      },
    },
  },
  plugins: [],
};

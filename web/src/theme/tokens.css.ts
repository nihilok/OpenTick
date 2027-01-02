import { createTheme, createThemeContract, globalStyle } from "@vanilla-extract/css";

export const vars = createThemeContract({
  color: {
    bg: null,
    surface: null,
    surfaceHover: null,
    surfaceMuted: null,
    border: null,
    borderStrong: null,
    text: null,
    textMuted: null,
    textSubtle: null,
    accent: null,
    accentHover: null,
    accentText: null,
    accentSoft: null,
    danger: null,
    dangerSoft: null,
    success: null,
    successSoft: null,
    q1: null,
    q1Soft: null,
    q2: null,
    q2Soft: null,
    q3: null,
    q3Soft: null,
    q4: null,
    q4Soft: null,
  },
  space: {
    xs: null,
    sm: null,
    md: null,
    lg: null,
    xl: null,
  },
  radius: {
    sm: null,
    md: null,
    lg: null,
    full: null,
  },
  font: {
    sans: null,
    mono: null,
  },
});

const shared = {
  space: {
    xs: "4px",
    sm: "8px",
    md: "14px",
    lg: "20px",
    xl: "28px",
  },
  radius: {
    sm: "6px",
    md: "10px",
    lg: "14px",
    full: "9999px",
  },
  font: {
    sans: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
    mono: '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace',
  },
};

export const lightTheme = createTheme(vars, {
  color: {
    bg: "#f7f6f2",
    surface: "#ffffff",
    surfaceHover: "#f2f0ea",
    surfaceMuted: "#efede6",
    border: "#e4e1d8",
    borderStrong: "#cfc9bc",
    text: "#1c1b18",
    textMuted: "#5c5950",
    textSubtle: "#868176",
    accent: "#2d5a4c",
    accentHover: "#23473c",
    accentText: "#ffffff",
    accentSoft: "#e4eee9",
    danger: "#b83b32",
    dangerSoft: "#fae9e7",
    success: "#2d6a4f",
    successSoft: "#e6f2ec",
    q1: "#b44332",
    q1Soft: "#fbedea",
    q2: "#2b5c8a",
    q2Soft: "#e9f1f8",
    q3: "#9a6b16",
    q3Soft: "#faf3e3",
    q4: "#5f635d",
    q4Soft: "#eff0ed",
  },
  ...shared,
});

export const darkTheme = createTheme(vars, {
  color: {
    bg: "#141413",
    surface: "#1c1c1a",
    surfaceHover: "#242421",
    surfaceMuted: "#282824",
    border: "#2e2e29",
    borderStrong: "#3f3f38",
    text: "#f1efe8",
    textMuted: "#a8a498",
    textSubtle: "#757268",
    accent: "#5fa891",
    accentHover: "#74b8a2",
    accentText: "#101a16",
    accentSoft: "#1d3029",
    danger: "#e06c62",
    dangerSoft: "#361e1c",
    success: "#6bb892",
    successSoft: "#1b2f25",
    q1: "#e37b68",
    q1Soft: "#34201c",
    q2: "#73a7d9",
    q2Soft: "#1b2936",
    q3: "#d9a952",
    q3Soft: "#312817",
    q4: "#9ba098",
    q4Soft: "#232522",
  },
  ...shared,
});

globalStyle("*, *::before, *::after", {
  boxSizing: "border-box",
});

globalStyle("html, body, #root", {
  margin: 0,
  padding: 0,
  minHeight: "100vh",
  fontFamily: vars.font.sans,
  backgroundColor: vars.color.bg,
  color: vars.color.text,
  WebkitFontSmoothing: "antialiased",
  "@media": {
    "(max-width: 760px)": {
      height: "100%",
      minHeight: "100%",
      overflow: "hidden",
      overscrollBehavior: "none",
      backgroundColor: vars.color.surface,
    },
  },
});

globalStyle("button, input, select, textarea", {
  fontFamily: "inherit",
  fontSize: "inherit",
  color: "inherit",
});

// Prevent iOS Safari from auto-zooming when focusing inputs with font-size < 16px.
globalStyle("input, select, textarea", {
  "@media": {
    "(max-width: 760px)": {
      fontSize: "16px !important",
    },
  },
});

globalStyle("::selection", {
  backgroundColor: vars.color.accentSoft,
  color: vars.color.text,
});

globalStyle(":focus-visible", {
  outline: `2px solid ${vars.color.accent}`,
  outlineOffset: "2px",
});

globalStyle("input, textarea", {
  caretColor: vars.color.accent,
});

globalStyle("::-webkit-scrollbar", {
  width: "8px",
  height: "8px",
});

globalStyle("::-webkit-scrollbar-track", {
  backgroundColor: "transparent",
});

globalStyle("::-webkit-scrollbar-thumb", {
  backgroundColor: vars.color.borderStrong,
  borderRadius: "9999px",
  border: "2px solid transparent",
  backgroundClip: "content-box",
});

globalStyle("::-webkit-scrollbar-thumb:hover", {
  backgroundColor: vars.color.textSubtle,
});

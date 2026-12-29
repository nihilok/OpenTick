import { globalStyle, keyframes } from "@vanilla-extract/css";

export const checkPop = keyframes({
  "0%": { transform: "scale(1)" },
  "35%": { transform: "scale(0.84)" },
  "70%": { transform: "scale(1.16)" },
  "100%": { transform: "scale(1)" },
});

export const checkmarkDraw = keyframes({
  "0%": { opacity: 0, transform: "scale(0.45) rotate(-12deg)" },
  "60%": { opacity: 1, transform: "scale(1.12) rotate(0deg)" },
  "100%": { opacity: 1, transform: "scale(1) rotate(0deg)" },
});

export const ringBurst = keyframes({
  "0%": { transform: "scale(0.85)", opacity: 0.65 },
  "100%": { transform: "scale(1.9)", opacity: 0 },
});

export const rowExit = keyframes({
  "0%": { opacity: 1, transform: "translateX(0)" },
  "45%": { opacity: 0.6, transform: "translateX(6px)" },
  "100%": { opacity: 0, transform: "translateX(14px)" },
});

export const streakBump = keyframes({
  "0%": { transform: "scale(1)" },
  "40%": { transform: "scale(1.22)" },
  "100%": { transform: "scale(1)" },
});

export const easeOutExpo = "cubic-bezier(0.22, 1, 0.36, 1)";

globalStyle("*", {
  "@media": {
    "(prefers-reduced-motion: reduce)": {
      animationDuration: "0.01ms",
      animationIterationCount: "1",
      transitionDuration: "0.01ms",
    },
  },
});

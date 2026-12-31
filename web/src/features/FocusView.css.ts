import { style } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const layout = style({
  display: "flex",
  flexDirection: "column",
  alignItems: "center",
  gap: vars.space.lg,
  maxWidth: "520px",
  margin: "0 auto",
});

export const segmented = style({
  display: "inline-flex",
  padding: "3px",
  borderRadius: vars.radius.md,
  backgroundColor: vars.color.surfaceMuted,
  border: `1px solid ${vars.color.border}`,
});

export const segBtn = style({
  padding: "6px 14px",
  borderRadius: "7px",
  border: "none",
  backgroundColor: "transparent",
  color: vars.color.textMuted,
  fontSize: "13px",
  fontWeight: 500,
  cursor: "pointer",
  transition: "background-color 0.12s ease, color 0.12s ease",
  selectors: {
    "&:hover": {
      color: vars.color.text,
    },
    '&[data-active="true"]': {
      backgroundColor: vars.color.surface,
      color: vars.color.text,
      fontWeight: 600,
    },
  },
});

export const ringWrap = style({
  position: "relative",
  width: "260px",
  height: "260px",
  display: "grid",
  placeItems: "center",
});

export const ringSvg = style({
  position: "absolute",
  inset: 0,
  width: "100%",
  height: "100%",
  transform: "rotate(-90deg)",
});

export const ringCenter = style({
  display: "flex",
  flexDirection: "column",
  alignItems: "center",
  gap: "6px",
  zIndex: 1,
});

export const timeText = style({
  fontSize: "52px",
  fontWeight: 700,
  letterSpacing: "-0.03em",
  fontVariantNumeric: "tabular-nums",
  lineHeight: 1,
});

export const phaseLabel = style({
  fontSize: "12px",
  fontWeight: 600,
  textTransform: "uppercase",
  letterSpacing: "0.08em",
  color: vars.color.textSubtle,
});

export const controls = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
});

export const controlIconBtn = style({
  display: "inline-grid",
  placeItems: "center",
  width: "42px",
  height: "42px",
  borderRadius: vars.radius.full,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
  color: vars.color.textMuted,
  cursor: "pointer",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
      color: vars.color.text,
    },
  },
});

export const playBtn = style({
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  gap: "8px",
  height: "46px",
  padding: "0 28px",
  borderRadius: vars.radius.full,
  border: "none",
  backgroundColor: vars.color.accent,
  color: vars.color.accentText,
  fontSize: "15px",
  fontWeight: 600,
  cursor: "pointer",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.accentHover,
    },
  },
});

export const panel = style({
  width: "100%",
  padding: vars.space.md,
  borderRadius: vars.radius.lg,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
  display: "flex",
  flexDirection: "column",
  gap: vars.space.sm,
});

export const panelTitle = style({
  margin: 0,
  fontSize: "12px",
  fontWeight: 700,
  textTransform: "uppercase",
  letterSpacing: "0.04em",
  color: vars.color.textSubtle,
});

export const fieldRow = style({
  display: "grid",
  gridTemplateColumns: "1fr 1fr 1fr",
  gap: vars.space.sm,
});

export const fieldLabel = style({
  display: "flex",
  flexDirection: "column",
  gap: "4px",
  fontSize: "12px",
  color: vars.color.textMuted,
});

export const statusLine = style({
  fontSize: "13px",
  color: vars.color.accent,
  fontWeight: 500,
  textAlign: "center",
});

export const sessionCount = style({
  fontSize: "12px",
  color: vars.color.textMuted,
  fontVariantNumeric: "tabular-nums",
});

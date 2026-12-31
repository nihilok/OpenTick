import { style } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const header = style({
  display: "flex",
  alignItems: "flex-start",
  justifyContent: "space-between",
  gap: vars.space.md,
  marginBottom: vars.space.lg,
  flexWrap: "wrap",
});

export const grid = style({
  display: "grid",
  gridTemplateColumns: "repeat(auto-fill, minmax(240px, 1fr))",
  gap: vars.space.md,
  marginTop: vars.space.md,
});

export const trackerCard = style({
  display: "flex",
  flexDirection: "column",
  gap: vars.space.sm,
  padding: vars.space.lg,
  borderRadius: vars.radius.lg,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
  textAlign: "left",
  cursor: "pointer",
  transition: "border-color 0.14s ease, background-color 0.14s ease",
  selectors: {
    "&:hover": {
      borderColor: vars.color.accent,
      backgroundColor: vars.color.surfaceHover,
    },
  },
});

export const trackerCardTop = style({
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: vars.space.sm,
});

export const trackerNameRow = style({
  display: "flex",
  alignItems: "center",
  gap: "8px",
  minWidth: 0,
});

export const colourDot = style({
  width: "10px",
  height: "10px",
  borderRadius: vars.radius.full,
  flexShrink: 0,
  backgroundColor: vars.color.accent,
});

export const trackerName = style({
  fontSize: "15px",
  fontWeight: 600,
  overflow: "hidden",
  textOverflow: "ellipsis",
  whiteSpace: "nowrap",
});

export const trackerTotal = style({
  fontSize: "24px",
  fontWeight: 700,
  letterSpacing: "-0.02em",
  fontVariantNumeric: "tabular-nums",
});

export const trackerSub = style({
  fontSize: "12px",
  color: vars.color.textMuted,
});

export const createForm = style({
  display: "flex",
  flexWrap: "wrap",
  gap: vars.space.sm,
  alignItems: "center",
  padding: vars.space.md,
  borderRadius: vars.radius.lg,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
});

export const weekStrip = style({
  display: "grid",
  gridTemplateColumns: "repeat(7, minmax(0, 1fr))",
  gap: "6px",
  marginBottom: vars.space.md,
});

export const dayPill = style({
  display: "flex",
  flexDirection: "column",
  alignItems: "center",
  gap: "2px",
  padding: "8px 4px",
  borderRadius: vars.radius.md,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
  cursor: "pointer",
  fontSize: "11px",
  color: vars.color.textMuted,
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
    },
    '&[data-active="true"]': {
      borderColor: vars.color.accent,
      backgroundColor: vars.color.accentSoft,
      color: vars.color.text,
      fontWeight: 600,
    },
  },
});

export const dayPillVal = style({
  fontSize: "13px",
  fontWeight: 700,
  color: vars.color.text,
  fontVariantNumeric: "tabular-nums",
});

export const quickCard = style({
  padding: vars.space.lg,
  borderRadius: vars.radius.lg,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
  marginBottom: vars.space.md,
  display: "flex",
  flexDirection: "column",
  gap: vars.space.md,
});

export const dayNavRow = style({
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: vars.space.sm,
});

export const hoursHero = style({
  display: "flex",
  alignItems: "baseline",
  justifyContent: "center",
  gap: "8px",
  fontSize: "36px",
  fontWeight: 700,
  letterSpacing: "-0.03em",
  fontVariantNumeric: "tabular-nums",
});

export const quickBtns = style({
  display: "flex",
  flexWrap: "wrap",
  justifyContent: "center",
  gap: "6px",
});

export const quickBtn = style({
  padding: "7px 14px",
  borderRadius: vars.radius.md,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.bg,
  color: vars.color.text,
  fontSize: "13px",
  fontWeight: 600,
  cursor: "pointer",
  fontVariantNumeric: "tabular-nums",
  selectors: {
    "&:hover": {
      borderColor: vars.color.accent,
      backgroundColor: vars.color.accentSoft,
    },
  },
});

export const sectionCard = style({
  padding: vars.space.md,
  borderRadius: vars.radius.lg,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
  marginBottom: vars.space.md,
  display: "flex",
  flexDirection: "column",
  gap: vars.space.sm,
});

export const sectionTitle = style({
  margin: 0,
  fontSize: "13px",
  fontWeight: 700,
  color: vars.color.text,
});

export const formRow = style({
  display: "flex",
  flexWrap: "wrap",
  gap: vars.space.sm,
  alignItems: "center",
});

export const entryList = style({
  display: "flex",
  flexDirection: "column",
  borderRadius: vars.radius.lg,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
  overflow: "hidden",
});

export const entryRow = style({
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: vars.space.md,
  padding: `${vars.space.sm} ${vars.space.md}`,
  border: "none",
  borderBottom: `1px solid ${vars.color.border}`,
  backgroundColor: "transparent",
  textAlign: "left",
  cursor: "pointer",
  width: "100%",
  selectors: {
    "&:last-child": {
      borderBottom: "none",
    },
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
    },
  },
});

export const swatchRow = style({
  display: "inline-flex",
  alignItems: "center",
  gap: "6px",
});

export const swatch = style({
  width: "20px",
  height: "20px",
  borderRadius: vars.radius.full,
  border: "2px solid transparent",
  cursor: "pointer",
  padding: 0,
  selectors: {
    '&[data-active="true"]': {
      borderColor: vars.color.text,
    },
  },
});

export const statusMsg = style({
  fontSize: "12px",
  color: vars.color.accent,
  fontWeight: 500,
});

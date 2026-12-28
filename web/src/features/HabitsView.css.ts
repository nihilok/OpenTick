import { style } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const composer = style({
  display: "flex",
  gap: vars.space.sm,
  flexWrap: "wrap",
  marginBottom: vars.space.lg,
});

export const composerName = style({
  flex: "1 1 220px",
});

export const grid = style({
  display: "grid",
  gridTemplateColumns: "repeat(auto-fill, minmax(290px, 1fr))",
  gap: vars.space.lg,
});

export const habitCard = style({
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.border}`,
  borderRadius: vars.radius.lg,
  padding: vars.space.lg,
  display: "flex",
  flexDirection: "column",
  gap: vars.space.md,
});

export const cardTop = style({
  display: "flex",
  justifyContent: "space-between",
  alignItems: "flex-start",
  gap: vars.space.sm,
});

export const habitName = style({
  margin: 0,
  fontSize: "15px",
  fontWeight: 600,
});

export const statsRow = style({
  display: "flex",
  gap: vars.space.md,
  fontSize: "12px",
  color: vars.color.textMuted,
  fontVariantNumeric: "tabular-nums",
});

export const statVal = style({
  color: vars.color.text,
  fontWeight: 700,
});

export const heatmap = style({
  display: "flex",
  gap: "4px",
  flexWrap: "wrap",
});

export const heatDot = style({
  width: "12px",
  height: "12px",
  borderRadius: "3px",
  backgroundColor: vars.color.surfaceMuted,
  selectors: {
    '&[data-status="done"]': {
      backgroundColor: vars.color.success,
    },
    '&[data-status="skipped"]': {
      backgroundColor: vars.color.q3,
    },
    '&[data-status="missed"]': {
      backgroundColor: vars.color.danger,
    },
  },
});

export const actions = style({
  display: "flex",
  gap: "6px",
  flexWrap: "wrap",
});

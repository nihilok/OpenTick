import { style } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const composer = style({
  display: "flex",
  flexDirection: "column",
  gap: vars.space.sm,
  marginBottom: vars.space.lg,
});

export const composerRow = style({
  display: "flex",
  gap: vars.space.sm,
  flexWrap: "wrap",
});

export const composerTitle = style({
  flex: "1 1 240px",
});

export const toolbar = style({
  display: "flex",
  justifyContent: "space-between",
  alignItems: "center",
  gap: vars.space.md,
  marginBottom: vars.space.md,
  flexWrap: "wrap",
});

export const list = style({
  display: "flex",
  flexDirection: "column",
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.border}`,
  borderRadius: vars.radius.lg,
  overflow: "hidden",
});

export const row = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.md,
  padding: `${vars.space.md} ${vars.space.lg}`,
  borderBottom: `1px solid ${vars.color.border}`,
  selectors: {
    "&:last-child": {
      borderBottom: "none",
    },
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
    },
  },
});

export const checkBtn = style({
  width: "20px",
  height: "20px",
  borderRadius: vars.radius.full,
  border: `1.5px solid ${vars.color.borderStrong}`,
  backgroundColor: "transparent",
  display: "grid",
  placeItems: "center",
  cursor: "pointer",
  flexShrink: 0,
  color: vars.color.accentText,
  selectors: {
    "&:hover": {
      borderColor: vars.color.accent,
    },
    '&[data-done="true"]': {
      backgroundColor: vars.color.accent,
      borderColor: vars.color.accent,
    },
  },
});

export const body = style({
  flex: 1,
  minWidth: 0,
  display: "flex",
  flexDirection: "column",
  gap: "4px",
});

export const taskTitle = style({
  fontSize: "14px",
  fontWeight: 500,
  selectors: {
    '&[data-done="true"]': {
      textDecoration: "line-through",
      color: vars.color.textSubtle,
    },
  },
});

export const metaRow = style({
  display: "flex",
  alignItems: "center",
  flexWrap: "wrap",
  gap: "6px",
});

export const delBtn = style({
  border: "none",
  backgroundColor: "transparent",
  color: vars.color.textSubtle,
  cursor: "pointer",
  padding: "4px",
  borderRadius: vars.radius.sm,
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.dangerSoft,
      color: vars.color.danger,
    },
  },
});

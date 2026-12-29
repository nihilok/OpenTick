import { style } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const listStack = style({
  display: "flex",
  flexDirection: "column",
  gap: "6px",
});

export const listRow = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
  padding: "8px 10px",
  borderRadius: vars.radius.sm,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.bg,
});

export const editRow = style({
  display: "flex",
  flexDirection: "column",
  gap: vars.space.sm,
  padding: "10px",
  borderRadius: vars.radius.sm,
  border: `1px solid ${vars.color.accent}`,
  backgroundColor: vars.color.bg,
});

export const dot = style({
  width: "10px",
  height: "10px",
  borderRadius: vars.radius.full,
  flexShrink: 0,
  backgroundColor: vars.color.textSubtle,
});

export const rowName = style({
  flex: 1,
  minWidth: 0,
  fontSize: "14px",
  fontWeight: 500,
  color: vars.color.text,
  overflow: "hidden",
  textOverflow: "ellipsis",
  whiteSpace: "nowrap",
});

export const rowActions = style({
  display: "flex",
  alignItems: "center",
  gap: "2px",
  flexShrink: 0,
});

export const iconBtn = style({
  display: "grid",
  placeItems: "center",
  width: "28px",
  height: "28px",
  borderRadius: vars.radius.sm,
  border: "none",
  backgroundColor: "transparent",
  color: vars.color.textMuted,
  cursor: "pointer",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
      color: vars.color.text,
    },
    "&:disabled": {
      opacity: 0.35,
      cursor: "not-allowed",
    },
  },
});

export const iconBtnDanger = style([
  iconBtn,
  {
    selectors: {
      "&:hover": {
        backgroundColor: vars.color.q1Soft,
        color: vars.color.q1,
      },
    },
  },
]);

export const confirmWrap = style({
  display: "flex",
  alignItems: "center",
  gap: "6px",
  fontSize: "12px",
  color: vars.color.q1,
});

export const confirmYesBtn = style({
  padding: "4px 8px",
  borderRadius: vars.radius.sm,
  border: "none",
  backgroundColor: vars.color.q1,
  color: "#ffffff",
  fontSize: "12px",
  fontWeight: 600,
  cursor: "pointer",
});

export const confirmNoBtn = style({
  padding: "4px 8px",
  borderRadius: vars.radius.sm,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: "transparent",
  color: vars.color.textMuted,
  fontSize: "12px",
  fontWeight: 500,
  cursor: "pointer",
});

export const colourRow = style({
  display: "flex",
  alignItems: "center",
  flexWrap: "wrap",
  gap: "6px",
});

export const swatchBtn = style({
  width: "20px",
  height: "20px",
  borderRadius: vars.radius.full,
  border: "2px solid transparent",
  cursor: "pointer",
  padding: 0,
  selectors: {
    '&[data-active="true"]': {
      borderColor: vars.color.text,
      transform: "scale(1.1)",
    },
  },
});

export const swatchNone = style([
  swatchBtn,
  {
    backgroundColor: vars.color.surfaceMuted,
    border: `1px solid ${vars.color.border}`,
  },
]);

export const divider = style({
  height: "1px",
  backgroundColor: vars.color.border,
  margin: "2px 0",
});

export const addForm = style({
  display: "flex",
  flexDirection: "column",
  gap: vars.space.sm,
});

export const errorText = style({
  margin: 0,
  fontSize: "12px",
  color: vars.color.q1,
});

export const hint = style({
  margin: 0,
  fontSize: "12px",
  color: vars.color.textSubtle,
});

export const inlineControls = style({
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: vars.space.sm,
  flexWrap: "wrap",
});

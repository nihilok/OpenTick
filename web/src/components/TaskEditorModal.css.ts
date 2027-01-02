import { style, styleVariants } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const backdrop = style({
  position: "fixed",
  inset: 0,
  zIndex: 60,
  backgroundColor: "rgba(0, 0, 0, 0.36)",
  display: "flex",
  alignItems: "center",
  justifyContent: "center",
  padding: vars.space.md,
  "@media": {
    "(max-width: 760px)": {
      alignItems: "flex-end",
      padding: 0,
    },
  },
});

export const sheet = style({
  width: "100%",
  maxWidth: "460px",
  maxHeight: "90vh",
  overflowY: "auto",
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.border}`,
  borderRadius: vars.radius.lg,
  padding: vars.space.lg,
  display: "flex",
  flexDirection: "column",
  gap: vars.space.md,
  "@media": {
    "(max-width: 760px)": {
      maxWidth: "none",
      maxHeight: "calc(100dvh - env(safe-area-inset-top, 0px) - 28px)",
      borderBottomLeftRadius: 0,
      borderBottomRightRadius: 0,
      borderBottom: "none",
      paddingTop: 0,
      paddingBottom: "calc(20px + env(safe-area-inset-bottom, 0px))",
      WebkitOverflowScrolling: "touch",
    },
  },
});

export const header = style({
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: vars.space.sm,
  "@media": {
    "(max-width: 760px)": {
      position: "sticky",
      top: 0,
      zIndex: 2,
      backgroundColor: vars.color.surface,
      paddingTop: vars.space.md,
      paddingBottom: vars.space.sm,
      borderBottom: `1px solid ${vars.color.border}`,
    },
  },
});

export const heading = style({
  margin: 0,
  fontSize: "16px",
  fontWeight: 700,
});

export const closeBtn = style({
  display: "grid",
  placeItems: "center",
  width: "30px",
  height: "30px",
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
  },
});

export const field = style({
  display: "flex",
  flexDirection: "column",
  gap: "6px",
});

export const label = style({
  fontSize: "11px",
  fontWeight: 600,
  color: vars.color.textSubtle,
  textTransform: "uppercase",
  letterSpacing: "0.04em",
});

export const input = style({
  width: "100%",
  padding: "8px 10px",
  borderRadius: vars.radius.sm,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.bg,
  fontSize: "14px",
  outline: "none",
  selectors: {
    "&:focus": {
      borderColor: vars.color.accent,
    },
  },
});

export const textarea = style([
  input,
  {
    minHeight: "76px",
    resize: "vertical",
    lineHeight: 1.45,
    fontSize: "13px",
  },
]);

export const row2 = style({
  display: "grid",
  gridTemplateColumns: "1fr 1fr",
  gap: vars.space.sm,
});

export const flagRow = style({
  display: "grid",
  gridTemplateColumns: "repeat(4, 1fr)",
  gap: "6px",
});

export const flagBtn = styleVariants({
  Q1: {
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    gap: "4px",
    height: "34px",
    borderRadius: vars.radius.sm,
    border: `1px solid ${vars.color.border}`,
    backgroundColor: "transparent",
    color: vars.color.q1,
    fontSize: "12px",
    fontWeight: 600,
    cursor: "pointer",
    selectors: {
      "&:hover": { backgroundColor: vars.color.q1Soft },
      '&[data-active="true"]': {
        backgroundColor: vars.color.q1Soft,
        borderColor: vars.color.q1,
      },
    },
  },
  Q2: {
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    gap: "4px",
    height: "34px",
    borderRadius: vars.radius.sm,
    border: `1px solid ${vars.color.border}`,
    backgroundColor: "transparent",
    color: vars.color.q2,
    fontSize: "12px",
    fontWeight: 600,
    cursor: "pointer",
    selectors: {
      "&:hover": { backgroundColor: vars.color.q2Soft },
      '&[data-active="true"]': {
        backgroundColor: vars.color.q2Soft,
        borderColor: vars.color.q2,
      },
    },
  },
  Q3: {
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    gap: "4px",
    height: "34px",
    borderRadius: vars.radius.sm,
    border: `1px solid ${vars.color.border}`,
    backgroundColor: "transparent",
    color: vars.color.q3,
    fontSize: "12px",
    fontWeight: 600,
    cursor: "pointer",
    selectors: {
      "&:hover": { backgroundColor: vars.color.q3Soft },
      '&[data-active="true"]': {
        backgroundColor: vars.color.q3Soft,
        borderColor: vars.color.q3,
      },
    },
  },
  Q4: {
    display: "inline-flex",
    alignItems: "center",
    justifyContent: "center",
    gap: "4px",
    height: "34px",
    borderRadius: vars.radius.sm,
    border: `1px solid ${vars.color.border}`,
    backgroundColor: "transparent",
    color: vars.color.q4,
    fontSize: "12px",
    fontWeight: 600,
    cursor: "pointer",
    selectors: {
      "&:hover": { backgroundColor: vars.color.q4Soft },
      '&[data-active="true"]': {
        backgroundColor: vars.color.q4Soft,
        borderColor: vars.color.q4,
      },
    },
  },
});

export const visRow = style({
  display: "grid",
  gridTemplateColumns: "1fr 1fr",
  gap: "6px",
});

export const visBtn = style({
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  gap: "5px",
  height: "34px",
  borderRadius: vars.radius.sm,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: "transparent",
  color: vars.color.textMuted,
  fontSize: "12px",
  fontWeight: 500,
  cursor: "pointer",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
      color: vars.color.text,
    },
    '&[data-active="true"]': {
      backgroundColor: vars.color.accentSoft,
      borderColor: vars.color.accent,
      color: vars.color.accent,
      fontWeight: 600,
    },
  },
});

export const syncHint = style({
  fontSize: "11px",
  color: vars.color.textSubtle,
  margin: 0,
});

export const footer = style({
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: vars.space.sm,
  paddingTop: vars.space.sm,
  borderTop: `1px solid ${vars.color.border}`,
});

export const footerRight = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
});

export const deleteBtn = style({
  display: "inline-flex",
  alignItems: "center",
  gap: "5px",
  padding: "6px 10px",
  borderRadius: vars.radius.sm,
  border: "none",
  backgroundColor: "transparent",
  color: vars.color.danger,
  fontSize: "12px",
  fontWeight: 500,
  cursor: "pointer",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.dangerSoft,
    },
  },
});

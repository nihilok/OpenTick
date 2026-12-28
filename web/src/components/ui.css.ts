import { style, styleVariants } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const pageHeader = style({
  display: "flex",
  justifyContent: "space-between",
  alignItems: "flex-end",
  gap: vars.space.md,
  marginBottom: vars.space.lg,
  flexWrap: "wrap",
});

export const title = style({
  margin: 0,
  fontSize: "24px",
  fontWeight: 700,
  letterSpacing: "-0.025em",
});

export const subtitle = style({
  margin: "4px 0 0",
  fontSize: "13px",
  color: vars.color.textMuted,
});

export const card = style({
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.border}`,
  borderRadius: vars.radius.lg,
  padding: vars.space.lg,
});

export const pillRow = style({
  display: "flex",
  flexWrap: "wrap",
  gap: "6px",
});

export const pill = style({
  padding: "5px 11px",
  borderRadius: vars.radius.full,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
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

export const input = style({
  padding: "8px 11px",
  borderRadius: vars.radius.sm,
  border: `1px solid ${vars.color.borderStrong}`,
  backgroundColor: vars.color.bg,
  fontSize: "14px",
  outline: "none",
  selectors: {
    "&:focus": {
      borderColor: vars.color.accent,
    },
  },
});

export const primaryBtn = style({
  display: "inline-flex",
  alignItems: "center",
  gap: "6px",
  padding: "8px 14px",
  borderRadius: vars.radius.sm,
  border: "none",
  backgroundColor: vars.color.accent,
  color: vars.color.accentText,
  fontSize: "13px",
  fontWeight: 600,
  cursor: "pointer",
  whiteSpace: "nowrap",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.accentHover,
    },
    "&:disabled": {
      opacity: 0.6,
      cursor: "not-allowed",
    },
  },
});

export const ghostBtn = style({
  display: "inline-flex",
  alignItems: "center",
  gap: "6px",
  padding: "6px 10px",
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
  },
});

export const quadrantBadge = styleVariants({
  Q1: {
    backgroundColor: vars.color.q1Soft,
    color: vars.color.q1,
    padding: "2px 7px",
    borderRadius: vars.radius.full,
    fontSize: "11px",
    fontWeight: 600,
  },
  Q2: {
    backgroundColor: vars.color.q2Soft,
    color: vars.color.q2,
    padding: "2px 7px",
    borderRadius: vars.radius.full,
    fontSize: "11px",
    fontWeight: 600,
  },
  Q3: {
    backgroundColor: vars.color.q3Soft,
    color: vars.color.q3,
    padding: "2px 7px",
    borderRadius: vars.radius.full,
    fontSize: "11px",
    fontWeight: 600,
  },
  Q4: {
    backgroundColor: vars.color.q4Soft,
    color: vars.color.q4,
    padding: "2px 7px",
    borderRadius: vars.radius.full,
    fontSize: "11px",
    fontWeight: 600,
  },
});

export const badgeMuted = style({
  display: "inline-flex",
  alignItems: "center",
  gap: "4px",
  padding: "2px 7px",
  borderRadius: vars.radius.full,
  backgroundColor: vars.color.surfaceMuted,
  color: vars.color.textMuted,
  fontSize: "11px",
  fontWeight: 500,
  fontVariantNumeric: "tabular-nums",
});

export const emptyState = style({
  padding: `${vars.space.xl} ${vars.space.md}`,
  textAlign: "center",
  color: vars.color.textSubtle,
  fontSize: "14px",
});

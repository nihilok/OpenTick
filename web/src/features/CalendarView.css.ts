import { style } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const toolbar = style({
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: vars.space.md,
  marginBottom: vars.space.lg,
  flexWrap: "wrap",
});

export const titleGroup = style({
  display: "flex",
  flexDirection: "column",
  gap: "2px",
});

export const controls = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
  flexWrap: "wrap",
});

export const segmented = style({
  display: "inline-flex",
  padding: "2px",
  borderRadius: vars.radius.md,
  backgroundColor: vars.color.surfaceMuted,
  border: `1px solid ${vars.color.border}`,
});

export const segBtn = style({
  padding: "4px 10px",
  borderRadius: "7px",
  border: "none",
  backgroundColor: "transparent",
  color: vars.color.textMuted,
  fontSize: "12px",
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

export const navGroup = style({
  display: "inline-flex",
  alignItems: "center",
  borderRadius: vars.radius.md,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
  overflow: "hidden",
});

export const navBtn = style({
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  height: "28px",
  padding: "0 8px",
  border: "none",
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

export const navDivider = style({
  width: "1px",
  height: "16px",
  backgroundColor: vars.color.border,
});

export const iconBtn = style({
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  width: "30px",
  height: "30px",
  borderRadius: vars.radius.md,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
  color: vars.color.textMuted,
  cursor: "pointer",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
      color: vars.color.text,
    },
    "&:disabled": {
      opacity: 0.5,
      cursor: "not-allowed",
    },
  },
});

export const monthFrame = style({
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.border}`,
  borderRadius: vars.radius.lg,
  overflow: "hidden",
});

export const weekdayHeader = style({
  display: "grid",
  gridTemplateColumns: "repeat(7, minmax(0, 1fr))",
  borderBottom: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.bg,
});

export const weekdayCell = style({
  padding: "8px 10px",
  fontSize: "11px",
  fontWeight: 600,
  color: vars.color.textSubtle,
  textTransform: "uppercase",
  letterSpacing: "0.04em",
});

export const monthGrid = style({
  display: "grid",
  gridTemplateColumns: "repeat(7, minmax(0, 1fr))",
});

export const dayCell = style({
  minHeight: "108px",
  padding: "6px",
  borderRight: `1px solid ${vars.color.border}`,
  borderBottom: `1px solid ${vars.color.border}`,
  display: "flex",
  flexDirection: "column",
  gap: "3px",
  selectors: {
    "&:nth-child(7n)": {
      borderRight: "none",
    },
    '&[data-outside="true"]': {
      backgroundColor: vars.color.bg,
      opacity: 0.6,
    },
  },
  "@media": {
    "(max-width: 760px)": {
      minHeight: "74px",
      padding: "4px",
    },
  },
});

export const dayNum = style({
  display: "inline-grid",
  placeItems: "center",
  width: "22px",
  height: "22px",
  borderRadius: vars.radius.full,
  fontSize: "12px",
  fontWeight: 500,
  color: vars.color.textMuted,
  fontVariantNumeric: "tabular-nums",
  selectors: {
    '&[data-today="true"]': {
      backgroundColor: vars.color.accent,
      color: vars.color.accentText,
      fontWeight: 700,
    },
  },
});

export const eventPill = style({
  display: "block",
  padding: "2px 6px",
  borderRadius: "4px",
  backgroundColor: vars.color.q2Soft,
  color: vars.color.q2,
  fontSize: "11px",
  fontWeight: 500,
  whiteSpace: "nowrap",
  overflow: "hidden",
  textOverflow: "ellipsis",
  textDecoration: "none",
  selectors: {
    "&:hover": {
      filter: "brightness(0.95)",
    },
  },
});

export const moreLabel = style({
  fontSize: "11px",
  fontWeight: 500,
  color: vars.color.textSubtle,
  paddingLeft: "4px",
});

export const weekGrid = style({
  display: "grid",
  gridTemplateColumns: "repeat(7, minmax(0, 1fr))",
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.border}`,
  borderRadius: vars.radius.lg,
  overflow: "hidden",
  "@media": {
    "(max-width: 760px)": {
      gridTemplateColumns: "1fr",
    },
  },
});

export const weekCol = style({
  minHeight: "260px",
  padding: vars.space.sm,
  borderRight: `1px solid ${vars.color.border}`,
  display: "flex",
  flexDirection: "column",
  gap: "6px",
  selectors: {
    "&:last-child": {
      borderRight: "none",
    },
  },
  "@media": {
    "(max-width: 760px)": {
      minHeight: "auto",
      borderRight: "none",
      borderBottom: `1px solid ${vars.color.border}`,
      selectors: {
        "&:last-child": {
          borderBottom: "none",
        },
      },
    },
  },
});

export const weekColHead = style({
  display: "flex",
  alignItems: "center",
  gap: "6px",
  paddingBottom: "6px",
  borderBottom: `1px solid ${vars.color.border}`,
  fontSize: "12px",
  fontWeight: 600,
  color: vars.color.textMuted,
});

export const dayGroup = style({
  display: "flex",
  flexDirection: "column",
  gap: vars.space.sm,
  marginBottom: vars.space.lg,
});

export const dayHeading = style({
  margin: 0,
  fontSize: "12px",
  fontWeight: 700,
  color: vars.color.textSubtle,
  textTransform: "uppercase",
  letterSpacing: "0.04em",
});

export const cardList = style({
  display: "flex",
  flexDirection: "column",
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.border}`,
  borderRadius: vars.radius.lg,
  overflow: "hidden",
});

export const eventRow = style({
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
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

export const eventBody = style({
  display: "flex",
  flexDirection: "column",
  gap: "3px",
  minWidth: 0,
  flex: 1,
});

export const eventTitle = style({
  fontSize: "14px",
  fontWeight: 500,
});

export const eventMeta = style({
  display: "flex",
  flexWrap: "wrap",
  gap: "6px",
  alignItems: "center",
  fontSize: "12px",
  color: vars.color.textMuted,
});

export const timeBadge = style({
  fontSize: "11px",
  fontWeight: 600,
  color: vars.color.q2,
  backgroundColor: vars.color.q2Soft,
  padding: "2px 8px",
  borderRadius: vars.radius.full,
  whiteSpace: "nowrap",
  fontVariantNumeric: "tabular-nums",
});

export const link = style({
  color: vars.color.accent,
  fontSize: "12px",
  fontWeight: 500,
  textDecoration: "none",
  whiteSpace: "nowrap",
  selectors: {
    "&:hover": {
      textDecoration: "underline",
    },
  },
});

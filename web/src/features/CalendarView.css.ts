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

export const taskPill = style({
  display: "flex",
  alignItems: "center",
  gap: "5px",
  width: "100%",
  padding: "2px 6px",
  borderRadius: "4px",
  border: `1px solid ${vars.color.borderStrong}`,
  backgroundColor: vars.color.surface,
  color: vars.color.text,
  fontSize: "11px",
  fontWeight: 500,
  textAlign: "left",
  cursor: "pointer",
  overflow: "hidden",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
      borderColor: vars.color.accent,
    },
  },
});

export const taskPillCheck = style({
  width: "12px",
  height: "12px",
  borderRadius: vars.radius.full,
  border: `1.5px solid ${vars.color.textSubtle}`,
  flexShrink: 0,
  backgroundColor: "transparent",
  padding: 0,
  cursor: "pointer",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.accentSoft,
      borderColor: vars.color.accent,
    },
    '&[data-q="Q1"]': { borderColor: vars.color.q1 },
    '&[data-q="Q2"]': { borderColor: vars.color.q2 },
    '&[data-q="Q3"]': { borderColor: vars.color.q3 },
    '&[data-q="Q4"]': { borderColor: vars.color.q4 },
  },
});

export const taskPillTime = style({
  fontSize: "10px",
  fontWeight: 600,
  color: vars.color.textMuted,
  fontVariantNumeric: "tabular-nums",
  flexShrink: 0,
});

export const taskPillTitle = style({
  overflow: "hidden",
  textOverflow: "ellipsis",
  whiteSpace: "nowrap",
  minWidth: 0,
  flex: 1,
});

export const taskCheckBtn = style({
  display: "inline-grid",
  placeItems: "center",
  width: "18px",
  height: "18px",
  borderRadius: vars.radius.full,
  border: `1.5px solid ${vars.color.textSubtle}`,
  backgroundColor: "transparent",
  color: "transparent",
  flexShrink: 0,
  padding: 0,
  cursor: "pointer",
  transition: "background-color 0.12s ease, border-color 0.12s ease, color 0.12s ease",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.accentSoft,
      borderColor: vars.color.accent,
      color: vars.color.accent,
    },
    '&[data-q="Q1"]': { borderColor: vars.color.q1 },
    '&[data-q="Q2"]': { borderColor: vars.color.q2 },
    '&[data-q="Q3"]': { borderColor: vars.color.q3 },
    '&[data-q="Q4"]': { borderColor: vars.color.q4 },
  },
});

export const taskTimeBadge = style({
  fontSize: "11px",
  fontWeight: 600,
  color: vars.color.accent,
  backgroundColor: vars.color.accentSoft,
  padding: "2px 8px",
  borderRadius: vars.radius.full,
  whiteSpace: "nowrap",
  fontVariantNumeric: "tabular-nums",
});

export const taskRowBtn = style({
  display: "flex",
  flexDirection: "column",
  gap: "3px",
  minWidth: 0,
  flex: 1,
  border: "none",
  backgroundColor: "transparent",
  padding: 0,
  textAlign: "left",
  cursor: "pointer",
});

export const priorityTag = style({
  fontSize: "10px",
  fontWeight: 700,
  padding: "1px 5px",
  borderRadius: "4px",
  selectors: {
    '&[data-q="Q1"]': { color: vars.color.q1, backgroundColor: vars.color.q1Soft },
    '&[data-q="Q2"]': { color: vars.color.q2, backgroundColor: vars.color.q2Soft },
    '&[data-q="Q3"]': { color: vars.color.q3, backgroundColor: vars.color.q3Soft },
    '&[data-q="Q4"]': { color: vars.color.q4, backgroundColor: vars.color.q4Soft },
  },
});

export const errorBanner = style({
  padding: `${vars.space.sm} ${vars.space.md}`,
  marginBottom: vars.space.md,
  borderRadius: vars.radius.md,
  backgroundColor: vars.color.dangerSoft,
  color: vars.color.danger,
  fontSize: "13px",
});

export const pickerWrap = style({
  position: "relative",
});

export const pickerBtn = style({
  display: "inline-flex",
  alignItems: "center",
  gap: "6px",
  height: "30px",
  padding: "0 10px",
  borderRadius: vars.radius.md,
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
    '&[data-open="true"]': {
      borderColor: vars.color.accent,
      color: vars.color.text,
    },
  },
});

export const pickerPopover = style({
  position: "absolute",
  top: "calc(100% + 6px)",
  right: 0,
  zIndex: 40,
  minWidth: "240px",
  maxWidth: "300px",
  padding: vars.space.sm,
  borderRadius: vars.radius.lg,
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.borderStrong}`,
  boxShadow: "0 12px 30px rgba(0, 0, 0, 0.14)",
  display: "flex",
  flexDirection: "column",
  gap: "4px",
});

export const pickerHeading = style({
  padding: "4px 6px 6px",
  fontSize: "11px",
  fontWeight: 700,
  textTransform: "uppercase",
  letterSpacing: "0.04em",
  color: vars.color.textSubtle,
  borderBottom: `1px solid ${vars.color.border}`,
  marginBottom: "2px",
});

export const pickerItem = style({
  display: "flex",
  alignItems: "center",
  gap: "8px",
  padding: "6px",
  borderRadius: vars.radius.sm,
  fontSize: "13px",
  color: vars.color.text,
  cursor: "pointer",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
    },
  },
});

export const pickerDot = style({
  width: "9px",
  height: "9px",
  borderRadius: vars.radius.full,
  flexShrink: 0,
  backgroundColor: vars.color.q2,
});

export const pickerLabel = style({
  flex: 1,
  minWidth: 0,
  overflow: "hidden",
  textOverflow: "ellipsis",
  whiteSpace: "nowrap",
});

export const pickerBadge = style({
  fontSize: "10px",
  fontWeight: 600,
  color: vars.color.textSubtle,
  backgroundColor: vars.color.surfaceMuted,
  padding: "1px 5px",
  borderRadius: "4px",
});

export const pickerHint = style({
  padding: "6px",
  fontSize: "12px",
  lineHeight: 1.4,
  color: vars.color.textMuted,
});

export const calDot = style({
  display: "inline-block",
  width: "6px",
  height: "6px",
  borderRadius: vars.radius.full,
  marginRight: "5px",
  verticalAlign: "1px",
  flexShrink: 0,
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

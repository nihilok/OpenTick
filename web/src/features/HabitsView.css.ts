import { style } from "@vanilla-extract/css";
import { checkPop, checkmarkDraw, easeOutExpo, ringBurst, streakBump } from "../theme/motion.css";
import { vars } from "../theme/tokens.css";

export const weekStrip = style({
  display: "grid",
  gridTemplateColumns: "repeat(7, minmax(0, 1fr))",
  gap: vars.space.sm,
  marginBottom: vars.space.lg,
  padding: `${vars.space.md} ${vars.space.lg}`,
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.border}`,
  borderRadius: vars.radius.lg,
  "@media": {
    "(max-width: 520px)": {
      padding: `${vars.space.sm} ${vars.space.sm}`,
      gap: "4px",
    },
  },
});

export const weekDay = style({
  display: "flex",
  flexDirection: "column",
  alignItems: "center",
  gap: "6px",
});

export const weekLabel = style({
  fontSize: "11px",
  fontWeight: 600,
  color: vars.color.textSubtle,
  textTransform: "uppercase",
  letterSpacing: "0.03em",
  selectors: {
    '&[data-today="true"]': {
      color: vars.color.accent,
    },
  },
});

export const weekCircle = style({
  width: "32px",
  height: "32px",
  borderRadius: vars.radius.full,
  border: `1.5px solid ${vars.color.border}`,
  backgroundColor: "transparent",
  display: "grid",
  placeItems: "center",
  fontSize: "12px",
  fontWeight: 600,
  fontVariantNumeric: "tabular-nums",
  color: vars.color.textMuted,
  transition: `background-color 0.2s ${easeOutExpo}, border-color 0.2s ${easeOutExpo}, color 0.2s ${easeOutExpo}`,
  selectors: {
    '&[data-today="true"]': {
      borderColor: vars.color.accent,
      color: vars.color.accent,
    },
    '&[data-complete="true"]': {
      backgroundColor: vars.color.accentSoft,
      borderColor: vars.color.accent,
      color: vars.color.accent,
      animation: `${checkPop} 0.34s ${easeOutExpo}`,
    },
  },
});

export const composerBar = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
  minHeight: "44px",
  padding: "0 8px 0 12px",
  marginBottom: vars.space.lg,
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.border}`,
  borderRadius: vars.radius.md,
  transition: "border-color 0.14s ease, box-shadow 0.14s ease",
  selectors: {
    "&:focus-within": {
      borderColor: vars.color.accent,
      boxShadow: `0 0 0 3px ${vars.color.accentSoft}`,
    },
  },
});

export const plusIcon = style({
  color: vars.color.textSubtle,
  flexShrink: 0,
  display: "grid",
  placeItems: "center",
});

export const composerInput = style({
  flex: 1,
  minWidth: 0,
  height: "42px",
  border: "none",
  backgroundColor: "transparent",
  outline: "none",
  fontSize: "14px",
  fontWeight: 500,
  selectors: {
    "&::placeholder": {
      color: vars.color.textSubtle,
      fontWeight: 400,
    },
  },
});

export const visToggle = style({
  display: "inline-flex",
  alignItems: "center",
  gap: "4px",
  padding: "4px 9px",
  borderRadius: vars.radius.full,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.bg,
  color: vars.color.textMuted,
  fontSize: "11px",
  fontWeight: 600,
  cursor: "pointer",
  whiteSpace: "nowrap",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
      color: vars.color.text,
    },
    '&[data-household="true"]': {
      backgroundColor: vars.color.accentSoft,
      borderColor: vars.color.accent,
      color: vars.color.accent,
    },
  },
});

export const grid = style({
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  gap: vars.space.md,
  "@media": {
    "(max-width: 760px)": {
      gridTemplateColumns: "1fr",
    },
  },
});

export const habitCard = style({
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.border}`,
  borderRadius: vars.radius.lg,
  padding: `${vars.space.md} ${vars.space.lg}`,
  display: "flex",
  flexDirection: "column",
  gap: vars.space.sm,
});

export const cardMain = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.md,
});

export const checkCircle = style({
  position: "relative",
  width: "26px",
  height: "26px",
  borderRadius: vars.radius.full,
  border: `1.5px solid ${vars.color.borderStrong}`,
  backgroundColor: "transparent",
  color: vars.color.accentText,
  display: "grid",
  placeItems: "center",
  cursor: "pointer",
  flexShrink: 0,
  transition: `background-color 0.16s ${easeOutExpo}, border-color 0.16s ${easeOutExpo}, transform 0.12s ease`,
  selectors: {
    "&:hover": {
      borderColor: vars.color.accent,
      backgroundColor: vars.color.accentSoft,
    },
    "&:active": {
      transform: "scale(0.86)",
    },
    '&[data-status="done"]': {
      backgroundColor: vars.color.accent,
      borderColor: vars.color.accent,
    },
    '&[data-pulse="true"]': {
      animation: `${checkPop} 0.34s ${easeOutExpo}`,
    },
    '&[data-pulse="true"]::after': {
      content: '""',
      position: "absolute",
      inset: "-3px",
      borderRadius: vars.radius.full,
      border: `2px solid ${vars.color.accent}`,
      pointerEvents: "none",
      animation: `${ringBurst} 0.48s ${easeOutExpo} forwards`,
    },
    '&[data-status="skipped"]': {
      backgroundColor: vars.color.q3Soft,
      borderColor: vars.color.q3,
      color: vars.color.q3,
    },
    '&[data-status="missed"]': {
      backgroundColor: vars.color.dangerSoft,
      borderColor: vars.color.danger,
      color: vars.color.danger,
    },
  },
});

export const checkIcon = style({
  display: "grid",
  placeItems: "center",
  animation: `${checkmarkDraw} 0.24s ${easeOutExpo}`,
});

export const streakBadge = style({
  display: "inline-flex",
  alignItems: "center",
  gap: "3px",
  selectors: {
    '&[data-bump="true"]': {
      animation: `${streakBump} 0.36s ${easeOutExpo}`,
      color: vars.color.accent,
    },
  },
});

export const cardBody = style({
  flex: 1,
  minWidth: 0,
  display: "flex",
  flexDirection: "column",
  gap: "3px",
});

export const nameRow = style({
  display: "flex",
  alignItems: "center",
  gap: "6px",
});

export const habitName = style({
  margin: 0,
  fontSize: "14px",
  fontWeight: 600,
  overflow: "hidden",
  textOverflow: "ellipsis",
  whiteSpace: "nowrap",
});

export const lockIcon = style({
  color: vars.color.textSubtle,
  display: "inline-flex",
  flexShrink: 0,
});

export const statsRow = style({
  display: "flex",
  alignItems: "center",
  gap: "12px",
  fontSize: "12px",
  color: vars.color.textMuted,
  fontVariantNumeric: "tabular-nums",
});

export const statVal = style({
  color: vars.color.text,
  fontWeight: 600,
});

export const cardFooter = style({
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: vars.space.sm,
  paddingTop: "6px",
  borderTop: `1px solid ${vars.color.border}`,
});

export const miniActions = style({
  display: "flex",
  alignItems: "center",
  gap: "4px",
});

export const textBtn = style({
  display: "inline-flex",
  alignItems: "center",
  gap: "4px",
  padding: "3px 7px",
  borderRadius: vars.radius.sm,
  border: "none",
  backgroundColor: "transparent",
  color: vars.color.textSubtle,
  fontSize: "11px",
  fontWeight: 500,
  cursor: "pointer",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
      color: vars.color.text,
    },
    '&[data-active="true"]': {
      color: vars.color.accent,
      backgroundColor: vars.color.accentSoft,
    },
  },
});

export const delBtn = style({
  display: "inline-flex",
  alignItems: "center",
  padding: "4px",
  borderRadius: vars.radius.sm,
  border: "none",
  backgroundColor: "transparent",
  color: vars.color.textSubtle,
  opacity: 0.5,
  cursor: "pointer",
  selectors: {
    "&:hover": {
      opacity: 1,
      backgroundColor: vars.color.dangerSoft,
      color: vars.color.danger,
    },
  },
});

export const heatmap = style({
  display: "flex",
  gap: "4px",
  flexWrap: "wrap",
  paddingTop: "4px",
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

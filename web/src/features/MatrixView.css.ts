import { style, styleVariants } from "@vanilla-extract/css";
import { checkmarkDraw, checkPop, easeOutExpo, ringBurst, rowExit } from "../theme/motion.css";
import { vars } from "../theme/tokens.css";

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

export const quadrant = style({
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.border}`,
  borderRadius: vars.radius.lg,
  display: "flex",
  flexDirection: "column",
  minHeight: "260px",
  overflow: "hidden",
  transition: "border-color 0.14s ease, box-shadow 0.14s ease",
  selectors: {
    '&[data-drop-target="true"]': {
      borderColor: vars.color.accent,
      boxShadow: `0 0 0 2px ${vars.color.accentSoft}`,
    },
  },
});

export const qHeader = style({
  display: "flex",
  justifyContent: "space-between",
  alignItems: "center",
  gap: vars.space.sm,
  padding: `${vars.space.md} ${vars.space.lg}`,
  borderBottom: `1px solid ${vars.color.border}`,
});

export const qTitleGroup = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
  minWidth: 0,
});

export const qDot = styleVariants({
  Q1: {
    width: "8px",
    height: "8px",
    borderRadius: vars.radius.full,
    backgroundColor: vars.color.q1,
    flexShrink: 0,
  },
  Q2: {
    width: "8px",
    height: "8px",
    borderRadius: vars.radius.full,
    backgroundColor: vars.color.q2,
    flexShrink: 0,
  },
  Q3: {
    width: "8px",
    height: "8px",
    borderRadius: vars.radius.full,
    backgroundColor: vars.color.q3,
    flexShrink: 0,
  },
  Q4: {
    width: "8px",
    height: "8px",
    borderRadius: vars.radius.full,
    backgroundColor: vars.color.q4,
    flexShrink: 0,
  },
});

export const qTitle = styleVariants({
  Q1: { fontSize: "14px", fontWeight: 700, color: vars.color.q1 },
  Q2: { fontSize: "14px", fontWeight: 700, color: vars.color.q2 },
  Q3: { fontSize: "14px", fontWeight: 700, color: vars.color.q3 },
  Q4: { fontSize: "14px", fontWeight: 700, color: vars.color.q4 },
});

export const qSub = style({
  fontSize: "12px",
  color: vars.color.textSubtle,
  whiteSpace: "nowrap",
  overflow: "hidden",
  textOverflow: "ellipsis",
});

export const qCount = style({
  fontSize: "12px",
  fontWeight: 600,
  color: vars.color.textSubtle,
  fontVariantNumeric: "tabular-nums",
  flexShrink: 0,
});

export const itemList = style({
  display: "flex",
  flexDirection: "column",
  flex: 1,
});

export const item = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
  padding: `11px ${vars.space.lg}`,
  borderBottom: `1px solid ${vars.color.border}`,
  transition: `background-color 0.12s ease`,
  selectors: {
    "&:last-child": {
      borderBottom: "none",
    },
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
    },
    '&[data-completing="true"]': {
      animation: `${rowExit} 0.36s ${easeOutExpo} 0.12s forwards`,
    },
  },
});

const baseCircle = {
  position: "relative" as const,
  width: "18px",
  height: "18px",
  borderRadius: vars.radius.full,
  backgroundColor: "transparent",
  color: vars.color.accentText,
  display: "grid",
  placeItems: "center",
  cursor: "pointer",
  flexShrink: 0,
  transition: `background-color 0.16s ${easeOutExpo}, border-color 0.16s ${easeOutExpo}, transform 0.12s ease`,
};

export const checkCircle = styleVariants({
  Q1: {
    ...baseCircle,
    border: `1.5px solid ${vars.color.q1}`,
    selectors: {
      "&:hover": { backgroundColor: vars.color.q1Soft },
      "&:active": { transform: "scale(0.86)" },
      '&[data-done="true"]': {
        backgroundColor: vars.color.q1,
        borderColor: vars.color.q1,
        animation: `${checkPop} 0.32s ${easeOutExpo}`,
      },
      '&[data-done="true"]::after': {
        content: '""',
        position: "absolute",
        inset: "-2px",
        borderRadius: vars.radius.full,
        border: `2px solid ${vars.color.q1}`,
        pointerEvents: "none",
        animation: `${ringBurst} 0.42s ${easeOutExpo} forwards`,
      },
    },
  },
  Q2: {
    ...baseCircle,
    border: `1.5px solid ${vars.color.q2}`,
    selectors: {
      "&:hover": { backgroundColor: vars.color.q2Soft },
      "&:active": { transform: "scale(0.86)" },
      '&[data-done="true"]': {
        backgroundColor: vars.color.q2,
        borderColor: vars.color.q2,
        animation: `${checkPop} 0.32s ${easeOutExpo}`,
      },
      '&[data-done="true"]::after': {
        content: '""',
        position: "absolute",
        inset: "-2px",
        borderRadius: vars.radius.full,
        border: `2px solid ${vars.color.q2}`,
        pointerEvents: "none",
        animation: `${ringBurst} 0.42s ${easeOutExpo} forwards`,
      },
    },
  },
  Q3: {
    ...baseCircle,
    border: `1.5px solid ${vars.color.q3}`,
    selectors: {
      "&:hover": { backgroundColor: vars.color.q3Soft },
      "&:active": { transform: "scale(0.86)" },
      '&[data-done="true"]': {
        backgroundColor: vars.color.q3,
        borderColor: vars.color.q3,
        animation: `${checkPop} 0.32s ${easeOutExpo}`,
      },
      '&[data-done="true"]::after': {
        content: '""',
        position: "absolute",
        inset: "-2px",
        borderRadius: vars.radius.full,
        border: `2px solid ${vars.color.q3}`,
        pointerEvents: "none",
        animation: `${ringBurst} 0.42s ${easeOutExpo} forwards`,
      },
    },
  },
  Q4: {
    ...baseCircle,
    border: `1.5px solid ${vars.color.q4}`,
    selectors: {
      "&:hover": { backgroundColor: vars.color.q4Soft },
      "&:active": { transform: "scale(0.86)" },
      '&[data-done="true"]': {
        backgroundColor: vars.color.q4,
        borderColor: vars.color.q4,
        animation: `${checkPop} 0.32s ${easeOutExpo}`,
      },
      '&[data-done="true"]::after': {
        content: '""',
        position: "absolute",
        inset: "-2px",
        borderRadius: vars.radius.full,
        border: `2px solid ${vars.color.q4}`,
        pointerEvents: "none",
        animation: `${ringBurst} 0.42s ${easeOutExpo} forwards`,
      },
    },
  },
});

export const checkIcon = style({
  display: "grid",
  placeItems: "center",
  animation: `${checkmarkDraw} 0.22s ${easeOutExpo}`,
});

export const itemTitle = style({
  flex: 1,
  minWidth: 0,
  fontSize: "14px",
  fontWeight: 500,
  overflow: "hidden",
  textOverflow: "ellipsis",
  whiteSpace: "nowrap",
  transition: `color 0.2s ${easeOutExpo}, opacity 0.2s ${easeOutExpo}`,
  selectors: {
    '&[data-done="true"]': {
      textDecoration: "line-through",
      color: vars.color.textSubtle,
      opacity: 0.78,
    },
  },
});

export const rightDate = style({
  fontSize: "12px",
  fontWeight: 500,
  color: vars.color.textSubtle,
  fontVariantNumeric: "tabular-nums",
  whiteSpace: "nowrap",
  flexShrink: 0,
});

export const lockIcon = style({
  color: vars.color.textSubtle,
  display: "inline-flex",
  flexShrink: 0,
});

export const emptyPane = style({
  flex: 1,
  display: "grid",
  placeItems: "center",
  padding: vars.space.xl,
  color: vars.color.textSubtle,
  fontSize: "13px",
});

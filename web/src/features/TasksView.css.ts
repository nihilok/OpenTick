import { style, styleVariants } from "@vanilla-extract/css";
import { checkmarkDraw, checkPop, easeOutExpo, ringBurst, rowExit } from "../theme/motion.css";
import { vars } from "../theme/tokens.css";

export const composerWrap = style({
  position: "relative",
  marginBottom: vars.space.lg,
});

export const composerBar = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
  minHeight: "44px",
  padding: "0 8px 0 12px",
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

export const inputFieldWrap = style({
  position: "relative",
  flex: 1,
  minWidth: 0,
  height: "42px",
  display: "flex",
  alignItems: "center",
});

export const inputHighlightLayer = style({
  position: "absolute",
  inset: 0,
  display: "block",
  whiteSpace: "pre",
  overflow: "hidden",
  pointerEvents: "none",
  fontSize: "14px",
  fontWeight: 500,
  lineHeight: "42px",
  color: vars.color.text,
  "@media": {
    "(max-width: 760px)": {
      fontSize: "16px",
    },
  },
});

export const tokenHighlight = styleVariants({
  text: {},
  date: {
    backgroundColor: vars.color.accentSoft,
    color: vars.color.accent,
    borderRadius: "4px",
    padding: "2px 0",
  },
  priority: {
    backgroundColor: vars.color.q1Soft,
    color: vars.color.q1,
    borderRadius: "4px",
    padding: "2px 0",
  },
  tag: {
    backgroundColor: vars.color.surfaceMuted,
    color: vars.color.textMuted,
    borderRadius: "4px",
    padding: "2px 0",
  },
});

export const composerInput = style({
  position: "relative",
  zIndex: 1,
  width: "100%",
  height: "100%",
  border: "none",
  backgroundColor: "transparent",
  outline: "none",
  padding: 0,
  fontSize: "14px",
  fontWeight: 500,
  lineHeight: "42px",
  color: "transparent",
  caretColor: vars.color.text,
  "@media": {
    "(max-width: 760px)": {
      fontSize: "16px",
    },
  },
  selectors: {
    "&::placeholder": {
      color: vars.color.textSubtle,
      fontWeight: 400,
    },
  },
});

export const composerInputPlain = style({
  color: vars.color.text,
});

export const rightSlot = style({
  display: "flex",
  alignItems: "center",
  gap: "4px",
  flexShrink: 0,
});

export const inlineChip = style({
  display: "inline-flex",
  alignItems: "center",
  gap: "4px",
  padding: "4px 8px",
  borderRadius: vars.radius.full,
  border: "none",
  backgroundColor: vars.color.accentSoft,
  color: vars.color.accent,
  fontSize: "12px",
  fontWeight: 600,
  fontVariantNumeric: "tabular-nums",
  cursor: "pointer",
  whiteSpace: "nowrap",
  selectors: {
    "&:hover": {
      opacity: 0.9,
    },
  },
  "@media": {
    "(max-width: 520px)": {
      padding: "3px 6px",
      fontSize: "11px",
      gap: "3px",
    },
  },
});

export const inlineIconPill = style({
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  width: "26px",
  height: "26px",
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
    '&[data-open="true"]': {
      backgroundColor: vars.color.surfaceMuted,
      color: vars.color.text,
    },
  },
});

export const captionRow = style({
  display: "flex",
  justifyContent: "space-between",
  alignItems: "center",
  gap: vars.space.sm,
  padding: "5px 4px 0",
  minHeight: "22px",
});

export const activeMetaHints = style({
  display: "flex",
  alignItems: "center",
  flexWrap: "wrap",
  gap: "6px",
  fontSize: "11px",
  color: vars.color.textSubtle,
});

export const notesToggle = style({
  marginLeft: "auto",
  border: "none",
  backgroundColor: "transparent",
  color: vars.color.textSubtle,
  fontSize: "11px",
  fontWeight: 500,
  cursor: "pointer",
  padding: "2px 4px",
  borderRadius: vars.radius.sm,
  selectors: {
    "&:hover": {
      color: vars.color.text,
      backgroundColor: vars.color.surfaceHover,
    },
  },
});

export const notesArea = style({
  width: "100%",
  marginTop: "6px",
  padding: "8px 12px",
  borderRadius: vars.radius.md,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
  fontSize: "13px",
  lineHeight: 1.45,
  resize: "vertical",
  minHeight: "64px",
  outline: "none",
  selectors: {
    "&:focus": {
      borderColor: vars.color.accent,
    },
    "&::placeholder": {
      color: vars.color.textSubtle,
    },
  },
});

export const popover = style({
  position: "absolute",
  top: "48px",
  right: 0,
  zIndex: 40,
  width: "260px",
  padding: "10px",
  borderRadius: vars.radius.md,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
  boxShadow: "0 10px 28px rgba(0, 0, 0, 0.14)",
  display: "flex",
  flexDirection: "column",
  gap: "10px",
  "@media": {
    "(max-width: 520px)": {
      left: 0,
      right: 0,
      width: "auto",
    },
  },
});

export const popoverSection = style({
  display: "flex",
  flexDirection: "column",
  gap: "6px",
});

export const popoverLabel = style({
  fontSize: "11px",
  fontWeight: 600,
  color: vars.color.textSubtle,
  padding: "0 2px",
});

export const flagRow = style({
  display: "grid",
  gridTemplateColumns: "repeat(4, 1fr)",
  gap: "4px",
});

export const flagBtn = styleVariants({
  Q1: {
    display: "grid",
    placeItems: "center",
    height: "32px",
    borderRadius: vars.radius.sm,
    border: `1px solid transparent`,
    backgroundColor: "transparent",
    color: vars.color.q1,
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
    display: "grid",
    placeItems: "center",
    height: "32px",
    borderRadius: vars.radius.sm,
    border: `1px solid transparent`,
    backgroundColor: "transparent",
    color: vars.color.q2,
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
    display: "grid",
    placeItems: "center",
    height: "32px",
    borderRadius: vars.radius.sm,
    border: `1px solid transparent`,
    backgroundColor: "transparent",
    color: vars.color.q3,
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
    display: "grid",
    placeItems: "center",
    height: "32px",
    borderRadius: vars.radius.sm,
    border: `1px solid transparent`,
    backgroundColor: "transparent",
    color: vars.color.q4,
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

export const dateQuickRow = style({
  display: "flex",
  gap: "4px",
});

export const dateQuickBtn = style({
  flex: 1,
  padding: "5px 6px",
  borderRadius: vars.radius.sm,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: "transparent",
  color: vars.color.textMuted,
  fontSize: "11px",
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

export const popoverDivider = style({
  height: "1px",
  backgroundColor: vars.color.border,
});

export const popoverSelect = style({
  width: "100%",
  padding: "6px 8px",
  borderRadius: vars.radius.sm,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.bg,
  fontSize: "12px",
  outline: "none",
  selectors: {
    "&:focus": {
      borderColor: vars.color.accent,
    },
  },
});

export const visRow = style({
  display: "grid",
  gridTemplateColumns: "1fr 1fr",
  gap: "4px",
});

export const visBtn = style({
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  gap: "5px",
  padding: "6px 8px",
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

export const tagSuggestMenu = style({
  position: "absolute",
  top: "72px",
  left: "12px",
  zIndex: 45,
  minWidth: "180px",
  maxWidth: "260px",
  padding: "4px",
  borderRadius: vars.radius.md,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
  boxShadow: "0 10px 28px rgba(0, 0, 0, 0.14)",
  display: "flex",
  flexDirection: "column",
  gap: "2px",
});

export const tagSuggestItem = style({
  display: "flex",
  alignItems: "center",
  gap: "6px",
  width: "100%",
  padding: "6px 8px",
  borderRadius: vars.radius.sm,
  border: "none",
  backgroundColor: "transparent",
  color: vars.color.text,
  fontSize: "13px",
  textAlign: "left",
  cursor: "pointer",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
    },
  },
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
  transition: `background-color 0.14s ease, opacity 0.24s ${easeOutExpo}`,
  selectors: {
    "&:last-child": {
      borderBottom: "none",
    },
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
    },
    '&[data-completing="true"]': {
      animation: `${rowExit} 0.38s ${easeOutExpo} 0.12s forwards`,
    },
  },
});

export const checkBtn = style({
  position: "relative",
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
  transition: `background-color 0.16s ${easeOutExpo}, border-color 0.16s ${easeOutExpo}, transform 0.12s ease`,
  selectors: {
    "&:hover": {
      borderColor: vars.color.accent,
      backgroundColor: vars.color.accentSoft,
    },
    "&:active": {
      transform: "scale(0.88)",
    },
    '&[data-done="true"]': {
      backgroundColor: vars.color.accent,
      borderColor: vars.color.accent,
    },
    '&[data-just-done="true"]': {
      animation: `${checkPop} 0.32s ${easeOutExpo}`,
    },
    '&[data-just-done="true"]::after': {
      content: '""',
      position: "absolute",
      inset: "-2px",
      borderRadius: vars.radius.full,
      border: `2px solid ${vars.color.accent}`,
      pointerEvents: "none",
      animation: `${ringBurst} 0.44s ${easeOutExpo} forwards`,
    },
  },
});

export const checkIcon = style({
  display: "grid",
  placeItems: "center",
  animation: `${checkmarkDraw} 0.24s ${easeOutExpo}`,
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
  transition: `color 0.2s ${easeOutExpo}, opacity 0.2s ${easeOutExpo}`,
  selectors: {
    '&[data-done="true"]': {
      textDecoration: "line-through",
      color: vars.color.textSubtle,
      opacity: 0.78,
    },
  },
});

export const metaRow = style({
  display: "flex",
  alignItems: "center",
  flexWrap: "wrap",
  gap: "6px",
});

export const rightDate = style({
  fontSize: "12px",
  fontWeight: 500,
  color: vars.color.accent,
  fontVariantNumeric: "tabular-nums",
  whiteSpace: "nowrap",
});

export const delBtn = style({
  border: "none",
  backgroundColor: "transparent",
  color: vars.color.textSubtle,
  cursor: "pointer",
  padding: "4px",
  borderRadius: vars.radius.sm,
  opacity: 0.45,
  transition: "opacity 0.12s ease, background-color 0.12s ease, color 0.12s ease",
  selectors: {
    "&:hover": {
      opacity: 1,
      backgroundColor: vars.color.dangerSoft,
      color: vars.color.danger,
    },
  },
});

import { keyframes, style } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

const pulse = keyframes({
  "0%, 100%": { transform: "scale(1)", opacity: 1 },
  "50%": { transform: "scale(1.08)", opacity: 0.78 },
});

export const fab = style({
  position: "fixed",
  right: "20px",
  bottom: "24px",
  width: "52px",
  height: "52px",
  borderRadius: vars.radius.full,
  border: "none",
  backgroundColor: vars.color.accent,
  color: vars.color.accentText,
  display: "flex",
  alignItems: "center",
  justifyContent: "center",
  cursor: "pointer",
  boxShadow: "0 6px 20px rgba(0, 0, 0, 0.18)",
  zIndex: 40,
  transition: "transform 0.15s ease, background-color 0.15s ease",
  ":hover": {
    backgroundColor: vars.color.accentHover,
    transform: "translateY(-1px)",
  },
  ":active": {
    transform: "scale(0.96)",
  },
  "@media": {
    "(max-width: 760px)": {
      right: "16px",
      bottom: "calc(72px + env(safe-area-inset-bottom, 0px))",
      width: "48px",
      height: "48px",
    },
  },
});

export const backdrop = style({
  position: "fixed",
  inset: 0,
  backgroundColor: "rgba(0, 0, 0, 0.42)",
  display: "flex",
  alignItems: "flex-end",
  justifyContent: "center",
  zIndex: 80,
  padding: vars.space.md,
  "@media": {
    "(min-width: 761px)": {
      alignItems: "center",
    },
    "(max-width: 760px)": {
      padding: 0,
    },
  },
});

export const sheet = style({
  width: "100%",
  maxWidth: "520px",
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.border}`,
  borderRadius: vars.radius.lg,
  padding: vars.space.lg,
  display: "flex",
  flexDirection: "column",
  gap: vars.space.md,
  boxShadow: "0 16px 40px rgba(0, 0, 0, 0.25)",
  "@media": {
    "(max-width: 760px)": {
      borderRadius: `${vars.radius.lg} ${vars.radius.lg} 0 0`,
      paddingBottom: "calc(20px + env(safe-area-inset-bottom, 0px))",
    },
  },
});

export const header = style({
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: vars.space.sm,
});

export const titleRow = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
});

export const heading = style({
  margin: 0,
  fontSize: "16px",
  fontWeight: 600,
});

export const closeBtn = style({
  border: "none",
  background: "transparent",
  color: vars.color.textMuted,
  cursor: "pointer",
  padding: "6px",
  borderRadius: vars.radius.sm,
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  ":hover": {
    backgroundColor: vars.color.surfaceHover,
    color: vars.color.text,
  },
});

export const inputRow = style({
  display: "flex",
  alignItems: "flex-end",
  gap: vars.space.sm,
});

export const textarea = style({
  flex: 1,
  minHeight: "64px",
  maxHeight: "140px",
  resize: "none",
  borderRadius: vars.radius.md,
  border: `1px solid ${vars.color.borderStrong}`,
  backgroundColor: vars.color.bg,
  color: vars.color.text,
  padding: "10px 12px",
  fontSize: "14px",
  lineHeight: 1.45,
});

export const micBtn = style({
  width: "44px",
  height: "44px",
  flexShrink: 0,
  borderRadius: vars.radius.full,
  border: `1px solid ${vars.color.borderStrong}`,
  backgroundColor: vars.color.surfaceMuted,
  color: vars.color.text,
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  cursor: "pointer",
  selectors: {
    '&[data-listening="true"]': {
      backgroundColor: vars.color.danger,
      borderColor: vars.color.danger,
      color: "#ffffff",
      animation: `${pulse} 1.3s ease-in-out infinite`,
    },
  },
});

export const footerRow = style({
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: vars.space.sm,
});

export const hint = style({
  margin: 0,
  fontSize: "12px",
  color: vars.color.textMuted,
});

export const errorBox = style({
  fontSize: "13px",
  color: vars.color.danger,
  backgroundColor: vars.color.dangerSoft,
  borderRadius: vars.radius.md,
  padding: "10px 12px",
});

export const replyBox = style({
  fontSize: "13.5px",
  lineHeight: 1.45,
  color: vars.color.text,
  backgroundColor: vars.color.surfaceMuted,
  borderRadius: vars.radius.md,
  padding: "10px 12px",
});

export const receiptsList = style({
  display: "flex",
  flexDirection: "column",
  gap: vars.space.sm,
});

export const receiptCard = style({
  border: `1px solid ${vars.color.border}`,
  borderRadius: vars.radius.md,
  padding: "10px 12px",
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: vars.space.sm,
  backgroundColor: vars.color.bg,
});

export const receiptMeta = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
  minWidth: 0,
});

export const receiptBadge = style({
  width: "28px",
  height: "28px",
  flexShrink: 0,
  borderRadius: vars.radius.sm,
  backgroundColor: vars.color.accentSoft,
  color: vars.color.accent,
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
});

export const receiptText = style({
  minWidth: 0,
  display: "flex",
  flexDirection: "column",
  gap: "2px",
});

export const receiptType = style({
  fontSize: "11px",
  fontWeight: 600,
  textTransform: "uppercase",
  letterSpacing: "0.04em",
  color: vars.color.textSubtle,
});

export const receiptSummary = style({
  fontSize: "13px",
  color: vars.color.text,
  overflow: "hidden",
  textOverflow: "ellipsis",
  whiteSpace: "nowrap",
});

export const receiptActions = style({
  display: "flex",
  alignItems: "center",
  gap: "4px",
  flexShrink: 0,
});

export const smallActionBtn = style({
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
  color: vars.color.textMuted,
  borderRadius: vars.radius.sm,
  padding: "4px 8px",
  fontSize: "12px",
  cursor: "pointer",
  display: "inline-flex",
  alignItems: "center",
  gap: "4px",
  ":hover": {
    color: vars.color.text,
    borderColor: vars.color.borderStrong,
  },
  ":disabled": {
    opacity: 0.5,
    cursor: "default",
  },
});

export const setupPrompt = style({
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: vars.space.sm,
  fontSize: "13px",
  color: vars.color.textMuted,
  backgroundColor: vars.color.surfaceMuted,
  borderRadius: vars.radius.md,
  padding: "10px 12px",
});

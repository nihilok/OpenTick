import { style } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const shell = style({
  display: "grid",
  gridTemplateColumns: "60px 1fr",
  minHeight: "100vh",
  backgroundColor: vars.color.bg,
  color: vars.color.text,
  "@media": {
    "(max-width: 760px)": {
      display: "flex",
      flexDirection: "column",
      position: "fixed",
      inset: 0,
      width: "100%",
      height: "100%",
      minHeight: 0,
      overflow: "hidden",
    },
  },
});

export const rail = style({
  display: "flex",
  flexDirection: "column",
  alignItems: "center",
  justifyContent: "space-between",
  padding: `${vars.space.md} 0`,
  backgroundColor: vars.color.surface,
  borderRight: `1px solid ${vars.color.border}`,
  position: "sticky",
  top: 0,
  height: "100vh",
  zIndex: 25,
  "@media": {
    "(max-width: 760px)": {
      display: "none",
    },
  },
});

export const railTop = style({
  display: "flex",
  flexDirection: "column",
  alignItems: "center",
  gap: vars.space.lg,
});

export const brandDot = style({
  width: "32px",
  height: "32px",
  borderRadius: vars.radius.md,
  backgroundColor: vars.color.accent,
  color: vars.color.accentText,
  display: "grid",
  placeItems: "center",
  flexShrink: 0,
});

export const navList = style({
  display: "flex",
  flexDirection: "column",
  alignItems: "center",
  gap: "6px",
});

export const navButton = style({
  display: "grid",
  placeItems: "center",
  width: "38px",
  height: "38px",
  borderRadius: vars.radius.md,
  border: "none",
  backgroundColor: "transparent",
  color: vars.color.textMuted,
  cursor: "pointer",
  transition: "background-color 0.14s ease, color 0.14s ease",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
      color: vars.color.text,
    },
    '&[data-active="true"]': {
      backgroundColor: vars.color.accentSoft,
      color: vars.color.accent,
    },
  },
});

export const railFooter = style({
  display: "flex",
  flexDirection: "column",
  alignItems: "center",
  gap: "8px",
  paddingTop: vars.space.sm,
  borderTop: `1px solid ${vars.color.border}`,
  width: "38px",
});

export const avatar = style({
  width: "30px",
  height: "30px",
  borderRadius: vars.radius.full,
  backgroundColor: vars.color.surfaceMuted,
  border: `1px solid ${vars.color.border}`,
  color: vars.color.text,
  fontSize: "12px",
  fontWeight: 700,
  display: "grid",
  placeItems: "center",
  userSelect: "none",
});

export const iconBtn = style({
  display: "grid",
  placeItems: "center",
  width: "34px",
  height: "34px",
  borderRadius: vars.radius.sm,
  border: "none",
  backgroundColor: "transparent",
  color: vars.color.textMuted,
  cursor: "pointer",
  transition: "background-color 0.14s ease, color 0.14s ease",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
      color: vars.color.text,
    },
  },
});

export const mobileHeader = style({
  display: "none",
  "@media": {
    "(max-width: 760px)": {
      display: "flex",
      flex: "0 0 auto",
      alignItems: "center",
      justifyContent: "space-between",
      height: "calc(52px + env(safe-area-inset-top, 0px))",
      padding: `env(safe-area-inset-top, 0px) ${vars.space.md} 0`,
      backgroundColor: vars.color.surface,
      borderBottom: `1px solid ${vars.color.border}`,
      zIndex: 25,
    },
  },
});

export const mobileHeaderLeft = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
});

export const mobileBrandText = style({
  fontSize: "15px",
  fontWeight: 700,
  letterSpacing: "-0.02em",
});

export const mobileHeaderRight = style({
  display: "flex",
  alignItems: "center",
  gap: "2px",
});

export const main = style({
  padding: `${vars.space.xl} ${vars.space.xl}`,
  maxWidth: "1180px",
  width: "100%",
  margin: "0 auto",
  "@media": {
    "(max-width: 760px)": {
      flex: "1 1 auto",
      minHeight: 0,
      overflowY: "auto",
      overflowX: "hidden",
      overscrollBehaviorY: "contain",
      WebkitOverflowScrolling: "touch",
      padding: `${vars.space.md} ${vars.space.md} ${vars.space.lg}`,
    },
  },
});

export const mobileBar = style({
  display: "none",
  "@media": {
    "(max-width: 760px)": {
      display: "flex",
      flex: "0 0 auto",
      justifyContent: "space-around",
      alignItems: "center",
      height: "calc(60px + env(safe-area-inset-bottom, 0px))",
      paddingBottom: "env(safe-area-inset-bottom, 0px)",
      backgroundColor: vars.color.surface,
      borderTop: `1px solid ${vars.color.border}`,
      zIndex: 25,
    },
  },
});

export const mobileTab = style({
  display: "flex",
  flexDirection: "column",
  alignItems: "center",
  gap: "2px",
  border: "none",
  backgroundColor: "transparent",
  color: vars.color.textSubtle,
  fontSize: "11px",
  fontWeight: 500,
  padding: "6px 10px",
  cursor: "pointer",
  flex: 1,
  minWidth: 0,
  selectors: {
    '&[data-active="true"]': {
      color: vars.color.accent,
      fontWeight: 600,
    },
  },
});

export const moreBackdrop = style({
  position: "fixed",
  inset: 0,
  backgroundColor: "rgba(0, 0, 0, 0.35)",
  zIndex: 60,
  display: "flex",
  alignItems: "flex-end",
  justifyContent: "center",
});

export const moreSheet = style({
  width: "100%",
  maxWidth: "480px",
  backgroundColor: vars.color.surface,
  borderTopLeftRadius: "18px",
  borderTopRightRadius: "18px",
  border: `1px solid ${vars.color.border}`,
  borderBottom: "none",
  padding: `${vars.space.md} ${vars.space.md} calc(${vars.space.lg} + env(safe-area-inset-bottom, 0px))`,
  boxShadow: "0 -12px 32px rgba(0, 0, 0, 0.18)",
  display: "flex",
  flexDirection: "column",
  gap: vars.space.sm,
});

export const moreHandle = style({
  width: "36px",
  height: "4px",
  borderRadius: vars.radius.full,
  backgroundColor: vars.color.borderStrong,
  margin: "0 auto 4px",
});

export const moreHeader = style({
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: vars.space.sm,
  paddingBottom: vars.space.xs,
  borderBottom: `1px solid ${vars.color.border}`,
});

export const moreTitle = style({
  margin: 0,
  fontSize: "14px",
  fontWeight: 700,
});

export const moreLinkBtn = style({
  display: "inline-flex",
  alignItems: "center",
  gap: "5px",
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surfaceMuted,
  color: vars.color.text,
  borderRadius: vars.radius.md,
  padding: "5px 10px",
  fontSize: "12px",
  fontWeight: 500,
  cursor: "pointer",
});

export const moreGrid = style({
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  gap: vars.space.sm,
});

export const moreNavBtn = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
  padding: `${vars.space.md} ${vars.space.md}`,
  borderRadius: vars.radius.md,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.bg,
  color: vars.color.text,
  fontSize: "13px",
  fontWeight: 500,
  cursor: "pointer",
  textAlign: "left",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
    },
    '&[data-active="true"]': {
      borderColor: vars.color.accent,
      backgroundColor: vars.color.accentSoft,
      color: vars.color.accent,
      fontWeight: 600,
    },
  },
});

export const customRow = style({
  display: "flex",
  alignItems: "center",
  justifyContent: "space-between",
  gap: vars.space.sm,
  padding: "8px 10px",
  borderRadius: vars.radius.md,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.bg,
});

export const customLabel = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
  fontSize: "13px",
  fontWeight: 500,
  flex: 1,
  minWidth: 0,
  cursor: "pointer",
});

export const customOrderBtns = style({
  display: "inline-flex",
  alignItems: "center",
  gap: "2px",
});

export const customOrderBtn = style({
  display: "inline-grid",
  placeItems: "center",
  width: "26px",
  height: "26px",
  borderRadius: vars.radius.sm,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: vars.color.surface,
  color: vars.color.textMuted,
  cursor: "pointer",
  selectors: {
    "&:disabled": {
      opacity: 0.35,
      cursor: "not-allowed",
    },
  },
});

export const customHint = style({
  margin: 0,
  fontSize: "12px",
  color: vars.color.textMuted,
});

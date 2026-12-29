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
      gridTemplateColumns: "1fr",
      paddingTop: "calc(52px + env(safe-area-inset-top, 0px))",
      paddingBottom: "calc(68px + env(safe-area-inset-bottom, 0px))",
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
      alignItems: "center",
      justifyContent: "space-between",
      position: "fixed",
      top: 0,
      left: 0,
      right: 0,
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
      padding: `${vars.space.md} ${vars.space.md} ${vars.space.lg}`,
    },
  },
});

export const mobileBar = style({
  display: "none",
  "@media": {
    "(max-width: 760px)": {
      display: "flex",
      justifyContent: "space-around",
      alignItems: "center",
      position: "fixed",
      bottom: 0,
      left: 0,
      right: 0,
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
  selectors: {
    '&[data-active="true"]': {
      color: vars.color.accent,
      fontWeight: 600,
    },
  },
});

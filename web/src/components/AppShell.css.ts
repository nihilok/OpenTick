import { style } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const shell = style({
  display: "grid",
  gridTemplateColumns: "228px 1fr",
  minHeight: "100vh",
  backgroundColor: vars.color.bg,
  color: vars.color.text,
  "@media": {
    "(max-width: 760px)": {
      gridTemplateColumns: "1fr",
      paddingBottom: "68px",
    },
  },
});

export const sidebar = style({
  display: "flex",
  flexDirection: "column",
  justifyContent: "space-between",
  padding: vars.space.lg,
  backgroundColor: vars.color.surface,
  borderRight: `1px solid ${vars.color.border}`,
  position: "sticky",
  top: 0,
  height: "100vh",
  "@media": {
    "(max-width: 760px)": {
      display: "none",
    },
  },
});

export const brand = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
  fontSize: "17px",
  fontWeight: 700,
  letterSpacing: "-0.02em",
  marginBottom: vars.space.xl,
});

export const brandDot = style({
  width: "24px",
  height: "24px",
  borderRadius: vars.radius.sm,
  backgroundColor: vars.color.accent,
  color: vars.color.accentText,
  display: "grid",
  placeItems: "center",
});

export const navList = style({
  display: "flex",
  flexDirection: "column",
  gap: "4px",
});

export const navButton = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
  width: "100%",
  padding: `${vars.space.sm} ${vars.space.md}`,
  borderRadius: vars.radius.md,
  border: "none",
  backgroundColor: "transparent",
  color: vars.color.textMuted,
  fontSize: "14px",
  fontWeight: 500,
  cursor: "pointer",
  textAlign: "left",
  transition: "background-color 0.12s ease, color 0.12s ease",
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
      color: vars.color.text,
    },
    '&[data-active="true"]': {
      backgroundColor: vars.color.accentSoft,
      color: vars.color.accent,
      fontWeight: 600,
    },
  },
});

export const sidebarFooter = style({
  display: "flex",
  flexDirection: "column",
  gap: vars.space.sm,
  paddingTop: vars.space.md,
  borderTop: `1px solid ${vars.color.border}`,
});

export const userCard = style({
  display: "flex",
  flexDirection: "column",
  gap: "2px",
  padding: `0 ${vars.space.xs}`,
});

export const userName = style({
  fontSize: "13px",
  fontWeight: 600,
});

export const userMeta = style({
  fontSize: "12px",
  color: vars.color.textSubtle,
});

export const footerActions = style({
  display: "flex",
  gap: vars.space.xs,
});

export const iconBtn = style({
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  gap: "6px",
  padding: "6px 10px",
  borderRadius: vars.radius.sm,
  border: `1px solid ${vars.color.border}`,
  backgroundColor: "transparent",
  color: vars.color.textMuted,
  fontSize: "12px",
  fontWeight: 500,
  cursor: "pointer",
  flex: 1,
  selectors: {
    "&:hover": {
      backgroundColor: vars.color.surfaceHover,
      color: vars.color.text,
    },
  },
});

export const main = style({
  padding: `${vars.space.xl} ${vars.space.xl}`,
  maxWidth: "1080px",
  width: "100%",
  margin: "0 auto",
  "@media": {
    "(max-width: 760px)": {
      padding: `${vars.space.lg} ${vars.space.md}`,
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
      height: "60px",
      backgroundColor: vars.color.surface,
      borderTop: `1px solid ${vars.color.border}`,
      zIndex: 20,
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
  padding: "6px 12px",
  cursor: "pointer",
  selectors: {
    '&[data-active="true"]': {
      color: vars.color.accent,
      fontWeight: 600,
    },
  },
});

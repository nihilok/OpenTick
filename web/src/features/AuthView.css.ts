import { style } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const page = style({
  display: "grid",
  placeItems: "center",
  minHeight: "100vh",
  padding: vars.space.lg,
  backgroundColor: vars.color.bg,
  color: vars.color.text,
});

export const card = style({
  width: "100%",
  maxWidth: "380px",
  padding: vars.space.xl,
  borderRadius: vars.radius.lg,
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.border}`,
  display: "flex",
  flexDirection: "column",
  gap: vars.space.lg,
});

export const header = style({
  display: "flex",
  flexDirection: "column",
  gap: "6px",
});

export const logoRow = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
  fontSize: "20px",
  fontWeight: 700,
  letterSpacing: "-0.02em",
});

export const logoMark = style({
  width: "28px",
  height: "28px",
  borderRadius: vars.radius.sm,
  backgroundColor: vars.color.accent,
  color: vars.color.accentText,
  display: "grid",
  placeItems: "center",
});

export const subtitle = style({
  margin: 0,
  fontSize: "13px",
  color: vars.color.textMuted,
});

export const form = style({
  display: "flex",
  flexDirection: "column",
  gap: vars.space.md,
});

export const field = style({
  display: "flex",
  flexDirection: "column",
  gap: "6px",
});

export const label = style({
  fontSize: "12px",
  fontWeight: 600,
  color: vars.color.textMuted,
});

export const input = style({
  width: "100%",
  padding: "10px 12px",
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

export const submit = style({
  marginTop: "4px",
  padding: "10px 14px",
  borderRadius: vars.radius.sm,
  border: "none",
  backgroundColor: vars.color.accent,
  color: vars.color.accentText,
  fontSize: "14px",
  fontWeight: 600,
  cursor: "pointer",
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

export const errorBox = style({
  padding: "10px 12px",
  borderRadius: vars.radius.sm,
  backgroundColor: vars.color.dangerSoft,
  color: vars.color.danger,
  fontSize: "13px",
});

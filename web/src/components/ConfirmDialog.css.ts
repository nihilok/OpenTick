import { style } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const backdrop = style({
  position: "fixed",
  inset: 0,
  zIndex: 90,
  backgroundColor: "rgba(0, 0, 0, 0.45)",
  display: "flex",
  alignItems: "center",
  justifyContent: "center",
  padding: vars.space.md,
});

export const dialog = style({
  width: "100%",
  maxWidth: "380px",
  backgroundColor: vars.color.surface,
  border: `1px solid ${vars.color.borderStrong}`,
  borderRadius: vars.radius.lg,
  padding: vars.space.lg,
  boxShadow: "0 16px 40px rgba(0, 0, 0, 0.24)",
  display: "flex",
  flexDirection: "column",
  gap: vars.space.sm,
});

export const title = style({
  margin: 0,
  fontSize: "16px",
  fontWeight: 700,
  color: vars.color.text,
});

export const message = style({
  margin: 0,
  fontSize: "13px",
  lineHeight: 1.5,
  color: vars.color.textMuted,
});

export const actions = style({
  display: "flex",
  justifyContent: "flex-end",
  gap: vars.space.sm,
  marginTop: vars.space.sm,
});

export const dangerBtn = style({
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  padding: "8px 14px",
  borderRadius: vars.radius.md,
  border: "none",
  backgroundColor: vars.color.danger,
  color: "#ffffff",
  fontSize: "13px",
  fontWeight: 600,
  cursor: "pointer",
  selectors: {
    "&:hover": {
      filter: "brightness(0.92)",
    },
    "&:disabled": {
      opacity: 0.6,
      cursor: "not-allowed",
    },
  },
});

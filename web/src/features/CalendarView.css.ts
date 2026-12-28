import { style } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const dayGroup = style({
  display: "flex",
  flexDirection: "column",
  gap: vars.space.sm,
  marginBottom: vars.space.lg,
});

export const dayHeading = style({
  margin: 0,
  fontSize: "13px",
  fontWeight: 700,
  color: vars.color.textMuted,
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
  alignItems: "flex-start",
  justifyContent: "space-between",
  gap: vars.space.md,
  padding: `${vars.space.md} ${vars.space.lg}`,
  borderBottom: `1px solid ${vars.color.border}`,
  selectors: {
    "&:last-child": {
      borderBottom: "none",
    },
  },
});

export const eventBody = style({
  display: "flex",
  flexDirection: "column",
  gap: "4px",
  minWidth: 0,
  flex: 1,
});

export const eventTitle = style({
  fontSize: "14px",
  fontWeight: 600,
});

export const eventMeta = style({
  display: "flex",
  flexWrap: "wrap",
  gap: "8px",
  alignItems: "center",
  fontSize: "12px",
  color: vars.color.textMuted,
});

export const timeBadge = style({
  fontSize: "12px",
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
  textDecoration: "none",
  selectors: {
    "&:hover": {
      textDecoration: "underline",
    },
  },
});

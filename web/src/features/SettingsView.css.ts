import { style } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const stack = style({
  display: "flex",
  flexDirection: "column",
  gap: vars.space.lg,
});

export const sectionTitle = style({
  margin: "0 0 6px",
  fontSize: "16px",
  fontWeight: 700,
});

export const sectionSub = style({
  margin: `0 0 ${vars.space.md}`,
  fontSize: "13px",
  color: vars.color.textMuted,
});

export const row = style({
  display: "flex",
  justifyContent: "space-between",
  alignItems: "center",
  gap: vars.space.md,
  padding: `${vars.space.md} 0`,
  borderBottom: `1px solid ${vars.color.border}`,
  flexWrap: "wrap",
  selectors: {
    "&:last-child": {
      borderBottom: "none",
      paddingBottom: 0,
    },
  },
});

export const info = style({
  display: "flex",
  flexDirection: "column",
  gap: "4px",
});

export const providerName = style({
  fontSize: "14px",
  fontWeight: 600,
});

export const actions = style({
  display: "flex",
  gap: vars.space.sm,
  alignItems: "center",
  flexWrap: "wrap",
});

export const summaryBox = style({
  marginTop: vars.space.md,
  padding: vars.space.md,
  borderRadius: vars.radius.md,
  backgroundColor: vars.color.surfaceMuted,
  fontSize: "13px",
  lineHeight: 1.5,
  fontVariantNumeric: "tabular-nums",
});

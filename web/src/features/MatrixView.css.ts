import { style } from "@vanilla-extract/css";
import { vars } from "../theme/tokens.css";

export const grid = style({
  display: "grid",
  gridTemplateColumns: "repeat(2, minmax(0, 1fr))",
  gap: vars.space.lg,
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
  padding: vars.space.lg,
  display: "flex",
  flexDirection: "column",
  gap: vars.space.md,
  minHeight: "220px",
});

export const qHeader = style({
  display: "flex",
  justifyContent: "space-between",
  alignItems: "center",
});

export const qTitleGroup = style({
  display: "flex",
  flexDirection: "column",
  gap: "2px",
});

export const qTitle = style({
  fontSize: "15px",
  fontWeight: 700,
});

export const qSub = style({
  fontSize: "12px",
  color: vars.color.textSubtle,
});

export const itemList = style({
  display: "flex",
  flexDirection: "column",
  gap: vars.space.sm,
});

export const item = style({
  display: "flex",
  alignItems: "center",
  gap: vars.space.sm,
  padding: "9px 11px",
  borderRadius: vars.radius.md,
  backgroundColor: vars.color.bg,
  border: `1px solid ${vars.color.border}`,
});

export const checkCircle = style({
  width: "16px",
  height: "16px",
  borderRadius: vars.radius.full,
  border: `1.5px solid ${vars.color.borderStrong}`,
  backgroundColor: "transparent",
  cursor: "pointer",
  flexShrink: 0,
  selectors: {
    "&:hover": {
      borderColor: vars.color.accent,
      backgroundColor: vars.color.accentSoft,
    },
  },
});

export const itemTitle = style({
  flex: 1,
  fontSize: "13px",
  fontWeight: 500,
});

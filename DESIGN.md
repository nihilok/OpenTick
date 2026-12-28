---
name: OpenTick
description: Calm, self-hosted household task, habit, calendar, and Eisenhower Matrix planner with minimal TickTick-inspired capture UX.
colors:
  forest-accent: "#2d5a4c"
  forest-accent-hover: "#23473c"
  forest-accent-soft: "#e4eee9"
  stone-bg: "#f7f6f2"
  paper-surface: "#ffffff"
  stone-hover: "#f2f0ea"
  stone-muted: "#efede6"
  stone-border: "#e4e1d8"
  stone-border-strong: "#cfc9bc"
  ink-primary: "#1c1b18"
  ink-muted: "#5c5950"
  ink-subtle: "#868176"
  accent-text: "#ffffff"
  danger: "#b83b32"
  danger-soft: "#fae9e7"
  success: "#2d6a4f"
  success-soft: "#e6f2ec"
  quadrant-q1: "#b44332"
  quadrant-q1-soft: "#fbedea"
  quadrant-q2: "#2b5c8a"
  quadrant-q2-soft: "#e9f1f8"
  quadrant-q3: "#9a6b16"
  quadrant-q3-soft: "#faf3e3"
  quadrant-q4: "#5f635d"
  quadrant-q4-soft: "#eff0ed"
  dark-bg: "#141413"
  dark-surface: "#1c1c1a"
  dark-surface-hover: "#242421"
  dark-surface-muted: "#282824"
  dark-border: "#2e2e29"
  dark-border-strong: "#3f3f38"
  dark-ink: "#f1efe8"
  dark-ink-muted: "#a8a498"
  dark-ink-subtle: "#757268"
  dark-accent: "#5fa891"
  dark-accent-soft: "#1d3029"
typography:
  title:
    fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
    fontSize: "24px"
    fontWeight: 700
    letterSpacing: "-0.025em"
  brand:
    fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
    fontSize: "17px"
    fontWeight: 700
    letterSpacing: "-0.02em"
  body:
    fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
    fontSize: "14px"
    fontWeight: 500
  label:
    fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
    fontSize: "12px"
    fontWeight: 500
  badge:
    fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
    fontSize: "11px"
    fontWeight: 600
  mono:
    fontFamily: '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace'
    fontSize: "12px"
rounded:
  sm: "6px"
  md: "10px"
  lg: "14px"
  full: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "14px"
  lg: "20px"
  xl: "28px"
components:
  button-primary:
    backgroundColor: "{colors.forest-accent}"
    textColor: "{colors.accent-text}"
    rounded: "{rounded.sm}"
    padding: "8px 14px"
  button-primary-hover:
    backgroundColor: "{colors.forest-accent-hover}"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.ink-muted}"
    rounded: "{rounded.sm}"
    padding: "6px 10px"
  pill-active:
    backgroundColor: "{colors.forest-accent-soft}"
    textColor: "{colors.forest-accent}"
    rounded: "{rounded.full}"
    padding: "5px 11px"
  task-input-idle:
    backgroundColor: "{colors.paper-surface}"
    textColor: "{colors.ink-subtle}"
    rounded: "{rounded.md}"
    padding: "10px 14px"
    height: "42px"
  card:
    backgroundColor: "{colors.paper-surface}"
    rounded: "{rounded.lg}"
    padding: "20px"
---

# Design System: OpenTick

## Overview
**Creative North Star: "The Quiet Household Desk"**

OpenTick pairs the calm warmth of its incumbent stone-and-forest palette with the frictionless, single-line task-capture UX observed in TickTick across desktop (`1440×900`) and mobile (`390×844`). The priority is interaction speed and visual quiet—never decorative color or power-user chrome.

Every surface earns its space by answering one question quickly: what needs doing today, who owns it, and is it shared with the household or private? Secondary controls (priority flags, assignee, visibility, notes, tags) stay tucked behind progressive disclosure until actively requested.

**Key Characteristics:**
- Single-line task capture at rest on both desktop and mobile (`+ Add task to "<list>"`, Enter to save).
- Inline natural-language parsing (`today`, `tomorrow`, weekdays, `#tag`, `!1`–`!4`) instead of permanent rows of form controls.
- Warm neutral surfaces (`#f7f6f2` light / `#141413` dark) with forest-green accents (`#2d5a4c` / `#5fa891`) and flat hairline borders rather than heavy shadows.
- Explicit rejection of AI prompt clutter, Pomodoro/sticky-note side rails, and theme-picker bloat.

## Colors
OpenTick keeps its warm stone and forest-green palette across light and dark modes (defined in [web/src/theme/tokens.css.ts](file:///home/mj/Code/OpenTick/web/src/theme/tokens.css.ts)). Color is reserved for active states, quadrant triage, and inline parsed tokens—not filled backgrounds on whole sections.

### Primary
- **Forest Accent** (`#2d5a4c` light / `#5fa891` dark): Primary actions, active nav highlight, focused input ring, completed checkmarks, and inline parsed date pills.
- **Forest Accent Soft** (`#e4eee9` light / `#1d3029` dark): Tinted background for active sidebar items, active filter pills, and softly highlighted inline date tokens inside the composer.

### Neutral
- **Stone Background** (`#f7f6f2` light / `#141413` dark): App canvas.
- **Paper Surface** (`#ffffff` light / `#1c1c1a` dark): Sidebar, task list container, input bar, and floating popovers.
- **Stone Border** (`#e4e1d8` light / `#2e2e29` dark): 1px structural dividers and hairline task-row separators.
- **Stone Border Strong** (`#cfc9bc` light / `#3f3f38` dark): Check-circle outlines and idle interactive borders.
- **Ink Primary / Muted / Subtle** (`#1c1b18` / `#5c5950` / `#868176` light; `#f1efe8` / `#a8a498` / `#757268` dark): Strict three-tier text hierarchy.

### Semantic & Eisenhower Quadrants
- **Q1 Urgent & Important** (`#b44332` / `#fbedea` light): Red priority flag, checkbox outline, and badge.
- **Q2 Important** (`#2b5c8a` / `#e9f1f8` light): Blue priority flag, checkbox outline, and badge.
- **Q3 Urgent** (`#9a6b16` / `#faf3e3` light): Amber priority flag, checkbox outline, and badge.
- **Q4 Low / Backlog** (`#5f635d` / `#eff0ed` light): Slate priority flag, checkbox outline, and badge.
- **Danger** (`#b83b32` / `#fae9e7` light): Delete hover states and sync auth errors.
- **Success** (`#2d6a4f` / `#e6f2ec` light): Completed habit indicators and healthy sync states.

### Named Rules
**The Quiet Chrome Rule.** Never put four permanent `<select>` controls or a colored submit button on screen next to the task list when one focused input line and a popover suffice.

## Typography
**Display / Body / UI Font:** `Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`.
**Monospace Font:** `"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace`.

### Hierarchy
- **Page Title** (`700`, `24px`, `-0.025em`): View heading (`Tasks`, `All`, `Matrix`, `Calendar`, `Habits`).
- **Brand Wordmark** (`700`, `17px`, `-0.02em`): Sidebar header.
- **Task / Body** (`500`, `14px`): Task titles, primary input text, empty states.
- **Subtitle / Nav / Button** (`500–600`, `12px–13px`): Sidebar links, helper captions (`Shift+↵ Add description`), secondary controls.
- **Badge / Date Meta** (`500–600`, `11px`, `tabular-nums`): Right-aligned due dates, list counts, privacy lock badges, and quadrant labels.

## Layout
- **Desktop (`> 760px`):** Target shell is TickTick's compact left navigation (rail + list sidebar with smart views and custom lists/counts), a calm main list column, and an optional right-side task detail inspector when a task is selected. (Current incumbent [AppShell.css.ts](file:///home/mj/Code/OpenTick/web/src/components/AppShell.css.ts) uses a `228px` sticky sidebar and `max-width: 1080px` main column.)
- **Mobile (`≤ 760px`):** Full-width single column with `padding-bottom: 68px` above the fixed `60px` bottom tab bar. List/view switching moves into a clean header drawer trigger (`☰ <View>`), keeping the single-line `+ Add task to "<list>"` input directly under the header—matching desktop's mental model.
- **Spacing rhythm:** `4px` (`xs`) → `8px` (`sm`) → `14px` (`md`) → `20px` (`lg`) → `28px` (`xl`).

## Elevation & Depth
OpenTick is a flat, tonal-layered interface. Panels separate via background contrast (`bg` vs `surface`) and `1px` `border` hairlines rather than drop shadows. Only transient floating popovers (the composer's `∨` options menu, `#tag` autocomplete menu, and mobile drawer) lift above the canvas.

## Shapes
- **Small (`6px`):** Compact buttons, ghost controls, standard form inputs.
- **Medium (`10px`):** Navigation buttons, single-line task composer bar, popovers.
- **Large (`14px`):** Grouped task-list containers, habit cards, quadrant cards.
- **Full (`9999px`):** Check circles, filter pills, status/quadrant badges, inline parsed date chips.

## Components

### Signature Component: Minimal Quick-Add Task Composer
*Modeled directly on TickTick's logged-in desktop and mobile capture flow.*
- **Idle state:** A single `42px`-tall input bar directly beneath the view header showing `+ Add task to "<List>"` (defaults to current list or `"Inbox"` / `"Household"`). Zero visible dropdowns, zero permanent submit button, no surrounding card box.
- **Active / typing state:** Border shifts to `accent`. Natural-language tokens highlight softly inline (`tomorrow` → soft accent tint). Typing `#` opens a compact caret-anchored tag suggestion popover.
- **Inline right-side slot:** When a date is detected (or picked), a compact pill (`📅 Tomorrow`) renders inside the right end of the same input row, followed by a quiet chevron trigger (`∨`).
- **Progressive notes trigger:** A subtle `Shift+↵ Add description` caption sits right-aligned immediately beneath the composer bar. Pressing `Shift+Enter` or clicking the caption expands a compact notes textarea; `Enter` submits the task and resets focus.
- **Overflow popover (`∨`):** Single compact floating menu containing:
  - **Priority row:** 4 flag icons (`Q1`–`Q4`) colored by quadrant.
  - **List picker:** Switch destination list without leaving the composer.
  - **Assignee picker:** Household member assignment.
  - **Visibility toggle:** `Household` (default, syncs) vs `Private` (local only).
- **Mobile parity:** Identical single-line bar directly under the `☰ <View>` header; tapping the chevron opens the same compact options menu.

### Task Rows
- Flat hairline-separated rows inside a rounded `surface` container (`border-bottom: 1px solid border`, no border on last child).
- Leading `20px` circular checkbox; colored outline in Matrix view matching `Q1`–`Q4`, accent fill when completed.
- Title in `14px` medium (strikethrough + `textSubtle` when done).
- Right-aligned subtle due-date text (`tabular-nums`) and lock icon only for `private` items; delete action revealed subtly on hover/focus.

### Eisenhower Matrix (`MatrixView`)
- 2×2 grid of rounded quadrant cards (`Q1`–`Q4`).
- Color-coded quadrant header label and color-coded task check circles per quadrant, with right-aligned due dates—mirroring TickTick's rapid-scan hierarchy.

### Habits (`HabitsView`)
- Target pattern: 7-day circular progress strip across the top paired with compact 2-column habit cards (name, privacy lock, streak count, prominent check button); full heatmap expands on demand rather than crowding every card.

### Calendar (`CalendarView`)
- Target pattern: `< Today >` navigation with segmented `Month / Week / Agenda` pill switcher and soft tinted event pills alongside Google Calendar read-only sync.

### Navigation (`AppShell`)
- Desktop: Sticky left sidebar with active `accentSoft` pill state, user/household footer, theme toggle, and sign-out.
- Mobile: Fixed bottom tab bar (`60px`) for top-level views plus compact header drawer for list switching.

## Do's and Don'ts
- **Do** keep the task composer to one line at rest on both desktop and mobile.
- **Do** hide notes, priority flags, assignee, and visibility behind `Shift+↵` and the `∨` popover until needed.
- **Do** preserve `household` vs `private` indicators clearly so private tasks and habits are never ambiguously shared.
- **Do** maintain strong contrast across both `lightTheme` and `darkTheme`.
- **Don't** render a permanent two-row form card or separate `Add task` button above the task list.
- **Don't** add TickTick's AI assistant buttons, Pomodoro/sticky-note rails, or multi-theme picker clutter.
- **Don't** replace OpenTick's warm stone and forest-green palette unless explicitly requested.

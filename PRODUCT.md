# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Primary users are adults in small, self-hosted households (such as partners or spouses) who share chores, lists, and schedules while tracking personal tasks and habits. They are switching away from subscription task managers like TickTick and managing household life day to day across desktop and mobile browsers.

Secondary audience: technical self-hosters deploying OpenTick (via Docker Compose) for their own households as an open-source product from day one.

## Product Purpose
OpenTick is an open-source, self-hosted household task, habit, calendar, and Eisenhower Matrix planner. It replaces subscription productivity apps with a single, calm, low-clutter daily planner that households own and run themselves.

Success means a household can migrate from TickTick via CSV, manage shared chores and personal habits without leaking private items between members, and keep household schedules synced with Google Calendar and Skylight wall displays with minimal friction.

## Positioning
- **Self-hosted ownership, zero lock-in:** Open-source and deployable by any household on their own infrastructure, with TickTick CSV import and no subscription or third-party cloud required for core planning.
- **Calm household daily planner:** Purpose-built for busy households—not a bloated enterprise or power-user project management suite—balancing shared household coordination with private-by-default personal habits.

## Operating Context
- Daily check-ins and quick task/habit logging on desktop and mobile browsers (with optional Capacitor mobile wrapper later).
- Shared household setup: invite-only, no public sign-up (`ALLOW_PUBLIC_SIGNUP=false` in v1); households, users, and integration rows are seeded via the `opentick` CLI.
- Migrating existing tasks from TickTick via idempotent CSV import (`POST /imports/ticktick-csv`, supporting `?dry_run=true` preview).
- Coordinating with external household tools: Google Calendar (two-way bridge) and Skylight frames (`pyskylight` adapter).

## Capabilities and Constraints
- **Confirmed core features:**
  - Household authentication (opaque bearer tokens stored SHA-256 hashed; Argon2id passwords; `X-Household-Id` membership enforcement).
  - Visibility model: `household` vs `private` on lists, tasks, and habits. Habits default to `private`; private items are strictly hidden (`404`/empty) from other household members.
  - Tasks with lists, tags, urgency/importance, due dates, status (`open`/`done`/`archived`), notes, and assignees.
  - Eisenhower Matrix (Q1–Q4) backed by indexed `STORED` `eisenhower_quadrant`.
  - Calendar view and Google Calendar two-way sync bridge.
  - Habits engine (positive/avoid, boolean/numeric, configurable frequency, daily logs, streaks, and heatmap stats).
  - Integrations managed per household as database rows (`integration_connections`) with secret references, never raw secrets in API responses, and a single-replica `sync-worker` using `sync_outbox` (`SKIP LOCKED`).
  - TickTick CSV importer with dry-run preview.
- **Technical constraints:**
  - Backend: Python 3.14, FastAPI, Pydantic v2, SQLAlchemy 2.1, `psycopg` 3, PostgreSQL 18 (`uuidv7()`, `scram-sha-256`).
  - Frontend: React 19, Vite 6, TypeScript, vanilla-extract CSS, TanStack Query, `lucide-react`, `openapi-fetch`.
  - Open-source self-hosted deployment (Docker Compose: `db`, `api`, `sync-worker` with `replicas: 1`).
  - Light and dark theme support already wired in `web/src/App.tsx`.
- **Open / undecided facts:**
  - Multi-household administration UI (`ENABLE_MULTI_HOUSEHOLD_ADMIN=false` in v1) and public sign-up flows.
  - OIDC / passkey login flows (nullable `password_hash` seam exists).
  - Official Capacitor mobile packaging timeline and app-store distribution.
  - Open-source documentation site / landing page scope (none exists in the repo yet).

## Brand Commitments
- **Name:** OpenTick.
- **License:** Open source (`LICENSE` in repository root).
- **Existing visual tokens/components:** `web/src/theme/tokens.css.ts`, `web/src/components/`, and `web/src/features/` already exist and provide an incumbent React UI (`AppShell`, `AuthView`, `TasksView`, `MatrixView`, `CalendarView`, `HabitsView`, `SettingsView`). No formal `DESIGN.md` exists yet.

## Evidence on Hand
- Repository architecture and API contract: [docs/BACKEND_PRD.md](docs/BACKEND_PRD.md).
- Working backend API, CLI, adapters, importer, and offline pytest suite in `app/` and `tests/`.
- Working React web client in `web/` with generated OpenAPI client (`web/openapi.json`, `web/src/api/schema.d.ts`).
- **Absences (do not fabricate):** No customer testimonials, usage benchmarks, pricing tiers, marketing copy, or external deployment case studies exist in the repo.

## Product Principles
1. **Privacy by default, shared by choice:** Personal habits stay private unless explicitly shared; household chores and lists are effortlessly visible to everyone in the home.
2. **Calm over clever:** Favor low-clutter daily clarity and fast task capture over dense power-user configuration or project-management chrome.
3. **Own your data and stack:** Everything runs cleanly on self-hosted Postgres 18 + Docker with transparent import (TickTick CSV) and no mandatory third-party cloud.
4. **Reliable quiet sync:** External bridges (Google Calendar, Skylight) degrade gracefully (`NullBoardAdapter`, `needs_reauth` circuit breaker) without breaking local household planning.

## Accessibility & Inclusion
No formal compliance target has been established yet. Future UI work should support keyboard navigation, clear focus states, and sufficient contrast across both light and dark themes on desktop and mobile viewports.

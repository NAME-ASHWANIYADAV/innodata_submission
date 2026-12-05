# INNOFORGE design system — foundation

**Status:** foundation implemented (2026-11-30). Pages are *not* redesigned
yet; they now render on the new system.

| Artifact | What it is |
|---|---|
| `gauntlet/console/static/tokens.css` | **The single source of truth.** Primitives → semantics → component tokens. |
| `gauntlet/console/static/tokens.html` | Living reference at `/tokens.html`. Renders every token and computes its contrast ratios **live** from the rendered values. |
| `gauntlet/console/static/app.css` | Component layer. Consumes tokens only. |
| `gauntlet/console/static/fonts/` | Self-hosted IBM Plex (3 files, 75 KB). |
| `scripts/sync_frontend.py` | Copies the source of truth into `deploy/innoforge_frontend/`. `--check` fails if stale. |

## The direction

A professional engineering intelligence platform: dark, blue, technical,
calm, information-dense. **Colour means verdict, never decoration.** The
emotional target is *audited*, not *exciting*.

Encoded as house rules in `tokens.css`: no gradients, no glassmorphism, no
glow, no decorative blobs, no serif, no oversized headings, no pill-shaped
cards, no ambient animation. Separation is done with hairline borders and
spacing — not shadows or colour washes.

## Rules for using it

1. **Components reference the semantic layer only** (`--color-surface`,
   `--space-4`, `--radius-sm`). Never a primitive (`--navy-700`), never a
   raw hex.
2. **If a value you need is not a token, add it to `tokens.css` first.** No
   inline `style="…"` with hard-coded px or colour in page code — the audit
   counted 34 of those, and they are why the UI drifted.
3. **`--color-accent` (#2583F5) is a FILL, never text on a dark surface** —
   it measures 4.29:1 on raised. Use `--color-accent-text` (#45A5FF) for any
   text, link, icon or rule that must be read. On a filled accent button use
   `--color-text-on-accent` (5.22:1).
4. **Contrast floors:** body-text roles ≥ 4.5:1, UI/boundary roles ≥ 3:1,
   measured against bg, surface **and raised**. Open `/tokens.html` after any
   colour change — it will tell you.
5. **Shape carries meaning:** `--radius-xs` chip · `--radius-sm` control ·
   `--radius-md` small surface · `--radius-lg` panel · `--radius-xl`
   container. `--radius-full` is only for dots and meter rails.
6. **Type:** IBM Plex Sans for interface, IBM Plex Mono for anything
   technical — ids, hashes, config keys, logs, rewards, timestamps. Weights
   stop at 600. Sizes come from the scale; there is no size outside it.
7. **Motion is purposeful and short.** The global reduced-motion rule in
   `tokens.css` already covers everything; never re-add a stagger that leaves
   content at `opacity: 0` by default.

## Accessibility decisions, with measurements

All ratios computed from the rendered values (see `/tokens.html`).

| Token | Value | Worst ratio | Note |
|---|---|---:|---|
| `--color-text` | `#EDF3FC` | 14.31 | — |
| `--color-text-secondary` | `#A0AEC2` | 7.09 | — |
| `--color-text-muted` | `#8191A8` | 4.98 | **raised from `#718198`**, which measured 4.03 and failed AA |
| `--color-accent-text` | `#45A5FF` | 6.14 | the readable blue |
| `--color-accent` | `#2583F5` | 4.29 | fill only, needs 3:1 |
| `--color-border-strong` | `#52739E` | 3.27 | **raised from `#4A6B94`**, which measured 2.90 on raised |
| `--color-text-on-accent` | `#080D17` | 5.22 | on the accent fill (white would be 3.72 ✗) |

## What changed in this pass

Foundation only — no page logic, no API, no markup structure. Every selector
and class name was preserved, so `app.js` needed one unrelated line changed.

- Self-hosted IBM Plex replaces the Windows-only Palatino / Bahnschrift /
  Segoe stack (the identity used to collapse on macOS).
- The legacy variables (`--ok`, `--line`, `--serif`, …) now resolve to
  semantic tokens through a documented alias block; nothing references a raw
  colour any more.
- Retired, per the direction: body gradients and ledger-rule texture, panel
  and stamp gradients, the stamp's glow, "Exhibit A/B/C" counters, the ghost
  page numerals, the duplicated ghost figures behind every statistic, the
  pill-shaped buttons, and the staggered entrance animation (which was also
  the reason a throttled tab rendered blank).
- **Bug fixed:** sortable headers printed a literal `95` / `91` / `93`
  (a Python octal-escape accident: `"\2195"` → `chr(0x11) + "95"`). The
  indicator is now drawn in CSS, so no glyph can mangle again.
- `font/woff2` added to the console server's content types.

## The application shell (2026-12-01)

One shell, every page. A page renders into `#pageBody` and owns nothing
outside it — no title, no lede, no breadcrumb, no numeral of its own.

### Structure

| Region | Owns |
|---|---|
| `.rail` (230px, fixed) | brand, four navigation groups, live jobs, version |
| `.topbar` (52px, sticky) | breadcrumb, search entry, live-job pill, read-only badge |
| `main` → `.page-head` | the page title, lede, optional aside and actions |
| `main` → `.page-body` | the page itself |

Navigation is declared once in `NAV` (app.js) — **Workspace** · Pipeline,
Runs · Repositories, Ledger, Claims · Method, Settings. Page titles and ledes
are declared once in `pageMeta()`; a view may refine its lede after a fetch
with `refinePageHead()` (the task page does this to show the engine and issue
time, and to hand over its verdict stamp).

Icons are Lucide paths inlined in the `LUCIDE` map. One source, one stroke
weight, 16px in the rail — and still no dependency, which the offline
reproducibility claim relies on.

### Behaviour

- **Collapse** to a 60px icon rail with the chevron or `[`. The state is
  written to `localStorage` and restored by an inline script in `<head>`
  before first paint, so the shell never jumps. Labels become native
  tooltips.
- **Below 1024px** the rail becomes a slide-out drawer: menu button, scrim,
  `Esc`, tap-a-destination-to-close, body scroll lock, 40px rows. The drawer
  ignores the collapsed desktop state entirely.
- **Search** (`/`, or the top-bar button) opens a palette over the tasks the
  console has loaded and over the sections themselves. Arrows move, `Enter`
  opens, `Esc` closes. It only navigates; it invents no results.
- **One global key handler.** Pages must not install their own — the previous
  build leaked a `window.onkeydown` from the Pipeline page onto every route.
- **Tables scroll, pages do not.** The shell wraps every table in
  `.table-scroll`, via a `MutationObserver` so tables rendered later (tab
  panels) get it too.

### Verified

Eleven routes × 1440 / 1280 / 1024 / 768 / 390 / 360: **no horizontal
overflow at any width**, rail fixed to 1024 and a drawer below, 52px top bar
throughout. No console errors. 109/109 tests pass.

`test_server_smoke` asserted on the decorative string "GAUNTLET" in the
served HTML; it now asserts on the shell's actual mount point instead.

## The component system (2026-12-01)

`components.js` + `components.css` are the only vocabulary a page may use.
A page that needs something new adds it here; it never writes a one-off.

| Group | Components |
|---|---|
| Action | `button` (primary · secondary · ghost · destructive, with hover/focus/active/disabled/loading), `iconButton` |
| Structure | `sectionHeader`, `card`, `tabs`, `disclosure`, `defList` |
| Status | `statusBadge`, `statusIndicator`, and the single `STATUS` vocabulary |
| Data | `dataTable`, `pagination`, `tableToolbar`, `metric`, `metricRow`, `configurationTable` |
| Input | `searchInput`, `filterSelect`, `segmented` |
| Layers | `modal`, `detailDrawer`, `withTooltip`, `infoTip`, toasts (shell) |
| States | `emptyState`, `errorState`, `loadingSkeleton` |
| Domain | `pipelineStages`, `activityTimeline`, `logViewer`, `idCell`, `timeAgo`, `duration`, `parseCmd` |

Three rules carry most of the weight:

1. **`emptyState` takes `{title, why, next}`** — the signature makes it hard
   to ship a bare "No data". An empty region has to say what the section is,
   why it is empty, and what to do next.
2. **`STATUS` is one map.** Running, queued, processing, verified, certified,
   accepted, rejected, failed, pending, warning, healthy, match, mismatch,
   unaudited and the rest each resolve to one tone. A page cannot invent a
   colour for a state.
3. **`dataTable` owns the table.** Sticky header, click-to-sort with
   `aria-sort`, keyboard rows, selection, pagination, and the loading / empty /
   error branches. A page passes columns and rows; it never hand-rolls a
   `<table>`, and it never wraps one in a card.

### Onboarding and the product tour

`onboarding.js` is self-contained and persists through `localStorage`
(`innoforge.onboarded`, `innoforge.tour`), wrapped in try/catch so private
mode degrades to "does not persist" rather than breaking the app.

- The welcome modal shows once, on first visit, and names the six-step
  workflow — Repositories → Profiling → Candidate generation → Validation →
  Certification → Ledger — annotated with the real CLI command behind each.
- The tour is a real walkthrough of the live interface: it anchors a bubble
  to each rail item, dims the rest, and supports Next / Previous / Skip /
  Finish, arrow keys, Escape, and a step indicator. It captures its keys so
  the shell's `/` and `[` shortcuts cannot fire underneath it. Below 1024px
  it opens the nav drawer so it never points at a hidden element.
- Either choice marks the user onboarded; neither reappears. A **Help**
  control in the top bar replays the tour or the welcome screen, and Settings
  offers the replay too.

## Verification performed

Against the running console at `127.0.0.1:8787`, with real artifacts:

- 11 routes × 6 widths (1440 / 1280 / 1024 / 768 / 390 / 360): **no
  horizontal page overflow at any width**, no console errors.
- Drawers on Pipeline, Ledger, Claims, Runs and Repositories: open with real
  content, close on Escape, become bottom sheets at ≤720px.
- Search and filters: Ledger 35 → 12 on search → 35 on clear → 3 on a repo
  filter; Pipeline chips All 20 / Certified 10 / Verified 5 / Rejected 5, each
  matching its filtered row count exactly.
- Sorting: `aria-sort` toggles ascending/descending and clears other columns.
- Pagination: 137 rows at 25/page → 6 pages, correct ranges, clamped at both ends.
- Onboarding from a cleared store: modal → tour → all 8 steps → Finish
  persists `done`; Escape persists `skipped`; neither returns on reload;
  Help replays both.
- Sidebar collapse: 230px ↔ 60px, persisted across reloads.

## Next (not done here)

Page-level work from `docs/UI_AUDIT.md`: information architecture, the
per-column responsive table pattern (the shell only guarantees the page does
not overflow), onboarding and inline definitions, surfacing the cleanroom
campaign, and per-region loading and error states.

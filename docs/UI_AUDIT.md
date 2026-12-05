# INNOFORGE console — UI/UX audit (read-only)

**Date:** 2026-11-30 · **Scope:** the deployed console (frontend + the API it
consumes) · **Status:** audit only, no code changed.

Evidence base: full read of `index.html` (39 lines), `app.js` (1,032 lines),
`app.css` (505 lines); every live API payload on
`https://innoforge-backend.onrender.com`; live measurement of all 8 pages at
375 px and 1024 px in a real browser; byte-level inspection of suspect CSS.

Verdict in one line: **the engineering underneath is strong and the art
direction has a real point of view, but the console is a single 1,000-line
file whose information architecture still describes the cachetools pilot, not
the click submission — and it has shipped visible rendering bugs, a broken
mobile experience, and no onboarding whatsoever.**

---

## A. Existing architecture

**Stack.** Zero dependencies, zero build step. Three files served statically:
`index.html` (static shell + sidebar markup), `app.js` (everything else),
`app.css` (all styling). Deployed on Vercel; data comes from a Python stdlib
HTTP backend on Render (`deploy/innoforge_backend/server.py`), CORS-open and
read-only.

| Concern | How it works today |
|---|---|
| Rendering | Hand-rolled `el(tag, attrs, ...children)` helper (`app.js:6`). **525 `el()` calls** in one module. No components, no templates, no virtual DOM. |
| Routing | Hash router (`route()`, `app.js:111`). `VIEWS` object keyed by route name; one async function per page; `#/task/<id>` and `#/repos/<name>` take a single positional arg. |
| State | None formal. Module-level mutables: `APP_VERSION`, `lastStatus` Map, `logTimer`, plus per-render closures `evidenceCache` / `historyCache`. No store, no cache layer, no request dedupe. |
| Data | `fetchJSON()` (`app.js:21`) prefixes `window.INNOFORGE_API_BASE` from `config.js`. Every view re-fetches on every visit. |
| Live updates | `setInterval(railTick, 2000)` forever (`app.js:157`) polls `/api/jobs`; log following polls `/api/jobs/<id>` every 1 s (`app.js:725`). |
| Styling | One stylesheet, CSS custom properties for colour, **four font stacks** (serif/sans/"plate"/mono), hand-placed media queries at 1020 px and 780 px. |
| Error handling | One catch in `route()` replaces the whole page with "Something broke" + message. |

**Routes (9):** `#/home` Workspace · `#/pipeline` · `#/repos` (+ `/<name>`) ·
`#/runs` · `#/ledger` · `#/claims` · `#/method` · `#/config` Settings ·
`#/task/<id>` · `#/about` (orphaned — nav link removed on 28 Nov, route and
code still live).

**API surface consumed:** `/api/overview`, `/api/pipeline`, `/api/activity`,
`/api/ledger`, `/api/claims`, `/api/budgets`, `/api/config`, `/api/repo/<n>`,
`/api/task/<id>`, `/api/task/<id>/{evidence,file,rollout}`, `/api/jobs`,
`/api/jobs/<id>`, `POST /api/jobs`, `POST /api/jobs/<id>/cancel`.

**Two diverging copies.** `gauntlet/console/static/*` (served by the local
console) and `deploy/innoforge_frontend/*` (deployed) have already drifted:
the deploy copy carries the API-base patch and the removed Submission link.
`app.css` is still byte-identical, but nothing enforces that. **Any redesign
must resolve this fork or it doubles every future edit.**

---

## B. Functionality that must be preserved

Non-negotiable — all of it is real, working, and judge-facing:

1. **Workspace:** audited stat tiles, 60-day conviction strip, certified-task
   table, discard taxonomy, repo cards, recent activity.
2. **Pipeline:** three queues (certified / verified candidates / rejected),
   free-text filter, engine filter chips, `/` keyboard focus shortcut.
3. **Task dossier** — the most important page in the product: CERTIFIED /
   REJECTED stamp, S0–S6 stepper, and four tabs:
   - *Certificate* — verdict equation, 13-row gate checklist with
     value-vs-threshold, calibration band plotted on the 2–70 % buyer window,
     per-model rollout counts, mutation/determinism/timing tiles, provenance,
     actions (Verify manifest, Replay calibration).
   - *Evidence* — shortcut-probe panels, full mutant audit with survivors
     disclosed, determinism matrix with per-cell tooltips, rollout list with
     click-through transcript viewer, requirement↔test map.
   - *Files* — artifact viewer with markdown / diff / JSON / numbered-source
     renderers, byte+line metadata.
   - *History* — every ledger attempt for that id.
4. **Repositories:** intake profile (pinned commit, image digest, test count,
   quarantined flakes), certified chips, mine funnel tiles, open candidates.
5. **Runs:** launch form (7 commands × repo × task × spec-mode × calibrate ×
   replay), single-writer lock with explanatory note, live log streaming with
   offset paging, cancel, job history, budget meters.
6. **Ledger:** totals, taxonomy distribution bars, full sortable table.
7. **Claims:** audited claim table + re-audit action.
8. **Method:** seven stage cards with live thresholds from config.
9. **Settings:** three config files flattened to key/value with file paths.
10. **Cross-cutting:** toast notifications on job completion, rail live-job
    pulse, click-to-sort tables, copy-to-clipboard command rows, deep-linkable
    hash routes, `prefers-reduced-motion` support, `:focus-visible` rings.

---

## C. Problems in the current UI/UX

Ordered by severity.

### C1. Shipped rendering bug: sort indicators print "95" / "91" / "93"
`app.css:486-488` contains `content: " \x1195"`. A Python generator wrote
`"\2195"` in a non-raw string, so Python's **octal escape** `\21` became
`chr(0x11)` and left `95` as literal text. Every sortable header on Claims,
Ledger and Repositories renders a tofu box + a stray number —
"Candidate □95", "Repository □95". Visually confirmed at both widths. This is
the single most damaging detail on the site: it reads as carelessness on a
product whose entire pitch is rigour.

### C2. The console tells the wrong story
The product is five convicted **click** tasks. The console foregrounds the
cachetools pilot:
- Workspace "Certified tasks" lists 10 rows sorted so `cachetools-exc-001`
  comes first; the five submitted tasks are indistinguishable from pilot
  tasks and spares. Nothing marks which five are the submission.
- **Pipeline → Verified candidates shows 5 cachetools candidates and zero
  click candidates.** `pipeline()` and `repo_detail()` read only
  `runs/mine/*`; the cleanroom engine writes to `runs/cleanroom/*`.
- **Repositories → click shows "No mined candidates on disk"** with a CLI
  hint — despite 9 accepted candidates and **101 conviction attempts** on
  disk for that repo.
- **Ledger shows 35 rows, 8 rejections.** The real cleanroom ledger has
  **101 rows and 71 rejections across 12 rounds**. The "we publish our
  rejections" differentiator is literally not visible in the product.
- Three user-facing strings still say `cachetools` (`app.js:300, 661, 755`),
  including the Runs task-id placeholder `cachetools-exc-003`.

### C3. The headline gate is missing from the headline graphic
The certificate now carries **13 gates including `harbor_matrix`** — passing
the judges' own tooling is our strongest claim. The verdict equation
(`app.js:385-393`) hard-codes 8 groups and silently drops `harbor_matrix` and
`manual_interventions`. The one graphic a judge reads first omits the gate
that matters most.

### C4. No onboarding, no contextual help, nothing explains the vocabulary
A first-time visitor lands on "Every task convicted, never trusted." and a
wall of domain jargon — F2P, P2P, mutation kill, noop floor, stub bot,
determinism bound, Wilson band, taxonomy codes (`LEAKY_SPEC`, `LOW_KILL`),
Exhibit letters. There is no tour, no "start here", no glossary, no
definition on hover, no empty-state teaching, no link from a term to the
Method page that explains it. Method exists but is page 07 of 8 — nobody
reaches it before forming an opinion. **Judges are the primary audience and
they have minutes, not hours.**

### C5. Loading and latency are unmanaged
The Render free tier cold-starts (~50 s). Observed live: a page showing only
its heading for >6 s with no indication anything was happening. `route()`
does render a 3-bar skeleton, but it is replaced by the heading as soon as
the *first* fetch resolves, so slow sub-fetches (evidence, files, transcripts)
show bare "Loading…" text or nothing. There is no cold-start notice, no
progress, no retry affordance.

### C6. A single error destroys the page
`route()`'s catch replaces the entire `main` with "Something broke" and a raw
message — losing the heading, the context and any partial content, with no
retry button. One failed sub-request on the dossier loses the whole dossier.

### C7. Fragile opacity-driven entrance animation
`app.css:127` applies `animation: rise .4s backwards` to *every* top-level
child, i.e. the pre-animation state is `opacity: 0`. Content visibility
therefore depends on an animation actually running. In a throttled/background
tab I captured pages rendering completely blank below the title. The
`prefers-reduced-motion` branch correctly disables it, but the default path
has no fallback — content should never be invisible by default.

### C8. Decoration competing with data
- Ghost numerals at 190 px sit behind headings; on the Ledger at 375 px the
  "05" lands mid-content.
- `.tile::after` ghost-duplicates every statistic at 76 px behind its own
  label, reducing legibility of the label it sits under.
- `.panel::before` stamps "Exhibit A/B/C…" on every panel via a CSS counter.
  It is charming once and noise thereafter; it also renumbers unpredictably
  when tab content re-renders inside the dossier.

### C9. Contrast and type failures
- `--faint: #54697c` on `--bg: #070f18` ≈ **3.3:1** — below WCAG AA (4.5:1)
  for normal text. It is used for thresholds, timestamps, captions, nav
  numerals, the footer and stage labels: much of the page's explanatory text.
- Those strings are also 10–11 px with 0.1em+ tracking.
- **The typographic identity is Windows-only.** `Palatino Linotype`,
  `Bahnschrift`, `Segoe UI` and `Consolas` with no `@font-face` and no
  webfonts. On a judge's Mac the "plate" font falls back to Arial Narrow and
  the serif to Georgia — the design degrades silently on the machines most
  likely to view it.

### C10. Accessibility is close to absent
Exactly **one** aria attribute exists in 1,032 lines (`aria-hidden` on the
ghost numeral). No `aria-current` on the active nav item; tab bars are plain
buttons with no `role="tab"`/`aria-selected`; sortable headers expose no sort
state; toasts are not announced (no live region); the determinism matrix uses
CSS-only `:hover::after` tooltips that keyboard and touch users cannot reach;
`window.onkeydown` is assigned (not added) inside the Pipeline view and never
removed, so the `/` shortcut leaks into every other page.

### C11. Interaction leaks and dead controls
- `logTimer` is cleared when *entering* Runs but not when leaving it: navigate
  away mid-stream and a 1 s poll keeps running against a detached DOM node.
- `railTick` polls every 2 s forever even though the deployed backend always
  returns `{"jobs": [], "read_only": true}` — ~1,800 pointless requests/hour
  per open tab.
- **The frontend never reads that `read_only` flag.** Runs presents a full
  launch form and an enabled "Launch" button that can only ever 403 on the
  public deployment. Same for "Verify manifest", "Replay calibration offline"
  and "Run the audit" on Claims. A judge's first interaction with our console
  is a button that fails.
- Every toast navigates to `#/runs` regardless of what it reported.

### C12. No empty-state intelligence
The Workspace strip renders 60 day-cells for a dataset with **3 populated
days** — 57 grey stubs reading as "nothing ever happens here". Empty states
elsewhere hand the user a CLI command they cannot run from a static site.

### C13. Settings is a data dump
61 flattened key/value rows across three panels, no grouping beyond file,
no search, no explanation of what any threshold *does* or which gate consumes
it, no indication of which values are load-bearing.

---

## D. Navigation and information architecture

**D1. Flat, undifferentiated, and ordered by history not importance.** Eight
sidebar items, all the same visual weight, numbered 01–08 as if a sequence —
but they are not a sequence. The ordering buries the two pages that make the
case (Method 07, Claims 06) and promotes operational pages a visitor cannot
use (Runs 04).

**D2. The most important object in the product is not in the navigation.**
Tasks — the actual deliverable — are reachable only by finding a row inside
Workspace or Pipeline and clicking it. There is no task index, no way to
compare the five, no "the submission" entry point.

**D3. Workspace and Pipeline overlap.** Both list certified tasks in near
identical tables; a user cannot tell why they would visit one over the other.

**D4. Orientation is thin.** Breadcrumbs exist only on `#/task/*` and
`#/repos/<name>`. There is no page-level "where am I / what is this for"
beyond one italic sub-line, and the active nav state is a 2 px left border
plus a slightly lighter label.

**D5. No global search or command surface.** Filtering exists only inside
Pipeline. Finding `click-clr-012` from anywhere else means knowing which page
lists it.

**D6. Dead and hidden routes.** `#/about` still renders and still fetches
docs, with no way in and no way back. `#/repos/<name>` is only discoverable
via a text link inside a card.

**D7. Depth is inconsistent.** Most pages are flat; the dossier is 4 tabs deep
with a nested file-tab strip inside one of those tabs (tabs within tabs).

---

## E. Excessive scrolling (measured, live)

Desktop 1024×768 (content column 788 px):

| Page | Height | Viewports |
|---|---:|---:|
| **Ledger** | 3,697 px | **4.8** |
| Settings | 2,741 px | 3.6 |
| Workspace | 2,269 px | 3.0 |
| Method | 1,965 px | 2.6 |
| Pipeline | 1,595 px | 2.1 |
| Runs | 1,096 px | 1.4 |
| Claims | 883 px | 1.1 |
| Repositories | 768 px | 1.0 |

Mobile 375×812:

| Page | Height | Viewports |
|---|---:|---:|
| **Settings** | 5,781 px | **7.1** |
| Pipeline | 5,793 px | 6.1 |
| Ledger | 6,248 px | 5.2 |
| Workspace | 4,312 px | 5.3 |
| Method | 3,534 px | 4.4 |

Causes: no pagination anywhere (Ledger renders all 35 rows; at 101 rows it
will be ~10 viewports), no virtualisation, no collapsing, no "show more", and
on mobile a measured **~178 px per table row** because cells wrap instead of
scroll. Nested scroll regions (`.viewer` 500 px, `.log` 430 px) sit inside
these long pages and trap the wheel.

---

## F. Components that should be reusable (today they are not)

The codebase has *some* helpers (`panel`, `chip`, `cmdRow`, `kvTable`,
`skeleton`, `busyButton`, `makeSortable`) but no component layer, and it
bypasses its own tokens: **34 inline `style:` props, 23 of them hard-coding
px values or layout**, e.g. `style:"display:flex;gap:10px;flex-wrap:wrap"`
repeated five times.

Should become first-class, documented components:

| Component | Used by | Today |
|---|---|---|
| Page header (eyebrow, title, description, actions, breadcrumb) | all 9 pages | re-assembled inline each time |
| Stat tile / tile grid | Workspace, Ledger, Repositories, dossier | three different constructions |
| Data table (sortable, empty, loading, **paginated**, responsive) | 7 pages | raw `<table>` + optional `makeSortable` |
| Status chip | everywhere | `chip()` ✓ but tone chosen ad hoc at ~20 call sites |
| Panel / section card | everywhere | `panel()` ✓ but with the Exhibit counter baked in |
| Empty state (icon, explanation, primary action) | 9 places | bare `div.empty` + a CLI string |
| Error state with retry | 0 places | only the whole-page catch |
| Loading skeleton per region | 1 generic | one shared 3-bar block |
| Tab bar (accessible, deep-linkable) | dossier ×2, about | two separate implementations |
| Metric bar / meter | Runs budgets, Ledger taxonomy, band range | three bespoke CSS widgets |
| Definition/help tooltip | needed everywhere | does not exist |
| Code/artifact viewer | Files, transcripts, config | one, hard-wired to the Files tab |
| Copy-command row | 12 places | `cmdRow()` ✓ |
| Key–value list | 6 places | `kvTable()` ✓ |
| Toast | global | ✓ but no live region, fixed destination |

---

## G. Mobile and responsive problems

Only two breakpoints exist (1020 px grid collapse, 780 px layout switch).

1. **Tables are unusable.** No horizontal scroll container. `width:100%` plus
   `overflow-wrap:break-word` crushes columns; a ledger timestamp wraps into
   five lines ("2026 / -11- / 28 / 08:21 / :35 UTC") and ids split mid-token
   ("click-clr- / 005"). Measured ~178 px per row; content also visibly
   spills past the panel edge at 375 px.
2. **The 780–1020 px band is unhandled.** The 236 px rail stays fixed and the
   44/48 px page padding stays, leaving ~450 px of usable width on a tablet.
3. **Nav becomes an 8-item wrapped link wall** (~90 px tall) with the numerals
   hidden and only a thin border marking the active item. No drawer, no
   collapse, no sticky header — it scrolls away and never comes back.
4. **Fixed-width internals break:** `.gate .g-name` is a hard 172 px (≈46 % of
   a 375 px screen), `.tax-row` uses a fixed 180 px first column.
5. **Ghost numerals and tile ghosts** overlap content at small sizes.
6. Touch targets: nav links drop to 6×9 px padding; chips and table rows have
   no minimum 44 px hit area; `det-cell` is 17 px with hover-only tooltips.
7. The Runs launch form is a `flex-wrap` row of selects that stacks into a
   tall ragged column with no field grouping.
8. **Wide screens waste space too:** `main` is `max-width: 1240px` but never
   centred, so on a 2560 px display everything hugs the left edge.

---

## G-bis. What the reference does well (studied live, not copied)

`socratic-dev-final.vercel.app` was examined at 1440×900 and 375×812 across
six routes. Its *identity* is irrelevant to us (warm stone + terracotta; we
are Innodata navy/azure/copper and should stay that way). Its **mechanics**
are what transfer:

1. **Active state is three simultaneous signals** — tint + `scale(1.1)` + a
   4 px edge bar — not a colour change. Unmistakable, and survives
   colour-blindness and both themes.
2. **Never a blank canvas.** The graph view ships pre-populated sample data,
   explicitly labelled ("Sample Project · 5 nodes · 7 connections") with a
   toggle and a line telling you how to see your own.
3. **Empty states emit executable suggestions** — three clickable prompt
   chips that actually run, instead of a paragraph describing what you could
   do.
4. **The wait is labelled**: a determinate preloader with a live percentage
   ("Preparing your learning environment… 37 %") and task-specific copy
   while thinking ("Crafting thought-provoking questions…"). Never a bare
   spinner. *This is the direct answer to our Render cold start.*
5. **Errors are checklists**: upstream message verbatim in a code block →
   "Please check:" with three actionable causes → one next step.
6. **The help budget is in the control's label** — `Use Hint (2 left)`.
7. **Confusion is pre-empted where it will happen**, not explained after: the
   note about the browser's folder dialog sits inside the drop zone.
8. **A re-openable 5-step tour** (progress bar, "Step 1 of 5", one amber tip
   per step, Skip always visible) with a permanent "Tour" button — onboarding
   that is not a one-shot.
9. **A recommendation banner** solves paradox-of-choice at the bottom of a
   10-card grid: "New here? Start with *Fill the Blanks*…" with two CTAs.
10. **Mode is a route, not a nested tab** — deep-linkable, back-button-safe,
    and each mode gets its own contextual action bar.
11. **One token set, three type roles** (display / UI / mono), **hairline
    0.8 px borders** doing the separation work so shadows stay reserved for
    real elevation, and accents used as **10–20 % alpha tints** rather than
    solid fills.
12. **Tiered radii as semantics**: pill = ephemeral/status, 16 px = container,
    12 px = control, 8 px = input. Shape tells you what a thing is.
13. **Reduced motion honoured globally** with one rule zeroing all durations.

**Two things it does badly that we must not inherit** (and one we already beat
it on): its display type is unclamped and visibly clips at 375 px — our
56 px hero has the same risk and must be fluid-clamped; its `/dojo` header
collides and a card breaks dark-mode tokens. And it has **no
`:focus-visible` styling at all**, where we already do — that is one place our
current build is ahead and must stay ahead.

---

## H. Recommended redesign architecture

**H1. Resolve the fork first.** One source of truth for the frontend, copied
to the deploy repo by a script (or served from one place). Redesigning two
diverging copies is how regressions ship.

**H2. Split the monolith into modules** — no framework, no build step
required, just ES modules:
```
app.js            boot + router only
lib/dom.js        el(), fetchJSON, format helpers
lib/store.js      tiny cache + request dedupe + poll manager
ui/*.js           PageHeader, Table, Tile, Panel, Chip, Empty, Error,
                  Skeleton, Tabs, Meter, Viewer, Tooltip, Toast
pages/*.js        one module per route
```
This is the precondition for consistency; today every page re-invents layout.

**H3. Re-order information architecture around the audience** (a judge who
has three minutes), not around the pipeline's internals:
- **Overview** — what this is, the five submitted tasks, the headline proof.
- **Tasks** — a real index of the deliverable, with compare; dossier beneath.
- **Evidence** — Pipeline + Ledger merged: the funnel and every rejection.
- **Method** — promoted; the explainer that makes the rest legible.
- **Repositories**, **Claims**, **Runs**, **Settings** — supporting, grouped
  below a divider as "Operations".

**H4. Add the missing layer: orientation and teaching.**
- A **re-openable** 4–5 step tour (progress indicator, "Step N of 5", one tip
  per step, Skip always visible, a permanent "Tour" button) — first visit
  shows it, the button brings it back.
- A **"New here?" recommendation banner** on Overview pointing at one task:
  *"Start with `click-clr-012` — 10 blind tests, 25 mutants, the richest
  certificate"*, with a second CTA to Method.
- **Inline definitions on every domain term** (F2P, P2P, mutation kill, noop
  floor, band, each taxonomy code) via a `Tooltip`/`Term` component, plus a
  glossary surface; each definition links to the Method section that proves
  it.
- **Empty states emit executable suggestions**: where we cannot offer a run
  (read-only), offer navigation chips that actually go somewhere, not a CLI
  string the visitor cannot use.
- Progressive disclosure throughout: verdict → evidence → raw artifact.

**H5. Make the five submitted tasks a first-class object** — badge them,
default-sort them to the top, separate "pilot" and "spare" explicitly, and
put the Harbor matrix result (`nop 0.0 / oracle 1.0`) on the card.

**H6. Surface the cleanroom campaign.** Read `runs/cleanroom/*` alongside
`runs/mine/*` so the 101 attempts and 71 taxonomy-coded rejections appear.
This is a backend read-path change, additive and low-risk, and it is the
difference between claiming rigour and showing it.

**H7. Honest read-only mode.** Consume the existing `read_only` flag: hide or
visibly disable launch controls, explain why in one line, and keep the copyable
CLI as the path for a local user. Stop polling `/api/jobs` when read-only.

**H8. Responsive system, not patches.** Container-based layout, a card/stack
fallback for every table under ~700 px, a collapsible drawer nav with a sticky
header, 44 px minimum touch targets, and a centred max-width content column.

**H9. Design system with real tokens.**
- **Spacing / radius / elevation scales** consumed by every component; zero
  inline px in `pages/*`. Adopt tiered radii as semantics (pill = status,
  16 px = container, 12 px = control, 8 px = input).
- **Three type roles, one job each** — display (headings), UI (body/labels),
  mono (code/data/ids) — and a stack that **survives macOS**: either
  self-host two faces or choose a cross-platform pairing. Clamp display sizes
  fluidly (`clamp()`), the reference's one unforgivable mobile bug.
- **Hairline borders do the separating**, shadows reserved for true elevation;
  accents as 10–20 % alpha tints, solid fill only on primary actions.
- **Contrast floor 4.5:1** — raise `--faint`; no 10 px body copy.
- Keep the Innodata identity (navy ground, azure certification ink, copper
  caution) and keep the dossier conceit, but spend it: **one bold element per
  page** — retire the per-panel "Exhibit" stamps and the per-tile ghost
  numerals, keep the verdict stamp and one page numeral.
- Keep and extend `:focus-visible` (we are ahead of the reference here) and
  the global `prefers-reduced-motion` rule.

**H10. State and resilience.**
- **Label the wait**: a cold-start banner for the free-tier backend ("waking
  the evidence service — up to 50 s") and task-specific loading copy, never a
  bare spinner. Per-region skeletons that match the shape of what is coming.
- **Errors as checklists**, scoped to the panel that failed: message verbatim,
  "Please check:" causes, one **Retry** action — never destroy the page.
- **Content must never depend on an animation**: entrance animations animate
  *from* visible, or use a class applied after mount.
- Poll only when the tab is visible and the backend is writable; stop
  `railTick` entirely in read-only mode; clear `logTimer` on route change.

**H11. Identity direction (ours, not the reference's).** The reference is a
teaching product and reads warm and friendly. INNOFORGE is an evidence
product: it should read like a **laboratory instrument / court record** —
precise, calm, high-contrast, numeric. Concretely: tabular figures
everywhere, generous whitespace around few bold numbers, hairline rules, and
colour used almost exclusively to mean *verdict* (azure = proven, copper =
caution, red = failed) rather than decoration. The emotional target is
"audited", not "exciting".

---

## I. Risks of breaking functionality during the redesign

| # | Risk | Why it is real | Mitigation |
|---|---|---|---|
| 1 | **The two copies diverge further** | already happened once | unify before any redesign; verify both after |
| 2 | **Dossier regressions** | the task page is ~270 lines of the densest logic (equation grouping, calibration band maths, survivor set, transcript loader) and is the judge-facing centrepiece | rebuild it last, behind a visual diff against current screenshots |
| 3 | **Silent data-shape coupling** | the UI reads fields the API happens to emit (`stats.*`, `cal.per_model`, `gates[].{name,value,threshold,note}`, `r.accepted === "1"` as a **string**) with no schema and no tests | write down the contract per page before touching render code |
| 4 | **Removing "decoration" that is actually signal** | the stamp, the stepper, the verdict equation and the band plot all read as ornament but carry the argument | classify every element as signal/ornament explicitly, in writing, before deleting |
| 5 | **Breaking deep links** | `#/task/<id>` URLs may already be in the deck, the film and the submission | preserve every existing hash route; add redirects if renamed |
| 6 | **Job streaming is stateful and fragile** | offset paging, writer lock, cancel, toast transitions — easy to break invisibly since the deployed backend never exercises it | test locally against the real console backend, not the read-only deployment |
| 7 | **Zero automated coverage of the frontend** | no tests exist; `tests/test_console_api.py` covers the API only | add a smoke pass that loads all 9 routes and asserts no console errors + key text |
| 8 | **Live deployment is the demo** | Vercel auto-deploys `main`; a bad push is immediately the judges' view | work on a branch, use Vercel previews, merge only after review |
| 9 | **Backend read-path changes (H6) touch certified output** | `api.py` is also imported by the local console and covered by tests | additive readers only; run `pytest tests/` and `verify_claims.py` after |
| 10 | **Scope creep against a deadline** | submission is 6 Dec; the product itself is already final | stage the work: P0 bugs/credibility → P1 IA/onboarding → P2 full design system |

---

## Immediate P0 list (independent of any redesign)

These are small, isolated, and each one is visible to a judge:

1. Fix the `95/91/93` sort glyphs (`app.css:486-488`).
2. Add `harbor_matrix` to the verdict equation.
3. Replace the three `cachetools` strings with click equivalents.
4. Honour `read_only`: disable launch controls and stop the 2 s poll.
5. Mark the five submitted tasks and sort them first.
6. Clear `logTimer` on route change; stop leaking `window.onkeydown`.
7. Raise `--faint` to meet 4.5:1.
8. Wrap tables in a horizontal scroll container for small screens.

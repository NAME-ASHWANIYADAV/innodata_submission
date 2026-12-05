# Slide — Wireframes / Mock diagrams of the proposed solution

## What is on this page

| File | Use it for |
|---|---|
| `wireframe-shell.svg` | The main image: one shell, annotated, at three breakpoints |
| `wireframe-flow.svg` | Second image: screen map + the three-level disclosure pattern |
| `screens/01-workspace.jpg` | Proof shot — the operational overview |
| `screens/02-pipeline-drawer.jpg` | Proof shot — the drawer pattern, live |
| `screens/03-claims-audit.jpg` | Proof shot — claimed vs recomputed |
| `screens/04-task-certificate.jpg` | Proof shot — the certificate dossier |
| `screens/05-mobile-pipeline.jpg` | Proof shot — 375px |
| `screens/06-mobile-nav-drawer.jpg` | Proof shot — mobile navigation |

All SVGs are vector: insert straight into PowerPoint 2016+ or Canva and they
stay sharp at any size. All screenshots are the real running console, taken
on 4 Dec after the redesign — not mockups, not placeholders.

**Slide title:** Wireframes — and the built product beside them

---

## Recommended layout for one slide

Left two-thirds: `wireframe-shell.svg`.
Right third: a vertical stack of `01-workspace.jpg` and `02-pipeline-drawer.jpg`,
small, with the caption below.

**Caption under the screenshots:**
> Not a mockup. The same screens, running, at innoforgefrontend.vercel.app

If you have two slides to spend, put `wireframe-flow.svg` on the second with
the Claims and certificate shots.

---

## Speaker notes (about 90 seconds)

**Open with the claim that matters.**
> These are wireframes of a product that already exists. Every screen on the
> right is the live console, and you can open it yourself during judging.

**1 · One shell, not eight screens.**
The rail is 230px, grouped into Workspace / Operations / Data / System. It
collapses to a 60px icon rail and remembers that choice. The top bar is 52px:
breadcrumb, a global search on `/`, a live-run pill, and a read-only badge on
the cloud deployment. The shell owns the page header, so no page can invent
its own — which is why all eight look like one product.

**2 · One interaction pattern, learned once.**
Every section follows the same rule: the summary is in a table, the detail is
in a right-hand drawer, and only a dossier you explicitly ask for navigates
away. Close the drawer and your filters, scroll and sort are exactly as you
left them.

**Say why, not just what:**
> Evidence is read by comparison. A judge checks one candidate's gates, then
> wants the next one. With a detail page that is a round trip through the back
> button every time. With a drawer it is one click. The pattern exists because
> comparison has to be cheap.

**3 · Responsive is measured, not claimed.**
Below 1024px the rail becomes a drawer; below 720px detail drawers become
bottom sheets at 92dvh. We tested 11 routes at six widths — 1440, 1280, 1024,
768, 390, 360 — with **zero horizontal page overflow and zero console errors**
at every one. Touch targets meet 44px on coarse pointers.

**4 · First run explains itself, once.**
A welcome screen naming the six-step workflow, then an eight-step tour anchored
to the real navigation, with keyboard support. Both choices persist; neither
comes back on its own. Help in the top bar replays either.

**Close:**
> The design system is in the repository too — tokens, components and the
> contrast measurements behind them. The UI is an engineered artifact, same as
> the pipeline.

---

## If a judge asks "did you design this or generate it?"

Have these three facts ready:

1. **A design token layer with measured contrast.** Three colours were changed
   because they *failed* measurement, not because they looked wrong:
   muted text 4.03:1 → 4.98, control borders 2.90:1 → 3.27, and the accent
   blue is marked fill-only at 4.29:1 with a separate readable blue for text.
   The token reference page computes these live in the browser.
2. **A component system, so the pages cannot drift.** One `STATUS` vocabulary,
   one table component, one drawer. `emptyState` takes
   *(what this is, why it is empty, what to do next)* — the signature makes a
   bare "No data" hard to ship.
3. **An adversarial review of the result.** Eight review passes over the built
   UI raised 85 findings; 43 survived independent verification and were fixed —
   including two where a number on one page contradicted another page.

---

## Numbers you can quote on this slide

- **8 sections**, one shell, one interaction pattern
- **11 routes × 6 widths** verified — 0 overflow, 0 console errors
- **44px** touch targets under `pointer: coarse`
- **3 contrast failures** found by measurement and fixed
- **43 verified findings** fixed after adversarial review
- Zero runtime dependencies: no framework, no bundler, no CDN

---

## One honest caveat, if you are asked

The console is a **read** surface for the evidence. Runs can be launched from
the local console, but the cloud deployment is deliberately read-only: it
serves the artifact snapshot and refuses writes, and the UI says so rather
than offering buttons that cannot work. Settings is read-only for the same
reason — the API has no write endpoint, so the page offers no fake editing.

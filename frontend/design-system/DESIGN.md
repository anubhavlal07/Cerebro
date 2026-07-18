# Cerebro — Design System

> An instrument for thinking.

## Thesis

Cerebro is a deep-research workspace for people who run agents for a living. The design reads like serious internal ML tooling: calm, editorial, dense with real state — the opposite of a chat toy. We spend our one bold move on **state you can watch** (the graph and the interrupt), and keep everything around it quiet: neutral surfaces, hairline borders, one accent, monospace for every piece of machine truth. This is deliberately *not* AI-slop — no cream-and-terracotta, no acid-green-on-black, no zero-radius broadsheet.

## Source of truth

All values below come from [`tokens.css`](./tokens.css). Do not hardcode hexes — use the semantic tokens / Tailwind utilities it generates. `tokens.css` is imported into `app/globals.css` **after** Tailwind:

```css
@import "tailwindcss";
@import "../design-system/tokens.css";
```

Dark mode is driven by a `dark` class **or** `data-theme="dark"` on `<html>` (next-themes emits the class); a `prefers-color-scheme` fallback keeps things correct before the theme script runs. See [`preview.html`](./preview.html) for a live, no-network reference of every component below.

---

## Typography

Three roles, one family — **IBM Plex**, bundled via `next/font` (self-hosted, **no network fetch**). `next/font` exposes `--font-plex-sans` / `--font-plex-mono` / `--font-plex-serif`, which `tokens.css` maps onto `--font-sans` / `--font-mono` / `--font-serif` with system-safe fallbacks.

| Face | Token | Role |
| --- | --- | --- |
| **IBM Plex Sans** | `--font-sans` | All UI and body text — the instrument itself |
| **IBM Plex Mono** | `--font-mono` | Machine truth: ids, JSON, citations, timestamps, checkpoint ids, labels/eyebrows, node meta |
| **IBM Plex Serif** | `--font-serif` | The generated **report only** — so it reads as a document, not a chat log |

Body enables Plex's `cv05` + `ss01` features (tighter `i`/`l`/`1`, single-story `a`).

### Type scale — 4px grid, ~1.2 ratio, base = 14px

| Token | Size / line | Role & weight |
| --- | --- | --- |
| `text-3xl` | 34 / 44 | Hero / marketing only · sans 600 · `-0.02em` |
| `text-2xl` | 28 / 36 | Report H1 scale · sans 600 · `-0.01em` |
| `text-xl` | 22 / 28 | Panel headings · sans 600 · (report H1 renders here in **serif** 600) |
| `text-lg` | 18 / 28 | Section titles · sans 500 |
| `text-md` | 16 / 24 | Emphasized body · **report prose = serif 400** (set at 16/28 for leading) |
| `text-sm` | 14 / 20 | **BASE** body + UI · sans 400/500 |
| `text-xs` | 13 / 20 | Meta, node titles · mono 400 (node title is sans 500) |
| `text-2xs` | 12 / 16 | Captions, dot labels, timestamps · mono |

Eyebrows/labels: mono 11px, `letter-spacing 0.06–0.09em`, uppercase, `--ink-muted`, weight 500–600.

---

## Color

Neutrals do the structural work; the **single indigo-cobalt accent** is spent only on primary action, links, and the needs-you interrupt. Status colors are semantic — never decoration. Every hex is reproduced exactly from the brief; `*-tint` values are `color-mix(in oklab …)` derived and adapt to the active surface.

### Neutrals

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--canvas` | `#F5F6F8` | `#0F1116` | App background (elevation 0) |
| `--surface` | `#FFFFFF` | `#161922` | Panels, cards (elevation 1) |
| `--surface-2` | `#EEF0F3` | `#1C2029` | Insets, inputs, wells |
| `--border` | `#E1E4EA` | `#262B36` | Primary separator |
| `--ink` | `#191C22` | `#E6E8EC` | Primary text |
| `--ink-muted` | `#5A616E` | `#9199A6` | Secondary text, meta |

### Accent — indigo-cobalt

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--accent` | `#3B4BD8` | `#6474F0` | Primary action, links, interrupt |
| `--accent-hover` | `#2F3DBE` | `#7C8AF5` | Hover/active (derived) |
| `--accent-fg` | `#FFFFFF` | `#FFFFFF` | Text/icon on an accent fill |

### Status — graph lifecycle + report verification

| Token | Light | Dark | Meaning |
| --- | --- | --- | --- |
| `--idle` | `#9AA2B1` | `#8A92A0` | idle / queued |
| `--running` | `#C77D18` | `#E3A03C` | running / thinking (amber) |
| `--interrupt` | = `--accent` | = `--accent` | needs-you (pulses in accent) |
| `--done` | `#2E7D6B` | `#3FA189` | done / verified |
| `--error` | `#C0473B` | `#E0655A` | error / unsupported |

Each status has a `*-tint` fill for pills and node backgrounds. Light mixes status into surface at **12% (idle/interrupt) / 14% (running/done/error)**; dark lifts to **16% (idle) / 18% (all others)**. Focus ring `--ring` = `accent 55%` (light) / `60%` (dark) transparent.

### Elevation & borders

Light leans on **borders**; shadows stay soft. Dark leans on the **surface lightness step + border**; shadows are subtle and near-black.

| Token | Utility | Use |
| --- | --- | --- |
| `--elevation-sm` | `shadow-sm` | Resting panels, nodes |
| `--elevation-md` | `shadow-md` | Floating cards (HITL, workspace frame) |
| `--elevation-lg` | `shadow-lg` | Overlays, popovers |

Hairlines everywhere are `1px solid var(--border)`. The workspace frame fakes hairline gutters with a `1px` border-colored grid gap.

### Spacing — 4px grid

`--space-2xs 2` · `xs 4` · `sm 8` · `md 12` · `lg 16` · `xl 24` · `2xl 32` · `3xl 48`. (Tailwind spacing utilities map to the same grid.)

### Radii — never 0 (avoids the broadsheet look)

| Token | Value | Use |
| --- | --- | --- |
| `--radius-sm` | 6px | Buttons, inputs, chips, pills-of-record |
| `--radius-md` | 8px | Cards, graph nodes |
| `--radius-lg` | 10px | Raised/floating panels, HITL card |
| `--radius-full` | 9999px | Status dots, avatars, status pills |

---

## Motion — tied to state, reduced-motion safe

Durations `--duration-fast 120ms` / `base 180ms` / `slow 280ms`. Eases: `--ease-standard cubic-bezier(0.2,0,0,1)`, `--ease-out cubic-bezier(0,0,0.2,1)`, `--ease-in-out cubic-bezier(0.4,0,0.2,1)`.

Named animations (Tailwind `animate-*`): `node-run` (1.4s linear ∞ spin), `interrupt-pulse` (1.6s ∞ accent halo), `caret` (1s step blink), `shimmer` (1.2s skeleton), `settle` (220ms one-shot scale 0.985→1).

**Rule:** only *running* and *needs-you* move continuously — everything else is a single settle. Under `prefers-reduced-motion: reduce`, all animation/transition durations collapse to ~0; the running ring becomes a static dashed ring, the interrupt/HITL halo becomes a static `0 0 0 3px var(--ring)` glow, and the caret stays solid. State stays legible without motion.

---

## Graph — React Flow node-state language

Node anatomy: `--surface` fill, `1px` border, `radius-md`, padding `9/10`, `shadow-sm`. Top row = **dot** (8px, `radius-full`) + **title** (13/16, sans 500) + **badge** (mono 10/14, `radius-full`, pushed right). Below: **meta** (mono 11/16, `--ink-muted`, single-line ellipsis). Edges are `1.5px` border-colored; an **active** edge is a running-amber gradient.

| State | Dot / border | Badge | Motion |
| --- | --- | --- | --- |
| **idle** | `--idle` / default border | — | none |
| **queued** | `--idle` / **dashed** idle border | ink-muted on `idle-tint` | none |
| **running** | `--running` / running border | running on `running-tint` | dashed amber ring (`::before`, inset -4px) **spins** via `node-run` |
| **interrupted** | `--interrupt` / `1.5px` interrupt border | accent-fg on solid `--interrupt` | **accent halo pulse** via `interrupt-pulse` |
| **done** | `--done` / `done 55%`→border | done on `done-tint` | `settle` once |
| **error** | `--error` / error border | error on `error-tint` | shake once |

The signature: you *watch* progress — a spinning amber ring means work, a pulsing indigo halo means "you". No status word is required to read the graph.

### Status pill (reused in report + region heads)

`inline-flex`, mono 11/16 weight 500, `2/8` padding, `radius-full`, 7px dot. Variants pair text color + `*-tint` fill: `idle` (ink-muted/idle-tint), `running`, `interrupt` (accent/interrupt-tint), `done`, `error`.

---

## HITL approval card

The moment the run pauses for a human. Container: `--surface`, **`1.5px` `--interrupt` border**, `radius-lg`, `shadow-md`, `interrupt-pulse` halo (static ring under reduced motion). Three parts:

- **Head** — eyebrow row: interrupt dot + `needs you` (mono, uppercase, accent, weight 600) + right-aligned mono **checkpoint/node id** (e.g. `ckpt_7f3a · node.write_to_repo`). Then title (15px sans 600, plain-language: "Approve a file write") and a `--ink-muted` "why" line naming the tool/args in inline mono.
- **Body** — one `field` per argument: mono uppercase `label` + `val` box (mono 12/18, `surface-2`, `radius-sm`).
- **Foot** — action row on a `surface/canvas` tint, `border-top`.

### View vs. edit

| | Value box | Actions |
| --- | --- | --- |
| **View** | `.val` read-only on `--surface-2` | **Approve** (primary) · **Edit & Approve** (secondary) · **Reject** (ghost) |
| **Edit** | `.val.editing`: accent border + `0 0 0 3px var(--ring)`, `--surface` bg; changed spans wrapped in `.chg` (amber `running 22%` highlight) | **Approve edits** (primary) · **Approve as-is** (secondary) · **Reject** (ghost) |

Buttons: `radius-sm`, 13px weight 600. **Primary** = accent fill → `accent-hover`. **Secondary** = surface + border → `surface-2`. **Ghost** = transparent ink-muted; on hover it turns `--error` on `error-tint` (Reject is the only destructive path, and it says so only on intent).

---

## Center — conversation + streaming report

User turns are a compact `surface-2` bubble (`radius-md`), prefaced by a mono `who` label. The report is the editorial payoff: `--surface` card, **serif H1** (600), mono `doc-meta` (`draft · 6 sources · verified 4/6`), **serif prose at 16/28**. Citations are mono superscript `[n]` in accent (`.cite`). While streaming, an accent block **caret** blinks at the tail. A `sources` footer lists mono rows (`[n]` accent + url ink-muted ellipsis + a `verified`/`done` pill per source).

## Right — control & inspection

- **JSON state inspector** — `surface` card, mono bar with a `live` pill; `pre` on a faint `surface-2` wash. Syntax colors: keys `--accent`, strings `--done`, numbers `--running`, punctuation `--ink-muted`.
- **Checkpoint timeline** — vertical connector of border hairlines; each `node-dot` (12px) is idle by default, `--done` when committed, and the **head** checkpoint gets an accent ring halo. Rows: mono `ckpt_*` id + right-aligned mono time + a plain-language label + a `Fork from here` accent text button.

---

## State treatments & copy voice

Copy is design material. **Errors don't apologize and are never vague; empties invite action.** Sentence case, active voice, plain verbs, an action keeps its name through the whole flow.

| State | Treatment | Copy example |
| --- | --- | --- |
| **Empty** | eyebrow + title (15px 600) + muted line + primary CTA | "No run yet — Ask a question and the graph builds itself as agents pick up work." → **Start research** |
| **Loading** | `shimmer` skeleton bars + `running` pill | "planning the run" |
| **Streaming** | serif prose, inline `[n]` cites, blinking caret | live report text resolving token by token |
| **Error** | `error-tint` banner, `error 45%`→border, round `!` icon, two recovery actions | "Retrieval failed for 3 of 12 sources. Those endpoints timed out. Retry just the failed sources, or continue with the 9 that resolved." → **Retry 3 sources** · **Continue with 9** |

---

## Layout — three-region workspace

```
┌──────────────── topbar (52px, sticky, blur) ────────────────┐
├────────────┬───────────────────────────┬───────────────────┤
│  GRAPH     │  CONVERSATION + REPORT     │  CONTROL          │
│  300px     │  1fr                       │  320px            │
│            │                            │                   │
│ React Flow │ user turns +               │ HITL approval     │
│ dot-grid   │ streaming serif report     │ JSON inspector    │
│ live nodes │ with citations + sources   │ checkpoints/forks │
└────────────┴───────────────────────────┴───────────────────┘
```

- **Frame** — CSS grid `300px 1fr 320px`, `gap: 1px` on a `--border` background (produces hairline gutters), outer `1px` border, `radius-lg`, `shadow-md`, `overflow: hidden`, `min-height 560px`.
- **Region** — `--surface` column. **Region head**: `10/14` padding, `border-bottom`, `surface`→`canvas` tint bg, mono uppercase label, and a right-aligned status pill summarizing that region ("3 running", "streaming", "needs you").
- **Region body** — `14px` padding, `overflow: auto`, `flex: 1`.
- **Left = Graph** — React Flow canvas on a radial dot-grid (`ink 8%`, 16px). **Center = Conversation + report.** **Right = Control**: HITL card, JSON inspector, checkpoint timeline stacked with 14px gaps.
- **Topbar** — 52px, sticky, `surface 88%` + `backdrop-blur`, `border-bottom`; accent brand glyph, mono build tag, theme toggle.
- **Responsive** — below 960px the workspace collapses to a single column (`grid-template-columns: 1fr`) and reference grids reflow to 3/1 columns.

---

## Quality floor (non-negotiable)

Visible keyboard focus everywhere (`2px` accent outline, never removed) · WCAG-AA contrast on both themes · `prefers-reduced-motion` honored · light-first with a real, hand-tuned dark mode.

---

**For frontend-engineer:** build against `tokens.css` (Tailwind utilities + CSS vars) — never inline hexes. `preview.html` is the pixel reference for the workspace, nodes, HITL card, inspector, timeline, and state treatments. This doc is the intent; those two files are the exact values and treatments.

---

## Addendum — Corpus & documents (additive)

The document-upload / corpus feature adds **no hue, no font role, no new radius**. It reuses
the five-tone pill vocabulary, the shimmer skeleton, and the existing primitives. Full build
spec: [`../../docs/corpus-ux-spec.md`](../../docs/corpus-ux-spec.md). Three system-level notes
belong here:

- **Drawer — a new surface type.** Corpus management lives in a right-anchored, on-demand
  drawer (opened from the Topbar), *not* a 4th workspace column — the triptych stays intact. A
  drawer is edge-anchored (viewport right/top/bottom, below the 52px Topbar), so it reads as a
  **region** (no radius on the flush edge), on `--surface` with `border-l`, `shadow-lg`, and
  `Modal`'s scrim + focus contract (`role="dialog"`, Esc, focus trap, return focus). Slides in
  over `--duration-base`/`--ease-out`; reduced-motion shows it without transform.

- **Provenance badge family.** Sources are now tagged by origin without spending the accent:
  a mono 10px uppercase chip on `--surface-2`, distinguished by **label + leading marker**, not
  color — `YOUR DOC` (filled brand-square marker), `WEB` (hollow ring), `PAPER` (ring + dot).
  Provenance is orthogonal to the confidence pill; both can appear on one source row.

- **Destructive-confirm treatment.** Accent is reserved for non-destructive primary action, so
  a confirm-to-delete button reads **error at rest**: `text-error` on `bg-error-tint`, border
  `color-mix(in oklab, var(--error) 45%, var(--border))`, `radius-sm`, weight 600 — the same
  recipe as the error banner border. Promote to a `variant="danger"` on `ui/Button` if it
  recurs; today it is a documented one-off in `DeleteDocumentDialog`.

- **Ingest lifecycle maps onto existing status.** `queued`=`idle`, `extracting`/`chunking`/
  `embedding`=`running` (label changes, tone does not), `ready`=`done`, `failed`=`error`.
  Progress reuses `.graph-progress` (determinate by phase); unknown page/chunk counts show the
  `skeleton` shimmer until `ready`.

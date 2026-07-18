# Cerebro — Design System

> An instrument for thinking.

## Thesis

Cerebro is a deep-research workspace for people who run agents for a living. The redesigned
interface is built as the **calibrated glass of a precision instrument**, and the LangGraph is its
live readout. The mood is **refined and premium**: calm, exact, expensive — serious ML tooling, not
a chat toy. We spend our one bold move on the **graph reading as an instrument** — a calibration
graticule, illuminated readout modules, and a *signal* that sweeps a running module and flows down
active edges. Everything around it stays quiet: cool graphite-glass surfaces, hairline borders, one
luminous azure accent, and machine-truth set in mono.

This is deliberately *not* AI-slop — not cream-and-terracotta, not acid-on-black, not a zero-radius
broadsheet. The personality comes from the **type system, the azure signal, and the graph**, not
from decoration.

## Source of truth

All values come from [`tokens.css`](./tokens.css). **Never hardcode a hex** — use the semantic tokens
/ Tailwind utilities it generates (`bg-surface`, `text-ink-muted`, `border-border`, `text-accent`,
`bg-running-tint`, …). `tokens.css` is imported into `app/globals.css` after Tailwind. Component-level
treatments (graph nodes, report prose, HITL, JSON, skeletons, the legend) live in the `@layer
components` block of `globals.css` — reuse those classes; don't reinvent them.

Dark mode is driven by a `dark` class **or** `data-theme="dark"` on `<html>` (next-themes emits the
class); a `prefers-color-scheme` fallback keeps things correct before the theme script runs.

---

## Typography — the IBM Plex trio

One family, three scoped roles — **IBM Plex**, self-hosted via `next/font` (no network fetch). Keep the
role boundaries: sans is the instrument's chrome, mono is machine truth, serif is the document.

| Face | Token / utility | Role |
| --- | --- | --- |
| **IBM Plex Sans** (400–700) | `--font-sans` → `font-sans` (body default) | All **UI and body text**, plus display moments — the hero headline (`font-semibold`, upright, not italic) and HITL gate titles. |
| **IBM Plex Mono** (400–600) | `--font-mono` → `font-mono` | **Machine truth**: ids, JSON, citations, timestamps, checkpoint ids, node meta, telemetry readouts, eyebrows/labels. |
| **IBM Plex Serif** (400–600) | `--font-serif` → `font-serif` | The **report** — the streaming H1 and the body prose (16/28), so it reads as a published document. Lives inside `.report-prose` + the report title. |

Body enables Plex's `cv05` + `ss01` features. **Eyebrows/labels** use the `.eyebrow` class (mono 10.5px,
`letter-spacing 0.14em`, uppercase, `--ink-faint`, weight 600). Do not restyle it inline.

### Type scale — base 14px (`text-sm`)

`text-2xs 12` · `text-xs 13` · `text-sm 14` (**base**) · `text-md 16` · `text-lg 18` · `text-xl 22` ·
`text-2xl 28` · `text-3xl 36` · `text-4xl 48`. The hero reaches `text-3xl`/`text-4xl` in `font-sans`
semibold; the report title is `font-serif` semibold at `text-2xl`.

---

## Color

Neutrals do the structural work; the **single luminous azure accent** is spent only on primary action,
links, and the needs-you interrupt. Status colors are semantic — never decoration.

### Neutrals — cool graphite glass

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--canvas` | `#E7EAF0` | `#080A0F` | App background (elevation 0). Dark = deep instrument glass. |
| `--surface` | `#FFFFFF` | `#10131B` | Panels, cards, nodes (elevation 1) |
| `--surface-2` | `#EDEFF4` | `#171B25` | Insets, inputs, wells, value boxes |
| `--surface-3` | `#E2E6EE` | `#1E2431` | Deeper wells / recessed rows |
| `--border` | `#D8DDE7` | `#232935` | Primary hairline separator |
| `--border-strong` | `#C2C9D6` | `#333B4B` | Emphasised edges, dashed queued borders |
| `--ink` | `#12151C` | `#EAEDF3` | Primary text |
| `--ink-muted` | `#586173` | `#8B94A4` | Secondary text, meta |
| `--ink-faint` | `#8A93A4` | `#5C6473` | Eyebrows, faint captions, punctuation |

### Accent — luminous azure signal

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--accent` | `#1B5FE3` | `#5C9DFF` | Primary action, links, interrupt |
| `--accent-hover` | `#1650C4` | `#7DB2FF` | Hover/active |
| `--accent-fg` | `#FFFFFF` | `#06090F` | Text/icon on an accent fill |
| `--accent-tint` | mix 12% | mix 16% | Faint accent wash |

Dark mode gives the accent a real **glow** (`--signal-glow`) — used on the stream caret, running/
interrupt LEDs, and node dots. Light mode stays flat and precise.

### Status — instrument readout

| Token | Light | Dark | Meaning |
| --- | --- | --- | --- |
| `--idle` | `#8A93A4` | `#6E7889` | idle / queued |
| `--running` | `#BC7A12` | `#E4A23C` | running / thinking (amber signal) |
| `--interrupt` | = accent | = accent | needs-you (pulses in accent) |
| `--done` | `#12876A` | `#35B48F` | done / verified (jade) |
| `--error` | `#C43B31` | `#F0685A` | error / unsupported |

Each status has a `*-tint` fill for pills and node backgrounds. Focus ring `--ring` = accent 52% (light)
/ 60% (dark) transparent.

### Elevation & borders — glass casing

Raised surfaces read as glass: a **1px inner top highlight** (`--glass-hi`) + a soft shadow. Use the
`.glass` helper or `shadow-sm/md/lg`. Light leans on hairline borders and near-invisible shadows; dark
leans on the surface-lightness step + deeper shadows. Hairlines are `1px solid var(--border)`.

| Token | Utility | Use |
| --- | --- | --- |
| `--elevation-sm` | `shadow-sm` | Resting panels, nodes |
| `--elevation-md` | `shadow-md` | Floating cards (HITL, workspace frame, drawer) |
| `--elevation-lg` | `shadow-lg` | Overlays, popovers, modals |

### Spacing (4px grid) & radii

Spacing tokens `--space-*` map to the Tailwind grid (2/4/8/12/16/24/32/48). Radii — **never 0**:
`--radius-xs 4` · `sm 6` · `md 9` (nodes, cards) · `lg 12` (raised/floating panels, HITL) ·
`xl 16` (workspace frame) · `full`.

---

## Motion — tied to state, reduced-motion safe

Durations `--duration-fast 120` / `base 180` / `slow 280`. Eases: `--ease-standard`, `--ease-out`,
`--ease-in-out`.

Named animations (Tailwind `animate-*` or the classes in `globals.css`): a running node's border
**signal sweep** (conic comet via `@property --sweep`), `interrupt-pulse` (accent halo), the
`graph-progress` **flowing signal** meter, `caret` (glowing stream caret), `shimmer` (skeleton),
`settle` (done, one-shot).

**Rule:** only *running* and *needs-you* move continuously; everything else is a single settle. Under
`prefers-reduced-motion: reduce`, all continuous motion collapses — the sweep becomes a static dashed
ring, the interrupt/HITL halo becomes a static `0 0 0 3px var(--ring)` glow, the meter stops flowing,
the caret stays solid. State stays legible without motion.

---

## Signature — the graph as an instrument

The one thing Cerebro is remembered by: **you watch the signal move through the mind.**

- **Canvas** — a fine **calibration graticule** (React Flow `Lines` background, `--grid` / `--grid-fine`,
  ~32px major with a fainter minor grid), not a plain dot field. It reads as plotting glass.
- **Nodes = readout modules** (`.graph-node`) — glass casing (1px top highlight), a leading **LED dot**
  that glows in its state tone, a mono title, and a mono badge chip pushed right. A single-line mono
  `meta` row below.
- **Running** — the module border is traced by a travelling amber **signal sweep**; the LED glows.
- **Interrupted** — accent halo pulse; the LED glows accent. Gate nodes carry a left accent **gate bar**.
- **Done** — a jade LED + one-shot settle. **Error** — error border + LED.
- **Edges = signal paths** — thin hairlines at rest; the **active edge** (either endpoint running) turns
  amber, thickens, glows, and flows. Loop/back edges are muted dashed with a mono pill label.

Everything else in the app is calm so this reads as the hero.

## Status pill (reused everywhere)

`inline-flex`, mono 11px weight 500, `2/8` padding, `radius-full`, 7px dot. Tones pair text color +
`*-tint` fill: `idle` (ink-muted/idle-tint), `running`, `interrupt` (accent/interrupt-tint), `done`,
`error`. Use the `Pill` primitive — don't hand-roll.

---

## HITL approval card

The moment the instrument asks the operator. Container: `--surface`, **`1.5px --interrupt` border**,
`radius-lg`, glass highlight + `shadow-md`, `interrupt-pulse` halo (static ring under reduced motion).

- **Head** — eyebrow row: interrupt LED + `needs you` (mono, uppercase, accent, weight 600) +
  right-aligned mono **checkpoint · node** id. Title in **`font-sans`** semibold (~18px,
  plain-language: "Approve the research plan") and an `--ink-muted` "why" line.
- **Body** — one field per argument: mono uppercase label + `.field-value` box (mono 12/18, `surface-2`).
- **Foot** — action row on a `surface→canvas` tint, `border-top`.

Buttons (`ui/Button`): `radius-sm`, weight 600. **Primary** = accent fill → `accent-hover`.
**Secondary** = surface + border → `surface-2`. **Ghost** = transparent ink-muted; hover turns
`--error` on `error-tint` (Reject is the only destructive path, and says so only on intent).

---

## Center — conversation + streaming report

User turns: a compact `surface-2` bubble (`radius-md`), prefaced by a mono `who` label. The idle state
is a real **hero moment** — a `font-sans` semibold headline ("An instrument for thinking.") over a calm
composer, not dead white space. The report is the editorial payoff: `--surface` card, **`font-serif` H1**,
mono `doc-meta` (`draft · 6 sources · verified 4/6`), **IBM Plex Serif prose at
16/28**. Citations are mono superscript `[n]` in accent (`.report-cite`). While streaming, a glowing
accent block **caret** blinks at the tail. A `sources` footer lists mono rows (`[n]` + url + a
`verified`/`done` pill and provenance chip per source).

## Right — control & inspection

- **JSON state inspector** — `surface` card, mono bar with a `live` pill; `pre` on a faint `surface-2`
  wash. Syntax colors: keys `--accent`, strings `--done`, numbers/bools `--running`, punctuation
  `--ink-faint`.
- **Metrics** — tokens / cost / latency as a compact **instrument readout** cluster (mono figures with
  small labels). Cumulative across gates.
- **Checkpoint timeline** — a vertical hairline connector; each node-dot is idle by default, `--done`
  when committed, and the **head** checkpoint gets an accent ring halo. Rows: mono `ckpt_*` id +
  right-aligned mono time + a plain-language label + a `Fork from here` accent text button.

---

## State treatments & copy voice

Copy is design material. **Errors don't apologize and are never vague; empties invite action.** Sentence
case, active voice, plain verbs; an action keeps its name through the whole flow.

| State | Treatment | Copy example |
| --- | --- | --- |
| **Empty** | eyebrow + display title + muted line + primary CTA | "No run yet — ask a question and the graph builds itself as agents pick up work." → **Start research** |
| **Loading** | `shimmer` skeleton bars + `running` pill | "planning the run" |
| **Streaming** | serif prose, inline `[n]` cites, glowing caret | live report resolving token by token |
| **Error** | `error-tint` banner, `error 45%`→border, round `!` icon, two recovery actions | "Retrieval failed for 3 of 12 sources. Retry just those, or continue with the 9 that resolved." → **Retry 3 sources** · **Continue with 9** |

---

## Layout — three-region instrument

```
┌──────────────── top rail (56px, sticky, blur) ─────────────────┐
├────────────┬────────────────────────────┬────────────────────┤
│  GRAPH     │  CONVERSATION + REPORT      │  CONTROL           │
│  340px     │  1fr                        │  340px             │
│ readout    │ hero → user turns →         │ HITL · state ·     │
│ + graticule│ streaming serif report      │ metrics · forks    │
└────────────┴────────────────────────────┴────────────────────┘
```

- **Frame** — CSS grid `340px 1fr 340px`, `gap: 1px` on a `--border` background (hairline gutters),
  outer `1px` border, `radius-xl`, `shadow-md`, `overflow: hidden`.
- **Region** — `--surface` column. **Region head** (`RegionHead`): `10/14` padding, `border-bottom`,
  `surface→canvas` tint, `.eyebrow` label, right-aligned status `Pill`.
- **Top rail** — 56px, sticky, `surface 88%` + `backdrop-blur`, `border-bottom`; instrument brand mark +
  wordmark, a mono build/mode tag, right-aligned Sources + theme toggle.
- **Responsive** — below `lg` (1024px) the workspace stacks to a single column; each region keeps a
  sensible min-height.

---

## Quality floor (non-negotiable)

Visible keyboard focus everywhere (`2px` accent outline, never removed) · WCAG-AA contrast on both
themes · `prefers-reduced-motion` honored · light-first with a real, hand-tuned dark mode · the
**offline invariant** is untouched (this is pure presentation — no model/search/embedding path changes).

**For engineers:** build against `tokens.css` (Tailwind utilities + CSS vars) — never inline hexes.
Reuse the `@layer components` classes in `globals.css`. This doc is the intent; `tokens.css` +
`globals.css` are the exact values.

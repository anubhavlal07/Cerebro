# Cerebro - Corpus & Document Upload: UX Spec

> Design spec only. No component code. Build against `frontend/design-system/tokens.css`
> and the existing primitives; never inline hexes. This document is the intent and the
> exact states/microcopy; `DESIGN.md` + `preview.html` remain the pixel reference for the
> shared primitives it reuses.

## 0. Subject and single job

**Who:** the research team who already run agents here. They now want the run to draw on
their *own* documents, not just the web.

**The one job of this feature surface:** let a person *curate a small private library* and
then *point a run at it*. Curation is a deliberate, low-frequency task. Choosing sources is
a high-frequency, at-ask-time decision. Those are two different jobs and they get two
different homes (Section 3).

**Non-goals (stay in lane):** no document viewer/annotator, no folders/tags, no sharing or
permissions UI, no OCR settings. Extraction is a backend concern; the UI only *reports* it.

**Design contract carried over from the existing system:**
- One accent (indigo-cobalt), spent only on primary action / links / interrupt. The corpus
  feature adds **no new hue**.
- Status is semantic, never decoration. Everything maps onto the five-tone pill vocabulary
  (`idle / running / interrupt / done / error`) and the shimmer skeleton.
- Mono for machine truth (filenames, sizes, page/chunk counts, ingest phase). Sans for UI.
- Calm surfaces, hairline borders, radii never 0, motion only for *running* and *needs-you*.
- Copy voice: sentence case, active voice, errors do not apologize and are never vague,
  empties invite action, an action keeps its name through the whole flow.

---

## 1. Component inventory (`components/documents/*`)

New components. Each column names the existing primitives/tokens it is built from so nothing
is reinvented.

| New component | Role | Reuses |
| --- | --- | --- |
| `SourcesButton.tsx` | Topbar trigger that opens the drawer; shows corpus count + a live ingest dot | `ui/Button` (secondary, sm), `ui/Pill` dot, `eyebrow`/mono type |
| `SourcesDrawer.tsx` | Right-anchored sheet: the corpus home. Header + Uploader + DocumentList | `ui/RegionHead` pattern, `ui/Pill`, `Modal`'s scrim/focus contract, `shadow-lg` |
| `Uploader.tsx` | Drag-drop zone + file picker + client-side validation | `surface-2` well, `radius-md`, `--ring`, `ui/Button` primary |
| `DocumentList.tsx` | List container; owns empty / loading / error / populated states | `ui/EmptyState`, `skeleton`, the error-banner treatment, `eyebrow` |
| `DocumentRow.tsx` | One document: name, meta, page/chunk counts, status, row actions | `ui/Pill`, `IngestStatus`, `.graph-progress` micro-bar, `skeleton`, `ui/Button` |
| `IngestStatus.tsx` | Pure mapping: ingest phase -> `PillTone` + label (+ progress %) | `ui/Pill`, tokens only |
| `DeleteDocumentDialog.tsx` | Delete-with-confirm | `ui/Modal`, `ui/Button` (see destructive-confirm note, 5.3) |
| `SourceScope.tsx` | Run-scoping control: "Research using: web + your N documents" | mono meta chip, small popover, `ui/Button`, `--ring` focus |
| `CorpusSourceBadge.tsx` | The "your document" badge distinguishing corpus vs web/academic sources | mono 10px chip, `surface-2`, brand-square marker |

**Edits to existing files (no rewrites):**
- `Topbar.tsx` - mount `SourcesButton` on the right, left of `ThemeToggle`.
- `conversation/QuestionComposer.tsx` - add `SourceScope` in the footer row, left of the
  run button; thread the chosen scope into `onSubmit`.
- `hitl/HitlCard.tsx` (plan gate) - add an editable `SOURCES` field driven by `SourceScope`.
- `conversation/Findings.tsx` - render `CorpusSourceBadge` and doc+page/section for corpus
  findings instead of a URL.
- `conversation/Report.tsx` / `Conversation.tsx` - report meta gains an optional
  "N from your docs" clause; citation resolution unchanged (still scrolls to the finding).

**Supporting (non-visual, for the frontend engineer, not this spec's concern to detail):**
a `lib/documents` module for the ingest phase type + the `phase -> tone/label/pct` table in
Section 4, and a source-kind discriminator (`web | academic | corpus`) on findings.

---

## 2. Accepted types, size and count limits

Surface these *before* the user picks a file (in the drop zone hint) and *again* precisely on
rejection. Values are configuration defaults; keep them in one constants file so copy and
validation never drift.

- **Types:** PDF, DOCX, TXT, MD. (Match on extension + MIME; reject the rest client-side.)
- **Per-file size:** 25 MB.
- **Per-batch count:** 20 files at a time.
- **Corpus soft cap:** 200 documents (warn at the cap; do not hard-block silently).

Drop-zone hint copy (mono, `ink-muted`): `PDF, DOCX, TXT, MD  -  up to 25 MB each, 20 at a time`

---

## 3. Placement decision (the important one)

### 3.1 Corpus management lives in a toggleable Sources drawer, not a 4th column

The workspace is a deliberately dense triptych - `340px / 1fr / 320px` (`Workspace.tsx`),
each column already carrying live state (graph, streaming report, control/HITL). A permanent
4th column would either crush the center report (the editorial payoff) or force the whole grid
narrower than its `min-h`/content wants. It would also give a *low-frequency curation task*
equal standing with the *high-frequency watch-the-run* surfaces, which is the wrong hierarchy.

**Decision:** corpus management is an **on-demand right-anchored drawer**, opened from the
Topbar. The triptych is never disturbed. Curation happens when you choose to curate; the rest
of the time the library is a count and a dot in the Topbar.

**Drawer anatomy:**
- Slides in from the right, anchored to the viewport's right/top/bottom edges below the 52px
  Topbar. Width `min(440px, 92vw)`.
- `bg-surface`, `border-l border-border`, `shadow-lg`. It meets the viewport edges, so the
  flush right edge carries no radius (it reads as a region, like the workspace columns, not a
  floating card). No inner content ever gets a 0-radius card.
- Scrim: reuse `Modal`'s `bg-[color-mix(in_oklab,var(--ink)_38%,transparent)]`. Click-scrim
  and Esc close it. It is a `role="dialog" aria-modal="true"` with a focus trap and
  return-focus-to-trigger, exactly like `Modal`.
- Header: `RegionHead`-style bar - eyebrow label `SOURCES / CORPUS` on the left, a summary
  `Pill` on the right (see 5.1), and a `Close` button (`ui/Button` secondary sm), mirroring
  `Modal`'s header.
- Body (scroll region, `p-3.5`, matches region-body padding): `Uploader` pinned at top, then
  `DocumentList` below it.
- Motion: `transform: translateX` in over `--duration-base` `--ease-out`; scrim fades. Under
  `prefers-reduced-motion`, it appears with no transform (the global contract already collapses
  the transition to ~0). No continuous motion anywhere in the drawer.

### 3.2 The run-scoping decision lives at ask-time (and is editable at the plan gate)

Which sources a run uses is a *per-run* decision and must sit where the run is defined, not
buried in the drawer. Two touchpoints, one control (`SourceScope`, Section 6):

1. **QuestionComposer footer** - a compact control reading `Research using: web + your 12
   documents`, left of the run button. Set it before you hit "Start research".
2. **Plan gate (HITL plan card)** - the same scope appears as an editable `SOURCES` field, so
   you can change your mind after seeing the decomposed plan, before approving it. Changes use
   the existing HITL edit treatment (accent border + `.chg` amber highlight).

Rationale: the composer is where intent forms; the plan gate is the system's built-in
"last look" moment. Reusing that existing gate for scope keeps zero new modals in the run flow.

---

## 4. Per-document ingestion status

The backend pipeline is a linear lifecycle. It maps cleanly onto the pill vocabulary + shimmer
- **no new status colors**. `queued` reuses the `idle` tone (same choice the graph already
makes for queued nodes); the three work phases all read as `running` amber with a changing
label; terminal states are `done` and `error`.

### 4.1 Phase -> tone / label / progress table

| Ingest phase | `PillTone` | Pill label (mono) | Progress bar | Count cells |
| --- | --- | --- | --- | --- |
| `queued` | `idle` | `queued` | none (bar hidden) | `-` placeholder |
| `extracting` | `running` | `extracting` | 33%, tone=running | shimmer |
| `chunking` | `running` | `chunking` | 66%, tone=running | shimmer |
| `embedding` | `running` | `embedding` | 90%, tone=running | shimmer |
| `ready` | `done` | `ready` | 100% then hides on settle | real counts |
| `failed` | `error` | `failed` | hidden; row shows error affordance | `-` |

**Progress bar:** reuse the existing `.graph-progress` / `.graph-progress__fill` pair (3px,
`data-tone` driven) placed as a hairline under the row while the doc is in a `running` phase.
It is determinate by phase (the three coarse stops above) - honest about *which* step, not
faking a smooth percentage the backend does not emit. On `ready` it fills to 100%, plays the
one-shot `settle`, then the bar hides and the counts appear.

**Shimmer:** the page/chunk **count cells** render `skeleton` bars (the existing shimmer) for
the entire time a doc is not yet `ready`. This is the "we are still computing these numbers"
signal, complementing the pill. Under reduced motion the skeleton freezes to a static bar per
the existing contract.

**Optimistic queued row:** the instant files are accepted (drop or pick), rows appear at the
top of the list with the `queued` pill, real filename + size (already known client-side), and
`-` count placeholders - before any server round-trip. They transition to `extracting` when the
backend confirms. If the upload POST fails, the row flips straight to `failed` (see error copy).

### 4.2 DocumentRow anatomy

Row on `bg-surface`, `border-b border-border` between rows (hairline list), `py-2.5 px-3.5`:

```
[icon]  filename.pdf                                   [ pill: extracting ]
        PDF · 2.4 MB · reading pages                   (row actions on hover/focus)
        ---------------------------------------------- (graph-progress micro-bar, running)
```

- **Line 1:** a small file-type glyph (mono monogram `PDF`/`DOC`/`TXT`/`MD` in a
  `surface-2` chip, `radius-sm`, `ink-muted` - no icon-font dependency), then the **filename**
  (sans 14/20, `text-ink`, `truncate`, `title` = full name), then the status **Pill**
  pushed right.
- **Line 2 (meta, mono 12/16 `ink-muted`, single line, ellipsis):** `TYPE · SIZE · <phase note>`
  where the phase note is the phrase from 5.2. On `ready` this becomes
  `PDF · 2.4 MB · 12 pages · 148 chunks`.
- **Line 3 (conditional):** the `running` micro progress bar, or - when `failed` - the inline
  error affordance (5.2): reason text + `Re-ingest` (secondary sm) + `Remove` (ghost sm).
- **Row actions (default state, revealed on row hover / keyboard focus so the resting list
  stays quiet):** `Re-ingest` appears only for `failed` and `ready` rows; `Remove` (ghost sm,
  turns error on hover per the Button contract) opens the delete dialog. Keep both reachable
  by keyboard without hover (focus-within reveals them).

### 4.3 Re-ingest (retry) action

- Label is **`Re-ingest`** everywhere it appears (failed row, ready row, error banner) - the
  action keeps its name through the flow.
- On click, the row returns to `queued` -> `extracting -> chunking -> embedding` optimistically;
  existing counts (if any) are replaced by shimmer until the new `ready`.
- Re-ingest is available on `ready` rows too (e.g. after the source file changed / a better
  extractor shipped), not only on failure.

---

## 5. Corpus management: list, counts, delete, and the state set

### 5.1 Drawer summary pill (header, right side)

Summarize the whole corpus in one pill, using the same precedence logic the graph uses
(`GraphPanel.summarize`): if anything is `failed` -> `error` `"1 failed"`; else if anything is
in a work phase -> `running` `"3 ingesting"`; else if all `ready` -> `done` `"12 ready"`; else
`idle` `"empty"`.

### 5.2 DocumentList states (all required)

| State | Treatment | Copy |
| --- | --- | --- |
| **Loading** | 3-4 `skeleton` rows (shimmer), header pill `idle` `"loading"` | (no prose; skeletons only) |
| **Empty** | `ui/EmptyState` centered in the body, `Uploader` is the action | eyebrow `CORPUS EMPTY`; title `Add documents for the research team to draw on.`; body `Upload PDFs, Word files, or notes. Cerebro extracts, chunks, and embeds them so runs can cite your own sources next to the web.` |
| **Error (list load)** | The existing error-banner treatment (`error-tint` bg, `border` = `error 45% -> border`, round `!` glyph), reused verbatim from `Conversation.tsx` | title `Couldn't load your corpus.`; body names the cause (e.g. `The corpus service didn't respond.`); action `Try again` |
| **Populated** | Hairline list of `DocumentRow`s; `Uploader` stays pinned above | - |

Per-row phase notes (mono, line 2 of the row):

| Phase | Meta phrase |
| --- | --- |
| queued | `waiting to start` |
| extracting | `reading pages` |
| chunking | `splitting into passages` |
| embedding | `building vectors` |
| ready | `12 pages · 148 chunks` |
| failed | `couldn't read this file - it may be scanned or password-protected` (or the server's specific reason) |

Upload rejection copy (inline under the drop zone, `error` tone, not a modal):
- Wrong type: `report.xlsx isn't a supported type. Use PDF, DOCX, TXT, or MD.`
- Too big: `slides.pdf is 41 MB. The limit is 25 MB per file.`
- Too many: `You dropped 26 files. Add up to 20 at a time.`
- Upload failed (row flips to failed): `Upload didn't finish.` + `Re-ingest`.

### 5.3 Delete-with-confirm (`DeleteDocumentDialog`, reuses `ui/Modal`)

- Trigger: `Remove` (ghost sm) on the row.
- `Modal` title: `Remove document`.
- Body: `Remove <b>{filename}</b> from your corpus? Research runs will stop retrieving from it.
  This can't be undone.`
- Actions (right-aligned in the modal footer):
  - `Cancel` - `ui/Button` secondary (also the focus target on open, via `Modal`'s `closeRef`
    pattern applied to Cancel).
  - `Remove` - **destructive-confirm treatment**: because accent is reserved for
    non-destructive primary action, the confirm button here is *error at rest*, not just on
    hover: `text-error`, `bg-error-tint`, `border` = `color-mix(in oklab, var(--error) 45%,
    var(--border))`, `radius-sm`, weight 600 (this is the same color recipe as the error
    banner border, so it stays in-system). If this pattern recurs, promote it to a
    `variant="danger"` on `ui/Button`; for now it is a documented one-off.
- While the delete request is in flight, the row shows a transient `idle` pill `"removing"`;
  on success the row leaves the list with a `settle`; on failure it returns and shows the
  error banner phrasing `Couldn't remove {filename}.` + `Try again`.

---

## 6. Run-scoping control (`SourceScope`)

One control, two mount points (Section 3.2). It never introduces a second accent or a heavy
widget - it is a mono meta line that opens a small popover.

### 6.1 Trigger (resting)

Mono 12/16, `ink-muted`, with the scope clause in `text-ink`:

- Corpus non-empty (default scope = web + docs): `Research using: web + your 12 documents`
- Docs-only scope: `Research using: your 12 documents`
- Web-only scope: `Research using: web only`
- Corpus empty: `Research using: web only` followed by a link `Add yours` (accent, opens the
  drawer). No scope chooser is shown when there is nothing to scope to.

The clause is the interactive target (button, `--ring` focus, `radius-sm`). Chevron/caret is a
plain mono `v` marker, not an icon dependency.

### 6.2 Popover (open)

A small `surface` card, `border`, `radius-md`, `shadow-lg`, anchored to the trigger. Three
radio options + one footer link:

- `( ) Web + your documents`   (default when corpus non-empty)
- `( ) Your documents only`
- `( ) Web only`
- footer link: `Manage corpus` -> opens the `SourcesDrawer`.

Disable the two "your documents" options when the corpus is empty or has zero `ready` docs,
with a mono hint `No ready documents yet.` Selecting closes the popover and updates the trigger.

### 6.3 At the plan gate (HITL plan card)

Add a `SOURCES` field to the plan card body, using the existing HITL field anatomy (mono
uppercase label + value box). The value box shows the current scope clause; an `Edit` control
opens the same popover. A changed scope is wrapped in `.chg` (amber `running 22%` highlight),
exactly like edited HITL args, so the diff from the ask-time choice is visible before approval.

### 6.4 Locked during a run

Once a run is streaming, the composer `SourceScope` renders read-only (mono, `ink-muted`, no
popover) - scope is fixed for the run; change it at the next plan gate or the next ask. This
mirrors how the composer already disables while `busy`.

---

## 7. Corpus-citation treatment

A run can now cite the web, academic sources, and *your documents*. The reader must be able to
tell "this came from my own library" at a glance - without spending the accent (reserved for
action/links/interrupt/cite superscripts).

### 7.1 Source badge family (`CorpusSourceBadge`)

A consistent chip family - mono 10/14, uppercase, `radius-full`, `1px` padding block / `6px`
inline, on `surface-2`, `ink-muted` text - distinguished by **label + a leading marker**, not
by color:

| Kind | Label | Marker | Rationale |
| --- | --- | --- | --- |
| `corpus` (your doc) | `YOUR DOC` | 7px filled square, `radius-sm` 2px, `--ink` fill (echoes the Cerebro brand glyph in `Topbar`) | "from your library" reads instantly; the brand square signals ownership |
| `web` | `WEB` | 7px hollow ring (1px `--ink-muted` border) | neutral, the common case |
| `academic` | `PAPER` | 7px ring with a center dot | subtle differentiation, same weight |

No status color is used - these are provenance, not lifecycle. Confidence stays on the existing
confidence pill (`Findings.confidenceTone`); provenance and confidence are orthogonal and read
as two separate chips on the row.

### 7.2 Findings row for a corpus source

Today a finding row is `[n] · title / source-url · confidence pill` (`Findings.tsx`). For a
`corpus` finding, replace the URL line with the **resolved locator** and add the badge:

```
[3]  Q3 pricing model assumptions                      YOUR DOC   [ verified · 88% ]
     pricing-memo.pdf · p.12                            (badge)    (confidence pill)
```

- Line 1: `[n]` accent + title (unchanged).
- Line 2 (mono, `ink-muted`): the locator - `filename · p.12` for paged docs (PDF/DOCX) or
  `filename · Section 2.3` / `filename · para 40` for flowing docs (MD/TXT). This is the
  citation *resolving to doc + page/section*, the corpus analogue of the web URL.
- Badge (`CorpusSourceBadge kind="corpus"`) between the title block and the confidence pill.
- Web/academic rows get their badge too, so the list is scannable by provenance.

### 7.3 Inline `[n]` citations and report meta

- Inline `[n]` superscripts in the report stay exactly as they are (`report-cite`, accent,
  click -> `onCite(n)` scrolls to the finding). No per-kind styling inline - the provenance is
  revealed at the resolved finding, keeping the prose calm.
- Report meta (`Conversation.reportMeta`) gains an optional trailing clause when any corpus
  sources are used: `final · 12 sources · verified 9/12 · 5 from your docs`. Omit the clause
  when zero corpus sources contributed. (Keep the existing middot separator so it reads as one
  meta line.)

---

## 8. State matrix (single source of truth for the engineer)

| Surface | States to implement |
| --- | --- |
| `Uploader` | rest; drag-over (accent border + `0 0 0 3px var(--ring)` on the `surface-2` well); rejecting (inline error copy, 5.2); busy (accepting a batch - button shows a `running` dot, still interactive) |
| `DocumentRow` (ingest) | queued, extracting, chunking, embedding, ready, failed, removing (transient) |
| `DocumentList` | loading, empty, error, populated (Section 5.2) |
| `SourcesDrawer` | closed, open, open+empty, open+error |
| `SourcesButton` (Topbar) | idle (count only), ingesting (count + `running` dot), empty (count `0`, still opens to the empty state) |
| `SourceScope` | corpus-empty (web-only + `Add yours`), corpus-present (chooser), plan-gate editable, run-locked read-only |
| `CorpusSourceBadge` | corpus / web / academic |
| `DeleteDocumentDialog` | confirm, deleting, delete-failed |

---

## 9. Microcopy master list (exact strings)

Drop-zone (rest): `Drop files here or choose files`  /  hint `PDF, DOCX, TXT, MD  -  up to 25 MB each, 20 at a time`
Drop-zone (drag-over): `Release to add to your corpus`
Uploader primary button: `Choose files`

Ingest pills: `queued` / `extracting` / `chunking` / `embedding` / `ready` / `failed`
Row actions: `Re-ingest` / `Remove`
Removing pill: `removing`

Empty corpus: eyebrow `CORPUS EMPTY` · title `Add documents for the research team to draw on.` · body `Upload PDFs, Word files, or notes. Cerebro extracts, chunks, and embeds them so runs can cite your own sources next to the web.`
Corpus load error: `Couldn't load your corpus.` + reason + `Try again`
Delete dialog: title `Remove document` · body `Remove {name} from your corpus? Research runs will stop retrieving from it. This can't be undone.` · `Cancel` / `Remove`
Delete failed: `Couldn't remove {name}.` + `Try again`

Rejections: `{name} isn't a supported type. Use PDF, DOCX, TXT, or MD.` · `{name} is {size}. The limit is 25 MB per file.` · `You dropped {k} files. Add up to 20 at a time.`
Upload failed row: `Upload didn't finish.` + `Re-ingest`
Failed extraction reason (default): `Couldn't read this file - it may be scanned or password-protected.`

Topbar button: `Sources` + count; aria-label `Open sources and corpus`
Drawer header eyebrow: `SOURCES / CORPUS`; drawer summary pill labels: `loading` / `empty` / `{n} ready` / `{n} ingesting` / `{n} failed`

Scope trigger: `Research using: web + your {n} documents` / `Research using: your {n} documents` / `Research using: web only`  · empty-corpus link `Add yours`
Scope popover: `Web + your documents` / `Your documents only` / `Web only` · footer `Manage corpus` · disabled hint `No ready documents yet.`
Plan-gate field label: `SOURCES`

Source badges: `YOUR DOC` / `WEB` / `PAPER`
Corpus locator: `{filename} · p.{n}` (paged) / `{filename} · Section {x}` (flowing)
Report meta clause: ` · {n} from your docs`

aria-live announcements (polite): `{name} is ready.` · `{name} failed to ingest.` · `Removed {name}.`

---

## 10. Tokens, spacing, type (reuse map)

- **Type:** filenames sans `text-sm` (14/20). All machine truth (type chip, size, counts,
  phase note, locators, scope clause, badges) is mono - sizes 10-12px per the existing meta/
  eyebrow scale. Drawer/section labels use the `.eyebrow` class (mono 11px, `0.09em`, upper).
- **Spacing:** 4px grid. Drawer/list body padding `p-3.5` (matches region bodies). Row padding
  `py-2.5 px-3.5`. Gaps between stacked panels `gap-3.5`, matching `ControlPanel`.
- **Color:** neutrals do the structure; status via the five tones + tints only; provenance
  badges are neutral (`surface-2` / `ink` / `ink-muted`). No new tokens required.
- **Radii:** chips/pills/buttons `radius-sm` or `radius-full`; the drop-zone well and popover
  `radius-md`; the drawer meets viewport edges so it carries no radius (region, not card).
- **Elevation:** drawer + popover `shadow-lg`; rows are flat (hairline-separated), matching the
  list-not-cards density of the timeline/inspector.
- **Motion:** drawer slide `--duration-base`/`--ease-out`; `settle` one-shot on ready and on
  row removal; running micro-bar is the only continuous-ish motion and it is determinate by
  phase (not a spinner). Shimmer only on count cells / loading skeletons. All of this collapses
  correctly under the existing `prefers-reduced-motion` contract.

---

## 11. Accessibility floor (non-negotiable, mirrors the system)

- Drawer and delete dialog: `role="dialog" aria-modal="true"`, focus trap, Esc to close,
  return focus to the trigger (the `Modal` contract; extend it to the drawer).
- Drop zone is keyboard-operable: it is a labeled button that opens the native file input;
  drag is an enhancement, never the only path. Announce drag-over via `aria-` state, not color
  alone.
- Status is never color-only: every pill carries its text label; the progress bar has an
  `aria-valuenow` (reuse the `role="progressbar"` pattern already on `.graph-progress` in
  `GraphPanel`). Ingest transitions announce via a polite `aria-live` region (Section 9).
- Contrast AA on both themes (the tokens already guarantee this for the tones used).
- Touch targets >= 44px on the responsive/mobile surface; row actions get real hit-area even
  though they are visually quiet at rest.
- Visible keyboard focus everywhere (`2px` accent outline, never removed) - inherited from base.

---

## 12. Responsive web (immediate) and mobile (deferred)

**Responsive web is the immediate cross-device surface.** Below the existing 960px breakpoint
(where `Workspace` collapses to one column):
- The drawer becomes a **full-width bottom sheet** (or full-screen overlay under the Topbar),
  same header/body, dragged/tapped to dismiss; width = 100vw.
- `SourceScope`'s popover becomes a full-width sheet with the same three options.
- `SourcesButton` collapses to a compact `Sources {n}` with the ingest dot; label may hide
  under the smallest widths, count + dot remain.
- DocumentRow keeps line 1 / line 2 stacking; row actions are always visible (no hover) at
  touch sizes.

**Mobile (Expo / React Native) is a defined, deferrable follow-up** - not in this milestone:
- Corpus is a dedicated screen reached from the app's nav (tab or stack route), not a drawer.
- Upload uses the platform document picker (`expo-document-picker`); drag-drop does not apply.
- The status vocabulary, phase table, badge family, and all microcopy port unchanged; tokens
  come from the shared design system. iOS uses a HIG sheet + swipe-to-delete on rows with a
  confirm; Android uses a Material bottom sheet + a confirm dialog. Spec these when the native
  milestone opens; nothing here blocks it.

---

## 13. Handoff

Frontend-engineer: build the components in Section 1 against `tokens.css` + the named
primitives; implement every state in Section 8 with the exact copy in Section 9; wire the
`phase -> tone/label/pct` table in Section 4 as the single mapping. The additive
"Corpus & documents" note appended to `DESIGN.md` records the two system-level additions
(the drawer as a new surface type, the provenance badge family, the destructive-confirm
treatment). Nothing in this feature adds a hue, a font role, or a new radius.

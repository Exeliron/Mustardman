# Action Plan: The Mustard Man — Design Fixes

Site is a single-file build: all markup, CSS, and JS live in `index.html` (~95KB) in the repo root. Verified against the actual source, not guesswork — line numbers below are current as of this session.

Paste each numbered prompt below into Claude Code (or one combined prompt if you want it done in one pass) from the repo root.

---

## 1. Reduce stacked divider clutter above the fold

Four separate horizontal rules render within ~150px before any post content: `.home-hero` border-bottom (line 74), `.hero-rule` pseudo-border with "LIFE & THOUGHTS" text (lines 87–88), `nav` border-bottom (line 99), and `.latest-bar` ticker border-bottom (line 119). Visually noisy.

**Prompt:**
> In `index.html`, the homepage has four consecutive horizontal border rules between the hero and the post feed: `.home-hero` border-bottom, the `.hero-rule` divider ("LIFE & THOUGHTS — EST. 2025"), the `nav` border-bottom, and the `.latest-bar` ("NOW READING") border-bottom. Remove the `.home-hero` border-bottom and merge the `.hero-rule` divider styling into the top of the `.latest-bar` ticker instead, so there's one rule between the hero and the sticky nav, and one rule below the ticker. Keep the "LIFE & THOUGHTS — EST. 2025" text but move it so it doesn't add a fourth separate line.

---

## 2. Fix hardcoded category tag color

`.c-cat` (line 150) sets `color: var(--bl)` (cyan, `#00cfff`) unconditionally — every post's category label ("ENTRY", "BEGINNINGS", etc.) renders the same cyan regardless of what the category actually is, so it looks category-coded but isn't. The category value comes from `p.tags[0]` in the `cardHtml` function (~line 1201).

**Prompt:**
> In `index.html`, `.c-cat` (around line 150) hardcodes `color: var(--bl)` for every category label, but categories are dynamic values pulled from `p.tags[0]` in the `cardHtml` function (~line 1201). Either (a) make the color meaningful by mapping specific category strings to specific colors from the existing palette (`--mu` gold, `--gr` green, `--bl` blue, `--rd` red) with a fallback to gold for unmapped tags, or (b) if per-category color isn't wanted, just change `.c-cat` to use `var(--mu)` so it matches the rest of the gold/green brand palette instead of an arbitrary cyan. Pick option (a) since categories are already differentiated in the data.

---

## 3. Read-time separator legibility

`.c-read` (line 152) renders as `~{mins} MIN` — at 12px in Pixelify Sans the `~` can read like a dash ("‑7 MIN" instead of "~7 MIN") at a glance.

**Prompt:**
> In `index.html`, the `cardHtml` function (~line 1210) renders read time as `~${mins} MIN` using the `.c-read` class (line 152, Pixelify Sans 12px). At small sizes the tilde reads ambiguously like a minus sign. Change the separator to a middot (`${mins} MIN READ` or `· ${mins} MIN`) for clarity, and apply the same fix to the post-page read time using `#xp-read` (~line 682, 1260).

---

## Checked and NOT an issue (skip)

- **Card excerpt contrast**: `.card-excerpt` is `#aaa` on `.card` background `#181818` — contrast ratio ≈ 8.7:1, well above the 4.5:1 AA minimum. No action needed.
- **Primary/secondary CTA hierarchy**: `.hero-btn.primary` (solid gold, on-site "READ THE BLOG") vs. `.hero-textlink` (underlined text, offsite Substack link) — this hierarchy is already correct. No action needed.

---

## Suggested order

Do #2 first (clearest, most visible fix), then #1 (layout change, touch CSS only), then #3 (one-line JS string change). After each, reload the live site and compare against the screenshot to confirm the fix landed before moving to the next.

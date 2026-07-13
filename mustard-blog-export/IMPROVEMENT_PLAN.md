# The Mustard Man — Improvement Plan
*Analysis date: 2026-07-12 · Based on index.html (deployed version), Firebase config, and the live site at the-mustard-man.web.app*

---

## 0. Urgent — private files are (or will be) publicly exposed

This comes before any UX talk because it's a real problem, verified live.

`firebase.json` publishes the **entire folder** (`"public": "."`). Two consequences:

1. **Already live:** `.claude/settings.local.json` was included in the last deploy and is publicly downloadable at `the-mustard-man.web.app/.claude/settings.local.json` (verified by fetching it). It contains your Claude tool-permission history — not passwords, but not something to publish. The stale `the-mustard-man.html` (old design) is also live.
2. **Next deploy will make it worse:** everything added to this folder since — team schedule Excel files (with names/holidays), `merge-cruise-economy-memo.md` (work memo), `digest.py`, `seen.json` — will all become public URLs.

**Fix (15 minutes):**
- Create a `public/` subfolder containing only `index.html` and `404.html`.
- Change `firebase.json` to `"public": "public"`.
- Redeploy (`firebase deploy`) — this removes the exposed files from hosting, since Firebase replaces the full file set each deploy.
- Longer term: this repo mixes three unrelated things (blog, daily email digest, team schedules). Move the blog to its own folder/repo.

---

## 1. Making writing easier (the main goal)

### What already works
The editor is better than most homemade ones: two clear steps, autosave, a markdown toolbar, word count, validation. The problem isn't the mechanics — it's that it assumes a writer. It opens on a blank "Write here..." box, and asks for a **TL;DR before you've written anything**.

### 1a. Fix the order — write first, summarize last
Move TL;DR and Key Takeaways from Step 1 to Step 2 (the configure screen). Writing a summary of a post that doesn't exist yet is the hardest possible starting point for a non-writer. After the body exists, both are easy — and both are optional anyway.

### 1b. Kill the blank page with templates
Add a template picker as "Step 0" — four buttons that pre-fill the body with a scaffold of guiding questions:

- **Quick thought** — "What happened? / What did it make you think? / One line to end on." (~150 words, 10 min)
- **Story** — "Set the scene / What went wrong or surprised you / What you took from it."
- **List post** — title pattern "N things about X", 3–5 `##` headings ready to fill.
- **Blank** — current behavior, for when momentum exists.

The scaffold questions live as blockquote placeholders you overwrite. This is the single highest-impact change for someone who doesn't usually write: you never face an empty box, you answer questions.

### 1c. Drafts that survive the browser
Drafts currently live only in `localStorage` — one device, and gone if the browser data is cleared. Since you're already authenticated when writing, save drafts to a `drafts` collection in Firestore instead. That gives you: start on phone, finish on desktop; multiple drafts in progress; a "Drafts (2)" list in the admin panel. This is the second-highest-impact change — half-finished posts are where non-writers give up.

### 1d. Write with Claude, publish in the editor
The workflow that costs nothing to build: dump bullet points, voice notes, or a rough paragraph into a Cowork/Claude chat; get back a draft in your voice with a TL;DR and takeaways included; paste into the editor and hit publish. I can set up a reusable skill for this ("blog-post: interviews you with 3 questions, drafts the post in Mustard Man voice") so every post starts the same easy way. Say the word.

### 1e. Small editor fixes
- **Live preview toggle in Step 1** (side-by-side or a tab) — currently you only see rendered output at Step 2, so markdown feels riskier than it is.
- **Image upload is broken by design** — the code catches failure with "upgrade to Firebase Blaze plan". Either upgrade (Storage needs Blaze), or remove the ⬆ IMG button and keep URL-insert only. A button that always fails erodes trust in the whole editor.
- **Voice input** — a dictation button using the browser's speech API (Chrome/Safari support it) is ~30 lines of code and is the easiest way for a non-writer to get raw material down.
- The date field already exists — good. Consider defaulting mood/tags from the template chosen in 1b so Step 2 becomes "glance and publish".

---

## 2. UI/UX improvements

### What's strong — keep it
The reading experience is genuinely good: Lora serif at 18 px, 62-character measure, generous line height, reading-progress bar, table of contents, prev/next navigation, related posts. The pixel-arcade identity is distinctive and consistent. Don't lose this.

### 2a. Readability of everything that isn't body text
Press Start 2P at **7–9 px** is used for nav links, dates, tags, sidebar, footer, TOC. That's below any comfortable reading size, and on mobile it's squinting territory. Keep Press Start 2P for the big title and section headers only; switch small labels to Pixelify Sans (already loaded) at 12–13 px. Same retro feel, actually legible.

### 2b. Motion and effects
Scanline overlay + CRT flicker animation + always-running starfield canvas: charming for 10 seconds, fatiguing for a 5-minute read, and battery-hungry on phones. Wrap all three in a `prefers-reduced-motion` check, and pause the starfield while reading a post. Cheap fix, real comfort gain.

### 2c. One subscribe ask, not three
The homepage has a hero Substack button, a full-width newsletter banner, **and** a sidebar Substack widget — two of them iframes loading the same embed. Keep the banner (best placement, after the post list), reduce the hero button to a text link, drop the sidebar widget. Three asks read as needy; one reads as confident.

### 2d. Details
- `**bold**` inside a paragraph renders in the pixel font (`.post-body strong`), which yanks the reader out of the serif text mid-sentence. Make strong just bold Lora in yellow.
- Footer says "GAME OVER" — thematically fun, but as the last thing a first-time visitor sees it reads like the blog is dead. "SAVE POINT" or "CONTINUE?" keeps the joke and flips the signal.
- Empty TOC / related sections show a bare "—"; hide them instead.
- Tags exist on every post but there's no way to browse by tag — make the tag chips on the post page clickable (feed them into the existing search).

---

## 3. Findability and sharing (currently near zero)

The site renders everything client-side from Firestore with hash routing (`#post/slug`). Consequences, in order of pain:

1. **Google sees an empty page** — crawlers get "LOADING..." and no post content. The blog is effectively invisible to search.
2. **Shared links look generic** — WhatsApp/Slack/Twitter preview scrapers don't run JavaScript, so every shared post shows the default "questionable condiment habits" description instead of the post title.
3. No RSS, no sitemap.

Pragmatic path (no framework rewrite): add a small publish-time step that writes a static HTML file per post (title, OG tags, body, link back to the app) plus a `sitemap.xml` and RSS feed. This can be a script I write for you that reads Firestore and regenerates the static pages — run it after each publish, or wire it to GitHub Actions like the digest. The interactive site stays exactly as is; crawlers and link previews get real pages.

Also: no analytics at all. A single Plausible/GoatCounter script line answers "does anyone read this?" without cookie banners.

---

## 4. Code hygiene (quick wins)

- **Dead EmailJS code**: config placeholders are unfilled, so `notifySubscribers()` silently does nothing, and the admin "Subscribers" tab manages a list nobody joins (Substack replaced it). Remove ~80 lines and one CDN script — less to maintain, faster load.
- **Firestore rules**: the admin login is fine, but security lives entirely in the Firestore rules (the API key in the HTML is public by design). Worth double-checking the rules allow writes only for your UID — the footer advertises the admin door to everyone.
- Firebase JS is pinned to 10.12.0 — fine, just note it for eventual updates.

---

## Priority order

| # | Action | Effort | Impact |
|---|--------|--------|--------|
| 1 | Fix hosting exposure (public/ subfolder + redeploy) | 15 min | Critical |
| 2 | Editor: templates + move TL;DR/takeaways to Step 2 | Small | Highest for writing |
| 3 | Firestore drafts (cross-device) | Small-medium | High |
| 4 | Claude writing skill (bullets → draft) | Small | High |
| 5 | Font sizes ≥12 px for labels; reduced-motion | Small | Medium-high |
| 6 | One subscribe CTA; remove EmailJS dead code | Small | Medium |
| 7 | Static post pages + RSS + sitemap + analytics | Medium | High long-term |
| 8 | Detail polish (strong font, GAME OVER, tag browsing) | Small | Nice-to-have |

Items 1, 2, 5, 6, 8 are all edits to one file (index.html + firebase.json). I can implement any of them — say which.

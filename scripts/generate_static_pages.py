"""
Generate static, crawlable pages for The Mustard Man.

Why this exists: the blog is a client-side app (posts load from Firestore
after JS runs), so search engines see an empty "LOADING..." page and shared
links show a generic description instead of the post's real title/excerpt.

This script has no dependency on the app itself — it reads posts straight
from Firestore's public REST API (the same "posts" collection the browser
reads, protected by the same Firestore rules) and writes:

  public/post/<slug>/index.html   — one static page per post, with real
                                     title/body/OG tags for crawlers, and a
                                     JS redirect to the interactive app for
                                     real visitors
  public/sitemap.xml              — lists every post + the homepage
  public/rss.xml                  — standard RSS 2.0 feed, newest first

Designed to run the same way scripts/digest.py does: stdlib only, driven by
a GitHub Actions schedule, committing whatever changed.
"""

import html
import json
import re
import shutil
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"
POSTS_DIR = PUBLIC / "post"

PROJECT_ID = "the-mustard-man"
API_KEY = "AIzaSyDlz0JaaZ83vrnT5Ack776aJHYuA3tWT_E"  # same public web key already in index.html
SITE_URL = "https://the-mustard-man.web.app"
SITE_TITLE = "The Mustard Man"
SITE_DESC = "Personal essays on hobbies, habits, and the rabbit holes worth obsessing over."

FIRESTORE_BASE = f"https://firestore.googleapis.com/v1/projects/{PROJECT_ID}/databases/(default)/documents"


# ── Firestore REST → plain dict ──────────────────────────────────────────

def _decode_value(v):
    if "stringValue" in v:
        return v["stringValue"]
    if "timestampValue" in v:
        return v["timestampValue"]
    if "integerValue" in v:
        return int(v["integerValue"])
    if "doubleValue" in v:
        return float(v["doubleValue"])
    if "booleanValue" in v:
        return v["booleanValue"]
    if "nullValue" in v:
        return None
    if "arrayValue" in v:
        return [_decode_value(x) for x in v["arrayValue"].get("values", [])]
    if "mapValue" in v:
        return _decode_fields(v["mapValue"].get("fields", {}))
    return None


def _decode_fields(fields):
    return {k: _decode_value(v) for k, v in fields.items()}


def fetch_posts():
    """Page through the posts collection via the Firestore REST API."""
    posts = []
    page_token = None
    while True:
        url = f"{FIRESTORE_BASE}/posts?key={API_KEY}&pageSize=200"
        if page_token:
            url += f"&pageToken={page_token}"
        try:
            with urllib.request.urlopen(url, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as e:
            raise SystemExit(f"Failed to fetch posts from Firestore: {e}")
        for doc in data.get("documents", []):
            fields = _decode_fields(doc.get("fields", {}))
            fields["_id"] = doc["name"].rsplit("/", 1)[-1]
            posts.append(fields)
        page_token = data.get("nextPageToken")
        if not page_token:
            break
    return posts


# ── Markdown → HTML (mirrors parseMarkdown() in index.html) ─────────────

def slugify(s):
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def _safe_url(url):
    u = (url or "").strip()
    if re.match(r"^(https?://|/|#)", u, re.I):
        return u
    return ""


def markdown_to_html(raw):
    if not raw:
        return ""
    ph_map = []

    def stash(html_snippet):
        ph_map.append(html_snippet)
        return f"\x00PH\x00{len(ph_map) - 1}\x00"

    def stash_img(m):
        alt, url = m.group(1), m.group(2)
        safe = _safe_url(url)
        if not safe:
            return html.escape(alt)
        return stash(f'<img src="{html.escape(safe)}" alt="{html.escape(alt)}" class="post-img"/>')

    def stash_link(m):
        label, url = m.group(1), m.group(2)
        safe = _safe_url(url)
        if not safe:
            return html.escape(label)
        ext = ' target="_blank" rel="noopener noreferrer"' if re.match(r"^https?://", safe, re.I) else ""
        return stash(f'<a href="{html.escape(safe)}"{ext}>{html.escape(label)}</a>')

    text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", stash_img, raw)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", stash_link, text)
    esc = html.escape(text, quote=False)

    def restore(t):
        return re.sub(r"\x00PH\x00(\d+)\x00", lambda m: ph_map[int(m.group(1))], t)

    def inline(t):
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"\*(.+?)\*", r"<em>\1</em>", t)
        t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
        return restore(t)

    out, para, list_type = [], [], None

    def flush_para():
        nonlocal para
        if para:
            out.append(f"<p>{'<br/>'.join(para)}</p>")
            para = []

    def flush_list():
        nonlocal list_type
        if list_type:
            out.append(f"</{list_type}>")
            list_type = None

    lines = esc.split("\n")
    for i, line in enumerate(lines):
        if line.startswith("### "):
            flush_para(); flush_list()
            h = line[4:]
            out.append(f'<h3 id="h-{slugify(h)}">{inline(h)}</h3>')
        elif line.startswith("## "):
            flush_para(); flush_list()
            h = line[3:]
            out.append(f'<h2 id="h-{slugify(h)}">{inline(h)}</h2>')
        elif line.startswith("> "):
            flush_para(); flush_list()
            out.append(f"<blockquote>{inline(line[2:])}</blockquote>")
        elif line.startswith("- "):
            flush_para()
            if list_type and list_type != "ul":
                flush_list()
            if not list_type:
                out.append("<ul>")
                list_type = "ul"
            out.append(f"<li>{inline(line[2:])}</li>")
        elif re.match(r"^\d+\.\s+", line):
            flush_para()
            if list_type and list_type != "ol":
                flush_list()
            if not list_type:
                out.append("<ol>")
                list_type = "ol"
            item_text = re.sub(r"^\d+\.\s+", "", line)
            out.append(f"<li>{inline(item_text)}</li>")
        elif re.match(r"^---+$", line.strip()):
            flush_para(); flush_list()
            out.append("<hr/>")
        elif line.strip() == "":
            flush_para()
            if list_type:
                j = i + 1
                while j < len(lines) and lines[j].strip() == "":
                    j += 1
                nxt = lines[j] if j < len(lines) else ""
                continues = (list_type == "ul" and nxt.startswith("- ")) or (list_type == "ol" and bool(re.match(r"^\d+\.\s+", nxt)))
                if not continues:
                    flush_list()
        else:
            if list_type:
                flush_list()
            para.append(inline(line))

    flush_list(); flush_para()
    return restore("\n".join(out))


def strip_markdown(t):
    """Plain-text excerpt for meta descriptions — mirrors stripMarkdown() in index.html."""
    if not t:
        return ""
    t = re.sub(r"!\[[^\]]*\]\([^)]+\)", "", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)
    t = re.sub(r"\*(.+?)\*", r"\1", t)
    t = re.sub(r"`(.+?)`", r"\1", t)
    t = re.sub(r"^#{1,6}\s+", "", t, flags=re.M)
    t = re.sub(r"^>\s+", "", t, flags=re.M)
    t = re.sub(r"^(?:-|\d+\.)\s+", "", t, flags=re.M)
    t = re.sub(r"---+", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


# ── Page templates ────────────────────────────────────────────────────

POST_PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>{title} — {site_title}</title>
<meta name="description" content="{desc}"/>
<meta property="og:type" content="article"/>
<meta property="og:title" content="{title} — {site_title}"/>
<meta property="og:description" content="{desc}"/>
<meta property="og:url" content="{canonical}"/>
<meta name="twitter:card" content="summary"/>
<meta name="twitter:title" content="{title} — {site_title}"/>
<meta name="twitter:description" content="{desc}"/>
<link rel="canonical" href="{canonical}"/>
<link rel="icon" type="image/png" href="{site_url}/mascot.png"/>
<link rel="alternate" type="application/rss+xml" title="{site_title}" href="{site_url}/rss.xml"/>
<style>
  body{{background:#FAF8F4;color:#1C1917;font-family:Georgia,serif;font-size:19px;line-height:1.8;
       max-width:680px;margin:0 auto;padding:56px 24px}}
  h1{{font-size:36px;line-height:1.2;margin-bottom:8px;letter-spacing:-0.02em}}
  h2{{font-size:25px;margin:2em 0 0.6em}}
  .meta{{color:#78716C;font-family:-apple-system,sans-serif;font-size:14px;margin-bottom:32px}}
  a{{color:#B8820E}}
  .app-link{{display:inline-block;margin-top:40px;padding:10px 18px;background:#B8820E;border-radius:6px;text-decoration:none;color:#FFFFFF;font-family:-apple-system,sans-serif;font-size:14px;font-weight:600}}
  blockquote{{border-left:3px solid #B8820E;padding-left:18px;color:#44403C;font-style:italic;margin:24px 0}}
  img{{max-width:100%;border-radius:8px}}
  code{{background:#F3EFE6;padding:2px 6px;border-radius:4px;font-size:0.85em}}
</style>
<!-- Real visitors get redirected to the interactive app; crawlers and link-preview
     bots (which don't run JS) see this static content instead. -->
<script>location.replace({app_url_js});</script>
</head>
<body>
<article>
  <h1>{title}</h1>
  <div class="meta">{date}</div>
  {body_html}
</article>
<a class="app-link" href="{app_url}">Read on the interactive site →</a>
</body>
</html>
"""

RSS_ITEM_TEMPLATE = """  <item>
    <title>{title}</title>
    <link>{app_url}</link>
    <guid isPermaLink="false">{guid}</guid>
    <pubDate>{pub_date}</pubDate>
    <description>{desc}</description>
  </item>
"""


def rfc822(date_str):
    """Turn a YYYY-MM-DD date into an RFC 822 date string RSS readers expect."""
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        dt = datetime.now(timezone.utc)
    return dt.strftime("%a, %d %b %Y %H:%M:%S +0000")


def build_post_page(post):
    title = post.get("title") or "Untitled"
    slug = post.get("slug") or slugify(title)
    body_html = markdown_to_html(post.get("body", ""))
    desc = html.escape((post.get("tldr") or strip_markdown(post.get("body", "")))[:160])
    app_url = f"{SITE_URL}/#post/{slug}"
    canonical = f"{SITE_URL}/post/{slug}/"
    return slug, POST_PAGE_TEMPLATE.format(
        title=html.escape(title),
        site_title=SITE_TITLE,
        desc=desc,
        canonical=canonical,
        app_url=app_url,
        app_url_js=json.dumps(app_url),
        site_url=SITE_URL,
        date=html.escape(post.get("date") or ""),
        body_html=body_html,
    )


def build_sitemap(posts):
    urls = [f"  <url><loc>{SITE_URL}/</loc></url>"]
    for post in posts:
        slug = post.get("slug") or slugify(post.get("title", ""))
        urls.append(f"  <url><loc>{SITE_URL}/post/{slug}/</loc></url>")
    body = "\n".join(urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{body}\n</urlset>\n'


def build_rss(posts):
    sorted_posts = sorted(posts, key=lambda p: p.get("date") or "", reverse=True)[:50]
    items = []
    for post in sorted_posts:
        slug = post.get("slug") or slugify(post.get("title", ""))
        title = html.escape(post.get("title") or "Untitled")
        desc = html.escape((post.get("tldr") or strip_markdown(post.get("body", "")))[:300])
        items.append(RSS_ITEM_TEMPLATE.format(
            title=title,
            app_url=f"{SITE_URL}/#post/{slug}",
            guid=post.get("_id", slug),
            pub_date=rfc822(post.get("date")),
            desc=desc,
        ))
    items_xml = "".join(items)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
<channel>
  <title>{SITE_TITLE}</title>
  <link>{SITE_URL}/</link>
  <description>{SITE_DESC}</description>
{items_xml}</channel>
</rss>
"""


def main():
    posts = fetch_posts()
    if not posts:
        print("No posts found — nothing to generate (leaving existing files untouched).")
        return

    POSTS_DIR.mkdir(parents=True, exist_ok=True)

    current_slugs = set()
    for post in posts:
        slug, page_html = build_post_page(post)
        current_slugs.add(slug)
        post_dir = POSTS_DIR / slug
        post_dir.mkdir(parents=True, exist_ok=True)
        (post_dir / "index.html").write_text(page_html, encoding="utf-8")

    # remove static pages for posts that no longer exist (deleted/renamed)
    if POSTS_DIR.exists():
        for existing in POSTS_DIR.iterdir():
            if existing.is_dir() and existing.name not in current_slugs:
                shutil.rmtree(existing)

    (PUBLIC / "sitemap.xml").write_text(build_sitemap(posts), encoding="utf-8")
    (PUBLIC / "rss.xml").write_text(build_rss(posts), encoding="utf-8")
    (PUBLIC / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n", encoding="utf-8"
    )

    print(f"Generated {len(posts)} static post page(s), sitemap.xml, rss.xml, and robots.txt.")


if __name__ == "__main__":
    main()

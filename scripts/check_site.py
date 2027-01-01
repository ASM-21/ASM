"""Check the site for broken internal links, missing alt text and sitemap gaps.

Runs in CI on every pull request and push. Standard library only.

    python3 scripts/check_site.py

Checks:
  1. Every local href/src in every page points to a file that exists, and every
     #anchor points to an id or name on the target page.
  2. Every <img> has an alt attribute.
  3. Every local url(...) in assets/css/*.css points to a file that exists.
  4. Every public page (not a _template) is listed in sitemap.xml, and every
     sitemap entry points to a page that exists.
  5. The scheduled-post filter (scripts/hide_future_posts.py) leaves no broken
     links behind on any publish date: for today and for each post's date, it
     runs the filter on a temporary copy and repeats check 1. This catches a
     published page that links to a post that is not out yet.
  6. Every blog page uses the shared blog layout (links assets/css/blog.css
     and has no old per-page blog <style> block). Fix with
     python3 scripts/blog_layout.py.

Exits 1 and lists the problems if any check fails.
"""
import datetime
import html.parser
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://asm-21.github.io/ASM/"
EXTERNAL = re.compile(r"^(https?:|mailto:|tel:|data:|javascript:|//)", re.I)
SKIP_DIRS = {".git", "_site", "node_modules"}


class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.ids = set()
        self.imgs_without_alt = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for key in ("id", "name"):
            if a.get(key):
                self.ids.add(a[key])
        for key in ("href", "src"):
            if a.get(key):
                self.links.append(a[key])
        if tag == "img" and "alt" not in a:
            self.imgs_without_alt.append(a.get("src", "?"))


def html_files(root):
    for f in sorted(root.rglob("*.html")):
        if not SKIP_DIRS.intersection(f.relative_to(root).parts):
            yield f


def parse_pages(root):
    pages = {}
    for f in html_files(root):
        p = Page()
        p.feed(f.read_text(encoding="utf-8", errors="replace"))
        pages[f.resolve()] = p
    return pages


def resolve(root, page, path):
    if path == "":
        return page
    if path.startswith("/ASM/"):
        target = root / path[len("/ASM/"):]
    elif path.startswith("/"):
        target = root / path.lstrip("/")
    else:
        target = page.parent / path
    target = target.resolve()
    if target.is_dir():
        target = target / "index.html"
    return target


def broken_links(root):
    root = root.resolve()
    pages = parse_pages(root)
    problems = []
    for f, p in pages.items():
        rel = f.relative_to(root)
        for link in p.links:
            if EXTERNAL.match(link):
                continue
            u = urllib.parse.urlsplit(link)
            target = resolve(root, f, urllib.parse.unquote(u.path))
            if not target.exists():
                problems.append(f"{rel}: link to missing file {link}")
            elif u.fragment and target in pages and u.fragment not in pages[target].ids:
                problems.append(f"{rel}: link to missing anchor {link}")
    return problems, pages


def missing_alt(root, pages):
    root = root.resolve()
    return [
        f"{f.relative_to(root)}: <img src={src}> has no alt attribute"
        for f, p in pages.items()
        for src in p.imgs_without_alt
    ]


def css_assets(root):
    problems = []
    for css in sorted((root / "assets" / "css").glob("*.css")):
        text = css.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", text):
            ref = m.group(1).strip()
            if EXTERNAL.match(ref):
                continue
            path = re.split(r"[?#]", ref, maxsplit=1)[0]
            if path and not (css.parent / path).exists():
                problems.append(f"{css.relative_to(root)}: url({ref}) points to a missing file")
    return problems


def sitemap_gaps(root):
    text = (root / "sitemap.xml").read_text(encoding="utf-8")
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text)
    problems = []
    listed = set()
    for loc in locs:
        if not loc.startswith(SITE):
            problems.append(f"sitemap.xml: {loc} is not under {SITE}")
            continue
        rel = loc[len(SITE):]
        target = root / rel
        if rel == "" or rel.endswith("/"):
            target = target / "index.html"
        if not target.exists():
            problems.append(f"sitemap.xml: {loc} points to a missing page")
        listed.add(target.resolve())
    for f in html_files(root):
        if f.name.startswith("_"):
            continue
        if f.resolve() not in listed:
            problems.append(f"sitemap.xml: {f.relative_to(root).as_posix()} is not listed")
    return problems


def post_dates(root):
    dates = set()
    for f in (root / "blog").glob("post-*.html"):
        m = re.match(r"post-(\d{4}-\d{2}-\d{2})-", f.name)
        if m:
            dates.add(datetime.date.fromisoformat(m.group(1)))
    return sorted(dates)


def scheduled_builds(root):
    # Same clock as hide_future_posts.py, so today's live build is one of those checked.
    today = datetime.datetime.now(ZoneInfo("America/New_York")).date()
    days = sorted({today, *[d for d in post_dates(root) if d >= today]})
    problems = []
    for day in days:
        with tempfile.TemporaryDirectory() as tmp:
            copy = pathlib.Path(tmp) / "site"
            shutil.copytree(root, copy, ignore=shutil.ignore_patterns(*SKIP_DIRS))
            result = subprocess.run(
                [sys.executable, str(copy / "scripts" / "hide_future_posts.py"), day.isoformat()],
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                problems.append(f"build for {day}: hide_future_posts.py failed: {result.stderr.strip()}")
                continue
            links, _ = broken_links(copy)
            problems += [f"build for {day}: {p}" for p in links]
    return problems, len(days)


def blog_layout(root):
    problems = []
    blog = root / "blog"
    for f in sorted([blog / "index.html", blog / "_template.html", *blog.glob("post-*.html")]):
        if not f.exists():
            continue
        t = f.read_text(encoding="utf-8")
        name = f.relative_to(root).as_posix()
        if 'href="../assets/css/blog.css"' not in t:
            problems.append(f"{name}: does not link assets/css/blog.css (run scripts/blog_layout.py)")
        if re.search(r"<style>(?:(?!</style>).)*?\.(?:post-container|blog-post-card|blog-list)\b", t, re.S):
            problems.append(f"{name}: still has an old blog <style> block (run scripts/blog_layout.py)")
    return problems


def main():
    links, pages = broken_links(ROOT)
    alts = missing_alt(ROOT, pages)
    css = css_assets(ROOT)
    sitemap = sitemap_gaps(ROOT)
    builds, n_builds = scheduled_builds(ROOT)
    layout = blog_layout(ROOT)
    problems = links + alts + css + sitemap + builds + layout
    for p in problems:
        print(p)
    print(
        f"{len(pages)} pages, {n_builds} scheduled builds checked: "
        f"{len(links)} broken links, {len(alts)} images without alt, "
        f"{len(css)} missing CSS assets, {len(sitemap)} sitemap gaps, "
        f"{len(builds)} broken links in scheduled builds, "
        f"{len(layout)} blog pages off the shared layout"
    )
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

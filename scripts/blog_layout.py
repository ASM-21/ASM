"""Apply the shared blog layout to blog pages.

Safe to run again; it changes only page chrome, never a post's words.
For blog/index.html, blog/_template.html and each blog/post-*.html it:

  * replaces the page's old inline <style> block with a link to
    assets/css/blog.css (the one stylesheet for the blog),
  * lets readers pinch-zoom on phones (drops user-scalable=no),
  * writes a reading time ("5 min read", 230 words a minute, body text
    only) into each post's date line and into that post's card on
    blog/index.html.

    python3 scripts/blog_layout.py            # the repo's blog/ folder
    python3 scripts/blog_layout.py FILE...    # only these post files
                                              # (e.g. drafts kept elsewhere)
"""
import html
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BLOG = ROOT / "blog"
WPM = 230
LINK = '<link rel="stylesheet" href="../assets/css/blog.css" />'


def read(p):
    return p.read_bytes().decode("utf-8")


def write(p, text):
    p.write_bytes(text.encode("utf-8"))


def newline(text):
    return "\r\n" if "\r\n" in text else "\n"


def body_words(text):
    m = re.search(r'<div class="post-body">(.*?)(<hr class="post-divider"|<a href="index.html" class="back-button")', text, re.S)
    if not m:
        return 0
    words = html.unescape(re.sub(r"<[^>]+>", " ", m.group(1))).split()
    return len(words)


def minutes(text):
    n = body_words(text)
    return max(1, math.ceil(n / WPM)) if n else 0


def use_shared_css(text):
    nl = newline(text)
    # Drop the old per-page blog style block (the one that styles post or card classes).
    text = re.sub(
        r"[ \t]*<style>(?:(?!</style>).)*?\.(?:post-container|blog-post-card|blog-list)\b.*?</style>[ \t]*\r?\n",
        "",
        text,
        count=1,
        flags=re.S,
    )
    if LINK not in text:
        main_css = re.search(r'([ \t]*)<link rel="stylesheet" href="\.\./assets/css/main\.css" />\r?\n', text)
        if main_css:
            text = text[: main_css.end()] + main_css.group(1) + LINK + nl + text[main_css.end():]
    text = text.replace(", user-scalable=no", "")
    return text


def set_post_read_time(text):
    mins = minutes(text)
    if not mins:
        return text
    span = f'<span class="read-time">{mins} min read</span>'
    meta = re.search(r'<p class="post-meta">(.*?)</p>', text, re.S)
    if not meta:
        return text
    inner = meta.group(1)
    if 'class="read-time"' in inner:
        inner = re.sub(r'<span class="read-time">[^<]*</span>', span, inner)
    else:
        # After the date, before the first tag (or at the end).
        tag = re.search(r'\r?\n?([ \t]*)<span class="tag">', inner)
        if tag:
            indent = tag.group(1)
            nl = newline(text)
            inner = inner[: tag.start()] + nl + indent + span + inner[tag.start():]
        else:
            inner = inner.rstrip() + " " + span
    return text[: meta.start(1)] + inner + text[meta.end(1):]


def set_index_read_times(text, post_dir):
    def card(m):
        block = m.group(0)
        href = re.search(r'<a href="(post-[^"]+\.html)"', block)
        if not href:
            return block
        post = post_dir / href.group(1)
        if not post.exists():
            return block
        mins = minutes(read(post))
        if not mins:
            return block
        span = f'<span class="read-time">{mins} min read</span>'
        if 'class="read-time"' in block:
            return re.sub(r'<span class="read-time">[^<]*</span>', span, block)
        return re.sub(r'(<p class="post-meta">.*?)(</p>)', lambda mm: mm.group(1) + " " + span + mm.group(2), block, count=1, flags=re.S)

    return re.sub(r'<div class="blog-post-card">.*?</div>', card, text, flags=re.S)


def do_post(p):
    t = read(p)
    new = set_post_read_time(use_shared_css(t))
    if new != t:
        write(p, new)
        return True
    return False


def main():
    changed = []
    if len(sys.argv) > 1:
        for name in sys.argv[1:]:
            p = pathlib.Path(name)
            if do_post(p):
                changed.append(str(p))
    else:
        for p in sorted(BLOG.glob("post-*.html")):
            if do_post(p):
                changed.append(p.name)
        tpl = BLOG / "_template.html"
        if tpl.exists():
            t = read(tpl)
            new = use_shared_css(t)
            if new != t:
                write(tpl, new)
                changed.append(tpl.name)
        idx = BLOG / "index.html"
        t = read(idx)
        new = set_index_read_times(use_shared_css(t), BLOG)
        if new != t:
            write(idx, new)
            changed.append(idx.name)
    print(f"{len(changed)} file(s) updated")
    for c in changed:
        print("  " + c)


if __name__ == "__main__":
    main()

"""Hide blog posts dated after today (US Eastern) from a site build.

Runs in the Pages workflow before Jekyll, on the checkout only; nothing is
committed. A post's date comes from its file name, blog/post-YYYY-MM-DD-slug.html.
For each post dated after today it deletes the file and removes its card from
blog/index.html, its card from the home page and its sitemap entry. The home
page then keeps the newest three remaining cards.

    python3 scripts/hide_future_posts.py            # today in America/New_York
    python3 scripts/hide_future_posts.py 2027-01-05 # pretend it is that day
"""
import datetime
import pathlib
import re
import sys
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOME_CARDS = 3


def today():
    if len(sys.argv) > 1:
        return datetime.date.fromisoformat(sys.argv[1])
    return datetime.datetime.now(ZoneInfo("America/New_York")).date()


def read(p):
    return p.read_bytes().decode("utf-8")


def write(p, text):
    p.write_bytes(text.encode("utf-8"))


def main():
    now = today()
    future = []
    for f in sorted((ROOT / "blog").glob("post-*.html")):
        m = re.match(r"post-(\d{4}-\d{2}-\d{2})-", f.name)
        if m and datetime.date.fromisoformat(m.group(1)) > now:
            future.append(f.name)
    hidden = set(future)

    def is_hidden(block):
        return any(name in block for name in hidden)

    # Blog index: each card sits between BEGIN/END POST CARD comments.
    p = ROOT / "blog" / "index.html"
    t = read(p)
    card = re.compile(
        r"[ \t]*<!-- =+ BEGIN POST CARD =+ -->.*?<!-- =+ END POST CARD =+ -->[ \t]*\r?\n(?:[ \t]*\r?\n)?",
        re.S,
    )
    t = card.sub(lambda m: "" if is_hidden(m.group(0)) else m.group(0), t)
    write(p, t)

    # Home page: drop hidden cards, then keep the newest three.
    p = ROOT / "index.html"
    t = read(p)
    start = t.index('<div class="blog-posts">')
    start = t.index("\n", start) + 1
    end = t.index("<p style=\"margin-top: 1.5em;\"><a href=\"blog/index.html\"", start)
    end = t.rindex("</div>", start, end)
    end = t.rindex("\n", start, end) + 1
    cards = re.findall(r'[ \t]*<div class="blog-post-card">.*?\n[ \t]*</div>\r?\n', t[start:end], re.S)
    keep = [c for c in cards if not is_hidden(c)][:HOME_CARDS]
    t = t[:start] + "".join(keep) + t[end:]
    write(p, t)

    # Sitemap.
    p = ROOT / "sitemap.xml"
    t = read(p)
    t = re.sub(
        r"[ \t]*<url>\s*<loc>[^<]*</loc>.*?</url>\r?\n",
        lambda m: "" if is_hidden(m.group(0)) else m.group(0),
        t,
        flags=re.S,
    )
    write(p, t)

    for name in future:
        (ROOT / "blog" / name).unlink()
    print(f"{now}: hid {len(future)} future post(s): {', '.join(future) or 'none'}")


if __name__ == "__main__":
    main()

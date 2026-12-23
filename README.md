# ASM: Andrew Morrissey's engineering portfolio

The source for [asm-21.github.io/ASM](https://asm-21.github.io/ASM/): project write-ups, a blog, and small browser-based engineering calculators. It is plain HTML, CSS and JavaScript, published by GitHub Pages on every push to `main`.

The research repos themselves live on the [GitHub profile](https://github.com/ASM-21), under the banner **Rules of thumb, tested.**

## What's here

| Path | What it is |
|---|---|
| `index.html` | Home page: intro, research and publications, projects grouped by kind, tools, blog, about, contact |
| `*.html` (root) | One page per project, such as `thesis-carbon-aware-manufacturing.html` |
| `blog/` | Posts, plus `_template.html` for new ones |
| `tools/` | Calculators (beam deflection, Reynolds number, unit converter and others), plus `_template.html` |
| `images/`, `assets/` | Figures, photos and the site's CSS, JS and fonts |
| `scripts/build_thesis_figures.py` | Rebuilds the two thesis-page SVGs from the public data in [Oil-Pump-and-WattTime-Sustainability-Scripts](https://github.com/ASM-21/Oil-Pump-and-WattTime-Sustainability-Scripts) |
| `scripts/hide_future_posts.py` | Runs before each deploy and hides blog posts dated after today (US Eastern), so scheduled posts appear on their date |
| `scripts/check_site.py` | Site checks run on every pull request: internal links and anchors, image alt text, CSS assets, sitemap coverage, and no broken links on any scheduled publish date |

## Preview locally

```bash
python3 -m http.server 8000
```

Then open http://localhost:8000.

## Add a page

- **Blog post:** copy `blog/_template.html` to `blog/post-YYYY-MM-DD-slug.html`, follow the STEP comments, and link it from `blog/index.html` (and from the home page's blog section to feature it).
- **Calculator:** copy `tools/_template.html`, follow its comments, and link it from the home page.
- Add new pages to `sitemap.xml`.
- Run `python3 scripts/check_site.py` before pushing. It fails if a link is broken, an image has no alt text or a page is missing from the sitemap.

## Credits and license

The layout is the Prologue template by [HTML5 UP](https://html5up.net), used under the Creative Commons Attribution 3.0 license (see `README.txt` and `LICENSE.txt`). Written content and figures are Andrew Morrissey's.

This is independent personal work, done on my own time. It is not connected to my employer and uses no employer data, information or resources.

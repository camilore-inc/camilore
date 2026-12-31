#!/usr/bin/env python3
"""Build camilore.com's French, English and Spanish pages as real, separate URLs.

Each page exists once per language, with its text already in the HTML:

    /                    /en/                    /es/
    /privacy.html        /en/privacy.html        /es/privacy.html
    /blog/               /en/blog/               /es/blog/
    /blog/<slug>.html    /en/blog/<slug>.html    /es/blog/<slug>.html

Search engines index every language (one URL per language, linked with
hreflang), and nothing depends on JavaScript. The French pages at the root are
also the templates: elements carry data-i18n / data-i18n-aria keys, and the text
for each language lives in scripts/content/<page>.json. Edit the JSON (or the
markup of the root page), then run:

    python3 scripts/build_pages.py

The blog is built from scripts/content/blog.json into the privacy page's
layout (header, footer and styles), one page per post plus an index. A post
with "draft": true is not built, and a page left from a removed or drafted post
is deleted.

It rewrites every page, sitemap.xml and the duplicate-page redirects, then
checks the result. Standard library only.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://camilore.com"
LANGS = ("fr", "en", "es")
LOCALES = {"fr": "fr_CA", "en": "en_CA", "es": "es_ES"}
PAGES = {"home": "index.html", "privacy": "privacy.html"}
ORG_ID = f"{BASE}/#organization"
JMD = "https://jaxmaxdelta.com"
APP_STORE = "https://apps.apple.com/app/id6770316527"
# Apple's own badge artwork, unaltered and once per page, at least 40 px high.
# https://developer.apple.com/app-store/marketing/guidelines/
BADGE_ALT = {"fr": "Télécharger dans l’App Store", "en": "Download on the App Store", "es": "Consíguelo en el App Store"}


def blog() -> dict:
    return json.loads((ROOT / "scripts" / "content" / "blog.json").read_text(encoding="utf-8"))


def posts() -> list[dict]:
    """Published posts, newest first."""
    return sorted((p for p in blog()["posts"] if not p.get("draft")), key=lambda p: p["date"], reverse=True)


def all_pages() -> list[str]:
    """Every built page: the template pages, the blog index and one 'post:<slug>' per post."""
    return [*PAGES, "blog", *(f"post:{p['slug']}" for p in posts())]


def path_of(page: str, lang: str) -> str:
    """Public path of a page in a language ('/', '/en/privacy.html', '/blog/x.html', ...)."""
    prefix = "/" if lang == "fr" else f"/{lang}/"
    if page == "home":
        return prefix
    if page == "blog":
        return f"{prefix}blog/"
    if page.startswith("post:"):
        return f"{prefix}blog/{page[5:]}.html"
    return f"{prefix}{PAGES[page]}"


def file_of(page: str, lang: str) -> Path:
    folder = ROOT if lang == "fr" else ROOT / lang
    if page == "blog":
        return folder / "blog" / "index.html"
    if page.startswith("post:"):
        return folder / "blog" / f"{page[5:]}.html"
    return folder / PAGES[page]


def attr(value: str) -> str:
    return html.escape(value, quote=True)


def head(page: str, lang: str, meta: dict) -> str:
    url = BASE + path_of(page, lang)
    title, desc = attr(meta["title"]), attr(meta["description"])
    lines = [
        f"<title>{title}</title>",
        f'<meta name="description" content="{desc}" />',
        f'<link rel="canonical" href="{url}" />',
        *(f'<link rel="alternate" hreflang="{code}" href="{BASE}{path_of(page, code)}" />' for code in LANGS),
        f'<link rel="alternate" hreflang="x-default" href="{BASE}{path_of(page, "fr")}" />',
        f'<meta property="og:type" content="{"article" if page.startswith("post:") else "website"}" />',
        '<meta property="og:site_name" content="Camilore Inc." />',
        f'<meta property="og:locale" content="{LOCALES[lang]}" />',
        *(f'<meta property="og:locale:alternate" content="{LOCALES[code]}" />' for code in LANGS if code != lang),
        f'<meta property="og:url" content="{url}" />',
        f'<meta property="og:title" content="{title}" />',
        f'<meta property="og:description" content="{desc}" />',
        f'<meta property="og:image" content="{BASE}/assets/images/brand/camilore-og-1200x630.png" />',
        '<meta property="og:image:width" content="1200" />',
        '<meta property="og:image:height" content="630" />',
        '<meta property="og:image:alt" content="Camilore Inc." />',
        '<meta name="twitter:card" content="summary_large_image" />',
    ]
    if page == "home":
        lines.append(f'<script type="application/ld+json">{json.dumps(organization(lang, meta), ensure_ascii=False)}</script>')
    if "posting" in meta:
        lines.append(f'<script type="application/ld+json">{json.dumps(meta["posting"], ensure_ascii=False)}</script>')
    return "<!-- seo:start -->\n  " + "\n  ".join(lines) + "\n  <!-- seo:end -->"


def organization(lang: str, meta: dict) -> dict:
    """Schema.org Organization; the same @id is the publisher on jaxmaxdelta.com."""
    return {
        "@context": "https://schema.org",
        "@type": "Organization",
        "@id": ORG_ID,
        "name": "Camilore",
        "legalName": "Camilore Inc.",
        "url": f"{BASE}/",
        "logo": f"{BASE}/apple-touch-icon.png",
        "description": meta["description"],
        "email": "contact@camilore.com",
        "address": {"@type": "PostalAddress", "addressRegion": "QC", "addressCountry": "CA"},
        "contactPoint": [
            {"@type": "ContactPoint", "contactType": "customer support", "email": "contact@camilore.com",
             "availableLanguage": ["French", "English", "Spanish"]},
        ],
        "brand": {"@type": "Brand", "name": "Jax Max Delta", "url": f"{JMD}/{lang}/"},
        "inLanguage": lang,
    }


PREFS = """<!-- prefs:start -->
  <script>
    // Remember the language a visitor picks. Only an explicit earlier choice
    // moves a visitor off the French root; there is no browser-language
    // redirect, so every language URL serves exactly the language it promises.
    (function () {
      var links = document.querySelectorAll('[data-lang-link]');
      links.forEach(function (a) { a.addEventListener('click', function () {
        try { localStorage.setItem('camilore-lang', a.getAttribute('data-lang-link')); } catch (e) {}
      }); });
      var here = document.documentElement.lang, saved = '';
      try { saved = localStorage.getItem('camilore-lang') || ''; } catch (e) {}
      if (here === 'fr' && (saved === 'en' || saved === 'es') && !/[?&]lang=fr\\b/.test(location.search)) {
        var target = document.querySelector('[data-lang-link="' + saved + '"]');
        if (target) location.replace(target.getAttribute('href') + location.hash);
      }
    })();
  </script>
  <!-- prefs:end -->"""


def render(template: str, page: str, lang: str, content: dict) -> str:
    text, aria, meta = content["text"], content["aria"], content["meta"]
    out = re.sub(r'<html lang="\w+"', f'<html lang="{lang}"', template, count=1)
    out = re.sub(r"<!-- seo:start -->[\s\S]*?<!-- seo:end -->", lambda _: head(page, lang, meta), out, count=1)
    out = re.sub(r"<!-- prefs:start -->[\s\S]*?<!-- prefs:end -->", lambda _: PREFS, out, count=1)

    def fill(match: re.Match) -> str:
        tag, before, key, after = match.groups()
        if key not in text:
            raise SystemExit(f"{page}/{lang}: no text for data-i18n={key!r}")
        return f'<{tag}{before}data-i18n="{key}"{after}>{text[key]}</{tag}>'

    out = re.sub(r'<(\w+)([^>]*?)data-i18n="(\w+)"([^>]*)>[\s\S]*?</\1>', fill, out)

    def label(match: re.Match) -> str:
        key = match.group(1)
        if key not in aria:
            raise SystemExit(f"{page}/{lang}: no label for data-i18n-aria={key!r}")
        return f'data-i18n-aria="{key}" aria-label="{attr(aria[key])}"'

    out = re.sub(r'data-i18n-aria="(\w+)"(?: aria-label="[^"]*")?', label, out)
    out = re.sub(r'data-href="(\w+)" href="[^"]*"', lambda m: f'data-href="{m[1]}" href="{path_of(m[1], lang)}"', out)
    out = re.sub(r'href="[^"]*" data-jmd-path=""', f'href="{JMD}/{lang}/" data-jmd-path=""', out)

    badge = (f'<a class="store-badge" href="{APP_STORE}"><img src="/assets/images/brand/app-store-badge-{lang}.svg"'
             f' height="48" alt="{BADGE_ALT[lang]}" /></a>')
    out = re.sub(r'<a class="store-badge"[^>]*>[\s\S]*?</a>', lambda _: badge, out)

    def switch(match: re.Match) -> str:
        code = match.group(1)
        # The French link says ?lang=fr so it wins over a saved English/Spanish choice.
        href = path_of(page, code) + ("?lang=fr" if code == "fr" else "")
        current = ' aria-current="page"' if code == lang else ""
        cls = "lang-btn active" if code == lang else "lang-btn"
        return f'<a class="{cls}" data-lang-link="{code}" hreflang="{code}" lang="{code}" href="{href}"{current}>'

    return re.sub(r'<a class="lang-btn[^"]*" data-lang-link="(\w+)"[^>]*>', switch, out)


def long_date(iso: str, common: dict) -> str:
    y, m, d = (int(part) for part in iso.split("-"))
    day = "1er" if d == 1 and common["dateFormat"].startswith("{d} {month}") else str(d)
    return common["dateFormat"].format(d=day, month=common["months"][m - 1], y=y)


def blog_main(page: str, lang: str) -> str:
    """The <main> of the blog index or of one post, in one language."""
    common = blog()["common"][lang]
    index_href = path_of("blog", lang)
    if page == "blog":
        items = "".join(
            f'<article class="post-item"><p class="post-date"><time datetime="{p["date"]}">{long_date(p["date"], common)}</time></p>'
            f'<h2><a href="{path_of("post:" + p["slug"], lang)}">{p[lang]["title"]}</a></h2>'
            f'<p>{p[lang]["summary"]}</p>'
            f'<p><a class="text-link" href="{path_of("post:" + p["slug"], lang)}">{common["readPost"]} →</a></p></article>'
            for p in posts()
        )
        return (
            '<main class="wrap">\n    <section class="hero">'
            f'<div class="eyebrow"><span class="eyebrow-dot" aria-hidden="true"></span><span>{common["indexEyebrow"]}</span></div>'
            f'<h1>{common["indexTitle"]}</h1><p class="intro">{common["indexIntro"]}</p></section>\n'
            f'    <section class="panel">{items}</section>\n  </main>'
        )
    post = next(p for p in posts() if p["slug"] == page[5:])
    text = post[lang]
    sections = "".join(
        (f"<h2>{heading}</h2>" if heading else "") + "".join(f"<p>{para}</p>" for para in paras)
        for heading, paras in text["body"]
    )
    return (
        '<main class="wrap">\n    <section class="hero">'
        f'<div class="eyebrow"><span class="eyebrow-dot" aria-hidden="true"></span><a href="{index_href}">{common["indexEyebrow"]}</a></div>'
        f'<h1>{text["title"]}</h1><p class="intro">{text["summary"]}</p></section>\n'
        f'    <article class="panel post-body"><p class="post-date">{common["published"]} <time datetime="{post["date"]}">{long_date(post["date"], common)}</time> · {common["byline"]}</p>'
        f'{sections}<p><a class="text-link" href="{index_href}">{common["backToBlog"]}</a></p></article>\n  </main>'
    )


def blog_meta(page: str, lang: str) -> dict:
    common = blog()["common"][lang]
    if page == "blog":
        return {"title": common["indexMetaTitle"], "description": common["indexMetaDescription"]}
    post = next(p for p in posts() if p["slug"] == page[5:])
    text = post[lang]
    return {
        "title": f"{text['title']} — Camilore Inc.",
        "description": text["description"],
        "posting": {
            "@context": "https://schema.org",
            "@type": "BlogPosting",
            "headline": text["title"],
            "description": text["description"],
            "datePublished": post["date"],
            "inLanguage": lang,
            "mainEntityOfPage": BASE + path_of(page, lang),
            "author": {"@type": "Person", "name": common["author"]},
            "publisher": {"@id": ORG_ID, "@type": "Organization", "name": "Camilore Inc."},
        },
    }


def render_blog(template: str, page: str, lang: str, privacy: dict) -> str:
    """A blog page in the privacy page's layout: its header, footer and styles."""
    common = blog()["common"][lang]
    keys = ("navHome", "navPrivacy", "navBlog", "footerCopy", "footerHome", "appleCredit")
    shell = re.sub(r'<main class="wrap">[\s\S]*?</main>', lambda _: blog_main(page, lang), template, count=1)
    content = {"text": {key: common[key] for key in keys}, "aria": privacy[lang]["aria"], "meta": blog_meta(page, lang)}
    return render(shell, page, lang, content)


REDIRECT = """<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Camilore Inc.</title>
  <meta name="robots" content="noindex, follow" />
  <meta http-equiv="refresh" content="0; url={target}" />
  <link rel="canonical" href="{BASE}{target}" />
  <script>window.location.replace('{target}' + window.location.hash);</script>
</head>
<body>
  <p><a href="{target}">Camilore Inc.</a></p>
</body>
</html>
"""


def sitemap() -> str:
    urls = []
    for page in all_pages():
        alts = "\n".join(
            f'    <xhtml:link rel="alternate" hreflang="{code}" href="{BASE}{path_of(page, code)}"/>' for code in LANGS
        ) + f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{BASE}{path_of(page, "fr")}"/>'
        urls += [f"  <url>\n    <loc>{BASE}{path_of(page, lang)}</loc>\n{alts}\n  </url>" for lang in LANGS]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )


def check() -> None:
    problems = []
    for page in all_pages():
        for lang in LANGS:
            source = file_of(page, lang).read_text(encoding="utf-8")
            label = file_of(page, lang).relative_to(ROOT)
            if f'<html lang="{lang}"' not in source:
                problems.append(f"{label}: wrong html lang")
            if len(re.findall(r"<h1\b", source)) != 1:
                problems.append(f"{label}: needs exactly one <h1>")
            if f'<link rel="canonical" href="{BASE}{path_of(page, lang)}" />' not in source:
                problems.append(f"{label}: wrong canonical")
            if re.search(r'aria-label="[^"]*"', source) is None or "_light" in source or "<button" in source:
                problems.append(f"{label}: labels, duplicate links or JS-only language buttons remain")
            if source.count('class="store-badge"') > 1:
                problems.append(f"{label}: Apple allows one App Store badge per page")
            for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', source):
                json.loads(block)
            for target in re.findall(r'(?:href|src)="(/[^"#?]*)', source):
                local = ROOT / target.lstrip("/")
                if not (local.is_file() or (local / "index.html").is_file()):
                    problems.append(f"{label}: missing local target {target}")
    if problems:
        raise SystemExit("Build check failed:\n- " + "\n- ".join(problems))


def main() -> None:
    for page, name in PAGES.items():
        template = (ROOT / name).read_text(encoding="utf-8")
        content = json.loads((ROOT / "scripts" / "content" / f"{page}.json").read_text(encoding="utf-8"))
        for lang in LANGS:
            target = file_of(page, lang)
            target.parent.mkdir(exist_ok=True)
            target.write_text(render(template, page, lang, content[lang]), encoding="utf-8")
    template = (ROOT / PAGES["privacy"]).read_text(encoding="utf-8")
    privacy = json.loads((ROOT / "scripts" / "content" / "privacy.json").read_text(encoding="utf-8"))
    built = set()
    for page in ("blog", *(f"post:{p['slug']}" for p in posts())):
        for lang in LANGS:
            target = file_of(page, lang)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(render_blog(template, page, lang, privacy), encoding="utf-8")
            built.add(target)
    # A post that was removed or turned back into a draft must not stay online.
    for lang in LANGS:
        folder = file_of("blog", lang).parent
        for stale in sorted(set(folder.glob("*.html")) - built):
            stale.unlink()
    # The old *_light.html copies duplicated the pages; they now point to them.
    for old, page in (("index_light.html", "home"), ("privacy_light.html", "privacy")):
        target = path_of(page, "fr")
        (ROOT / old).write_text(REDIRECT.format(target=target, BASE=BASE), encoding="utf-8")
    (ROOT / "sitemap.xml").write_text(sitemap(), encoding="utf-8")
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n", encoding="utf-8")
    check()
    print(f"Built {len(all_pages()) * len(LANGS)} pages, sitemap.xml, robots.txt and 2 redirects; checks passed.")


if __name__ == "__main__":
    main()

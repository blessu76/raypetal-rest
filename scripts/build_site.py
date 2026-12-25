#!/usr/bin/env python3
"""Build the checked-in GitHub Pages artifact or check it for drift."""

import argparse
import hashlib
import json
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"
sys.path.insert(0, str(ROOT / "vendor"))
sys.path.insert(0, str(ROOT / "scripts"))

from ipe_web_kit import journal, langswitch, languages, redirects, seo, ui  # noqa: E402
from ipe_web_kit.seo import esc  # noqa: E402
from ipe_web_kit.version import AppVersion  # noqa: E402

import journal_md  # noqa: E402

DOMAIN = (ROOT / "CNAME").read_text(encoding="utf-8").strip()
BASE = "https://" + DOMAIN
COMPANY_LEGAL = "https://ipe.rest/{lang}/legal/{doc}/"


def company_legal(lang, doc):
    """The company-wide legal page for `doc` (privacy|terms) in `lang`.
    Korean lives under /ko/, every other language under /en/. A page's own document
    links to its own kind, and the paired document links to the other kind."""
    return COMPANY_LEGAL.format(lang="ko" if lang == "ko" else "en", doc=doc)
CONTACT = "ipe.haven@gmail.com"
APP_STORE = ""
APP_VERSION = AppVersion.parse("1.0.0+1")
COPY = json.loads((ROOT / "content/copy.json").read_text(encoding="utf-8"))
SECTIONS = ("", "play/", "journal/", "privacy/", "terms/")
LEGACY = ("zh-Hans", "ru", "ar", "hi")
REDIRECT_OVERRIDES = {"zh-Hans": "zh-Hant"}
MARKS = ("mirror", "petal", "ray")
OG_IMAGE = "assets/design/og-card.png"
OG_IMAGE_WIDTH = 1200
OG_IMAGE_HEIGHT = 630
THEME_COLOR = "#4434ad"
# Icon files derived from the app icon (foundry F-044 icon-B): favicon set, apple-touch, manifest,
# and the square 512 the game hub (play.ipe.rest) picks up. Copied verbatim into public/assets/.
ICON_FILES = (
    "favicon-16.png", "favicon-32.png", "favicon-48.png",
    "apple-touch-icon.png", "icon-192.png", "icon-512.png",
)
MANIFEST_FILE = "site.webmanifest"
MANIFEST = {
    "name": "Raypetal",
    "short_name": "Raypetal",
    "description": "A mirror puzzle — tap mirrors to rotate the beam of light to each flower.",
    "start_url": "/",
    "scope": "/",
    "display": "standalone",
    "background_color": "#f8f1e2",
    "theme_color": THEME_COLOR,
    "icons": [
        {"src": "/assets/icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "/assets/icon-512.png", "sizes": "512x512", "type": "image/png"},
    ],
}
OG_LOCALE = {
    "en": "en_US", "ko": "ko_KR", "ja": "ja_JP", "zh-Hant": "zh_TW", "es": "es_ES", "pt-BR": "pt_BR",
    "fr": "fr_FR", "de": "de_DE", "id": "id_ID", "th": "th_TH", "vi": "vi_VN", "tr": "tr_TR",
}
BLOOM_POINTS = 100
CHAIN_BONUS = 60
CHAIN_SECONDS = 9
POSTS = None  # set in main via journal_md.load_posts


def route(lang, section=""):
    return "/" + ("" if lang == languages.DEFAULT else f"{lang}/") + section


def alternate_urls(section):
    return {lang: BASE + route(lang, section) for lang in languages.SUPPORTED}


def game_data(lang, copy):
    return seo.jsonld_script({
        "@context": "https://schema.org",
        "@graph": [
            seo.ORG,
            {
                "@type": ["VideoGame", "MobileApplication"],
                "@id": BASE + "/#game",
                "name": copy["name"],
                "alternateName": ["Raypetal", COPY["ko"]["name"]],
                "description": copy["description"],
                "url": BASE + route(lang),
                "inLanguage": lang,
                "applicationCategory": "GameApplication",
                "operatingSystem": ["iOS", "Android"],
                "genre": ["Puzzle", "Casual"],
                "numberOfPlayers": {"@type": "QuantitativeValue", "value": 1},
                "publisher": seo.org_ref(),
            },
        ],
    })


def render_home(lang, copy, artwork):
    rules = "".join(f"<li>{esc(rule)}</li>" for rule in copy["rules"])
    marks = "".join(
        f'<li class="mark"><img src="{artwork[mark]}" width="24" height="24" alt="">{esc(name)}</li>'
        for mark, name in zip(MARKS, copy["marks"])
    )
    return f"""<section class="hero wrap">
  <div class="hero-copy">
    <p class="tagline">{esc(copy["tagline"])}</p>
    <h1>{esc(copy["name"])}</h1>
    <p class="hero-line">{esc(copy["hero"])}</p>
    <div class="actions">
      <a class="action" href="{route(lang, 'play/')}">{esc(copy["how"])}</a>
      <button type="button" disabled class="action store" data-store-url="{APP_STORE}">App Store <span>{esc(copy["soon"])}</span></button>
    </div>
  </div>
  <div class="scene">
    <p class="scene-label"><span aria-hidden="true"></span>{esc(copy["tagline"])}</p>
    <img class="garden-art" src="{artwork['garden']}" width="720" height="600" alt="" aria-hidden="true" fetchpriority="high">
    <p class="round">{esc(copy["round"])}</p>
  </div>
  <p class="intro hero-intro">{esc(copy["description"])}</p>
</section>
<section class="how wrap">
  <div><h2>{esc(copy["how"])}</h2><ol>{rules}</ol></div>
  <ul class="marks">{marks}</ul>
</section>"""


def render_play(lang, copy):
    steps = "".join(f"<li>{esc(step)}</li>" for step in copy["steps"])
    return f"""<section class="page wrap">
  <h1>{esc(copy["how"])}</h1>
  <p class="intro">{esc(copy["playIntro"])}</p>
  <section class="page-section">
    <ol class="steps">{steps}</ol>
  </section>
  <section class="page-section">
    <h2>{esc(copy["scoring"])}</h2>
    <table class="score-table">
      <thead><tr><th scope="col">{esc(copy["perBloom"])}</th><th scope="col">{esc(copy["points"])}</th></tr></thead>
      <tbody>
        <tr><td>{esc(copy["perBloom"])}</td><td>+{BLOOM_POINTS}</td></tr>
        <tr class="bonus"><td>{esc(copy["chainBonus"])}</td><td>+{CHAIN_BONUS}</td></tr>
      </tbody>
    </table>
  </section>
  <section class="page-section">
    <h2>{esc(copy["appTitle"])}</h2>
    <p>{esc(copy["appText"])}</p>
  </section>
  <a class="back" href="{route(lang)}">{esc(copy["home"])}</a>
</section>"""


def render_legal(lang, section, copy):
    """Legal pages live in this site; the full wording is the company-wide one linked here."""
    heading = copy["privacy"] if section == "privacy/" else copy["terms"]
    body = copy["privacyText"] if section == "privacy/" else copy["termsText"]
    doc = "privacy" if section == "privacy/" else "terms"
    other = "terms" if doc == "privacy" else "privacy"
    return f"""<section class="page wrap">
  <h1>{esc(heading)}</h1>
  <p class="intro">{esc(body)}</p>
  <section class="page-section">
    <p>{esc(copy["legalLead"])}</p>
    <p><a href="{company_legal(lang, doc)}">{esc(copy["privacy" if doc == "privacy" else "terms"])}</a> · <a href="{company_legal(lang, other)}">{esc(copy["terms" if doc == "privacy" else "privacy"])}</a></p>
  </section>
  <a class="back" href="{route(lang)}">{esc(copy["home"])}</a>
</section>"""


def post_list(lang):
    """(slug, edition, meta) newest first — fall back to the English edition when a translation is missing."""
    items = []
    for slug, editions in (POSTS or {}).items():
        edition = lang if lang in editions else ("en" if "en" in editions else None)
        if edition is None:
            continue
        meta, _ = editions[edition]
        if meta.get("date"):
            items.append((slug, edition, meta))
    return sorted(items, key=lambda item: (item[2]["date"], item[2].get("time", "")), reverse=True)


def render_journal(lang, copy):
    items = post_list(lang)
    if items:
        listing = '<ul class="steps">' + "".join(
            f'<li><a href="{route(edition, "journal/" + slug + "/")}" hreflang="{edition}">{esc(meta["title"])}</a></li>'
            for slug, edition, meta in items
        ) + "</ul>"
    else:
        listing = f'<p class="intro">{esc(copy["journalEmpty"])}</p>'
    return f"""<section class="page wrap">
  <h1>{esc(copy["journal"])}</h1>
  <p class="intro">{esc(copy["journalIntro"])}</p>
  <section class="page-section">{listing}</section>
  <a class="back" href="{route(lang)}">{esc(copy["home"])}</a>
</section>"""


def render_post(lang, slug, copy):
    meta, body = POSTS[slug][lang]
    return f"""<section class="page wrap">
  <p class="date"><time datetime="{esc(meta["date"])}">{esc(meta["date"])}</time></p>
  <h1>{esc(meta["title"])}</h1>
  <section class="page-section">{journal_md.render(body)}</section>
  <a class="back" href="{route(lang, "journal/")}">{esc(copy["journal"])}</a>
</section>"""


def render_detail(lang, section, copy):
    back = f'<a class="back" href="{route(lang)}">{esc(copy["home"])}</a>'
    if section == "play/":
        return render_play(lang, copy)
    if section == "journal/":
        return render_journal(lang, copy)
    if section in ("privacy/", "terms/"):
        return render_legal(lang, section, copy)
    return f'<section class="page wrap"><h1>{esc(copy["missing"])}</h1>{back}</section>'


def manifest_text():
    return json.dumps(MANIFEST, ensure_ascii=False, indent=2) + "\n"


def head_icons():
    """favicon · apple-touch · manifest links, each cache-busted by its file's bytes.
    All point at the app icon (foundry F-044 icon-B) so app, web and hub share one source."""
    lines = [
        f'<link rel="icon" type="image/png" sizes="16x16" href="{esc(asset_url("favicon-16.png", (ROOT / "assets/favicon-16.png").read_bytes()))}">',
        f'<link rel="icon" type="image/png" sizes="32x32" href="{esc(asset_url("favicon-32.png", (ROOT / "assets/favicon-32.png").read_bytes()))}">',
        f'<link rel="icon" type="image/png" sizes="48x48" href="{esc(asset_url("favicon-48.png", (ROOT / "assets/favicon-48.png").read_bytes()))}">',
        f'<link rel="apple-touch-icon" href="{esc(asset_url("apple-touch-icon.png", (ROOT / "assets/apple-touch-icon.png").read_bytes()))}">',
        f'<link rel="manifest" href="{esc(asset_url(MANIFEST_FILE, manifest_text().encode("utf-8")))}">',
    ]
    return "\n".join(lines)


def shell(lang, url, title, description, indexing, content, stylesheets, scripts, select_href, metadata="", og_type="website", entry=True):
    """Shared <head>/header/footer around `content`. `description` must already be escaped.
    `select_href(code)` maps each language to the same page in that language.
    `entry` marks the page as an auto-redirect entry point for the browser language."""
    copy = COPY[lang]
    brand = copy["name"]
    brand_icon = asset_url("icon-192.png", (ROOT / "assets/icon-192.png").read_bytes())
    stylesheet_tags = "\n".join(f'<link rel="stylesheet" href="{esc(path)}">' for path in stylesheets)
    lang_entry = " data-language-entry" if (entry and lang == "en") else ""
    select = langswitch.select_html(lang, select_href)
    og_image = og_image_url()
    og_locale_alt = "\n".join(
        f'<meta property="og:locale:alternate" content="{OG_LOCALE[code]}">'
        for code in languages.SUPPORTED if code != lang
    )
    return f"""<!doctype html>
<html lang="{lang}" dir="{langswitch.dir_for(lang)}"{lang_entry}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{description}">
<meta name="theme-color" content="{THEME_COLOR}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="{esc(brand)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{url}">
<meta property="og:locale" content="{OG_LOCALE[lang]}">
{og_locale_alt}
<meta property="og:image" content="{BASE}{og_image}">
<meta property="og:image:width" content="{OG_IMAGE_WIDTH}">
<meta property="og:image:height" content="{OG_IMAGE_HEIGHT}">
<meta property="og:image:alt" content="{esc(brand)}">
<meta name="twitter:card" content="summary_large_image">
{head_icons()}
{indexing}
{stylesheet_tags}
{metadata}
{langswitch.script(scripts)}
<script defer src="{esc(scripts["local"])}"></script>
</head>
<body>
<header class="masthead">
  <div class="wrap">
    <a class="wordmark" href="{route(lang)}"><img class="brand-icon" src="{brand_icon}" width="44" height="44" alt="">{esc(brand)}</a>
    <div class="header-links"><a href="{route(lang, 'journal/')}">{esc(copy["journal"])}</a>{select}</div>
  </div>
</header>
<main>
{content}
</main>
<footer class="footer">
  <div class="wrap">
    <div class="footer-links"><a href="{route(lang, 'terms/')}">{esc(copy["terms"])}</a><a href="{route(lang, 'privacy/')}">{esc(copy["privacy"])}</a><a href="{route(lang, 'play/')}">{esc(copy["how"])}</a></div>
    {ui.studio_line(label="", year=2026, version=APP_VERSION)}
  </div>
</footer>
</body>
</html>
"""


def render_page(lang, section, stylesheets, scripts, artwork):
    copy = COPY[lang]
    is_home = section == ""
    missing = section == "404.html"
    brand = copy["name"]
    title = {
        "": f'{brand} | {copy["tagline"]}',
        "play/": f'{copy["how"]} | {brand}',
        "journal/": f'{copy["journal"]} | {brand}',
        "privacy/": f'{copy["privacy"]} | {brand}',
        "terms/": f'{copy["terms"]} | {brand}',
        "404.html": f'404 | {brand}',
    }[section]
    desc = {
        "": copy["description"],
        "play/": copy["playIntro"],
        "journal/": copy["journalIntro"],
        "privacy/": copy["privacyText"],
        "terms/": copy["termsText"],
        "404.html": copy["missing"],
    }[section]
    description = esc(seo.meta_desc(desc))
    url = BASE + route(lang, section)
    indexing = (
        '<meta name="robots" content="noindex,follow">'
        if missing else
        f'<link rel="canonical" href="{url}">\n'
        + seo.alternate_links(alternate_urls(section), x_default=BASE + route("en", section))
    )
    metadata = game_data(lang, copy) if is_home else ""
    content = render_home(lang, copy, artwork) if is_home else render_detail(lang, section, copy)
    if missing:
        # 404 keeps the shared chrome but no canonical/hreflang and no language entry.
        shell_html = shell(lang, url, title, description, indexing, content, stylesheets, scripts,
                           lambda code: route(code, ""))
        return shell_html.replace(" data-language-entry", "")
    return shell(lang, url, title, description, indexing, content, stylesheets, scripts,
                 lambda code: route(code, section), metadata=metadata)


def post_urls(slug):
    """Alternate URLs for a post — only the editions that actually exist, x-default = en."""
    editions = POSTS[slug]
    return {lang: BASE + route(lang, "journal/" + slug + "/") for lang in languages.SUPPORTED if lang in editions}


def post_select_href(slug):
    """Language select for a post page: the same post when that edition exists, otherwise the journal listing."""
    editions = POSTS[slug]

    def href(code):
        return route(code, "journal/" + slug + "/") if code in editions else route(code, "journal/")

    return href


def render_post_page(lang, slug, stylesheets, scripts):
    copy = COPY[lang]
    meta, _ = POSTS[slug][lang]
    url = BASE + route(lang, "journal/" + slug + "/")
    alternates = post_urls(slug)
    x_default = alternates.get("en", url)
    indexing = (
        f'<link rel="canonical" href="{url}">\n'
        + seo.alternate_links(alternates, x_default=x_default)
    )
    description = esc(seo.meta_desc(meta["desc"]))
    title = f'{meta["title"]} | {copy["journal"]} | {copy["name"]}'
    metadata = seo.jsonld_script(journal.blogposting(
        {l: {"title": m["title"], "url": BASE + route(l, "journal/" + slug + "/")} for l, (m, _) in POSTS[slug].items()},
        lang,
        date_published=meta["date"],
        description=meta["desc"],
        publisher=seo.org_ref(),
    ))
    # A journal post is never an entry point: the language auto-redirect would bounce readers of an
    # untranslated post to that language's journal listing, closing the listing↔post loop.
    return shell(lang, url, title, description, indexing, render_post(lang, slug, copy),
                 stylesheets, scripts, post_select_href(slug), metadata=metadata, og_type="article", entry=False)


def sitemap():
    namespace = "http://www.sitemaps.org/schemas/sitemap/0.9"
    xhtml = "http://www.w3.org/1999/xhtml"
    root = ET.Element("urlset", {"xmlns": namespace, "xmlns:xhtml": xhtml})

    def add(urls):
        alternate_entries = {**urls, "x-default": urls.get("en", next(iter(urls.values())))}
        for url in urls.values():
            entry = ET.SubElement(root, "url")
            ET.SubElement(entry, "loc").text = url
            for lang, href in alternate_entries.items():
                ET.SubElement(entry, "xhtml:link", rel="alternate", hreflang=lang, href=href)

    for section in SECTIONS:
        add(alternate_urls(section))
    for slug in (POSTS or {}):
        add(post_urls(slug))
    ET.indent(root, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def llms():
    translations = "\n".join(
        f"- [{languages.NAMES[lang]}]({BASE + route(lang)})" for lang in languages.SUPPORTED
    )
    posts = "".join(
        f"\n- [{esc(POSTS[slug]['en'][0]['title'])}]({BASE + route('en', 'journal/' + slug + '/')})"
        for slug, editions in (POSTS or {}).items() if "en" in editions
    )
    return f"""# Raypetal / {COPY["ko"]["name"]}

> A mirror puzzle by ipe studio. Tap mirrors to rotate them 90 degrees, lead the beam of light to each flower, and every bloom becomes the next light source.

## Official pages

- [Game overview]({BASE}/)
- [How to play]({BASE}/play/)
- [Journal]({BASE}/journal/){posts}
- [Terms of use]({BASE}/terms/)
- [Privacy policy]({BASE}/privacy/)

## Languages

{translations}
"""


def asset_url(name, data):
    return f"/assets/{name}?v={hashlib.sha256(data).hexdigest()[:10]}"


def og_image_url():
    """`/assets/design/og-card.png?v=<hash>` — OG_IMAGE already carries its own path."""
    return f"/{OG_IMAGE}?v={hashlib.sha256((ROOT / OG_IMAGE).read_bytes()).hexdigest()[:10]}"


def expected_files():
    css = (ROOT / "assets/raypetal.css").read_bytes()
    script = (ROOT / "assets/language.js").read_bytes()
    tokens = (ROOT / "assets/design/tokens.css").read_bytes()
    illustrations = {
        name: (ROOT / f"assets/design/{name}.svg").read_bytes() for name in (*MARKS, "garden")
    }
    artwork = {name: asset_url(f"design/{name}.svg", data) for name, data in illustrations.items()}
    css_urls = (
        f"/assets/ipe-kit.css?v={ui.css_version()}",
        asset_url("design/tokens.css", tokens),
        asset_url("raypetal.css", css),
    )
    scripts = {"js": f"/assets/ipe-lang.js?v={langswitch.asset_version()}", "local": asset_url("language.js", script)}
    og_image = (ROOT / OG_IMAGE).read_bytes()
    icons = {f"assets/{name}": (ROOT / "assets" / name).read_bytes() for name in ICON_FILES}
    manifest = manifest_text()
    files = {
        "CNAME": DOMAIN + "\n",
        ".nojekyll": b"",
        "assets/raypetal.css": css,
        "assets/language.js": script,
        "assets/ipe-kit.css": ui.CSS.read_bytes(),
        "assets/ipe-lang.js": langswitch.JS.read_bytes(),
        "assets/design/tokens.css": tokens,
        **{f"assets/design/{name}.svg": data for name, data in illustrations.items()},
        OG_IMAGE: og_image,
        **icons,
        f"assets/{MANIFEST_FILE}": manifest,
        "robots.txt": f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n",
        "sitemap.xml": sitemap(),
        "llms.txt": llms(),
        "404.html": render_page("en", "404.html", css_urls, scripts, artwork),
    }
    for lang in languages.SUPPORTED:
        for section in SECTIONS:
            files[route(lang, section).lstrip("/") + "index.html"] = render_page(lang, section, css_urls, scripts, artwork)
    for slug, editions in (POSTS or {}).items():
        for lang in editions:
            files[route(lang, "journal/" + slug + "/").lstrip("/") + "index.html"] = render_post_page(
                lang, slug, css_urls, scripts
            )
    files.update(redirects.generate(SECTIONS, BASE, en_root=True, langs=LEGACY, overrides=REDIRECT_OVERRIDES))
    return {path: text.encode("utf-8") if isinstance(text, str) else text for path, text in files.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    global POSTS
    POSTS = journal_md.load_posts(ROOT)
    files = expected_files()
    if args.check:
        actual = {file.relative_to(PUBLIC).as_posix() for file in PUBLIC.rglob("*") if file.is_file()}
        stale = sorted(set(files) ^ actual)
        stale.extend(path for path in sorted(set(files) & actual) if (PUBLIC / path).read_bytes() != files[path])
        if stale:
            print("Stale public output. Run python3 scripts/build_site.py:", *stale, sep="\n", file=sys.stderr)
            return 1
        print(f"Static output matches ({len(files)} files)")
        return 0

    for path, data in files.items():
        output = PUBLIC / path
        output.parent.mkdir(parents=True, exist_ok=True)
        if not output.is_file() or output.read_bytes() != data:
            output.write_bytes(data)
    for file in sorted(PUBLIC.rglob("*"), reverse=True):
        if file.is_file():
            rel = file.relative_to(PUBLIC).as_posix()
            if rel not in files:
                file.unlink()
        elif not any(file.iterdir()):
            file.rmdir()
    print(f"Built {len(files)} files in public/")
    return 0


if __name__ == "__main__":
    sys.exit(main())

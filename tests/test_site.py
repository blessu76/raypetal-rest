import hashlib
import json
import re
import unittest
from html.parser import HTMLParser
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from scripts import build_site as site


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def find(self, tag, **selectors):
        return [
            attrs for name, attrs in self.tags
            if name == tag and all(key in attrs and attrs[key] == value for key, value in selectors.items())
        ]


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._posts = site.POSTS
        site.POSTS = site.journal_md.load_posts(site.ROOT)

    @classmethod
    def tearDownClass(cls):
        site.POSTS = cls._posts

    def test_locked_web_kit(self):
        lines = (site.ROOT / "vendor/ipe_web_kit.lock").read_text(encoding="utf-8").splitlines()
        lock = dict(line.split("=", 1) for line in lines)
        pkg = site.ROOT / "vendor/ipe_web_kit"
        if not pkg.is_dir():
            self.skipTest("vendor/ipe_web_kit not installed in this checkout (see vendor/ipe_web_kit.lock)")
        self.assertEqual(
            (pkg / "KIT_VERSION").read_text().split(),
            [lock["tag"], lock["commit"]],
        )
        self.assertEqual(
            hashlib.sha256((pkg / "MANIFEST.sha256").read_bytes()).hexdigest(),
            lock["manifest_sha256"],
        )

    def test_languages_and_game_metadata(self):
        self.assertEqual(set(site.COPY), set(site.languages.SUPPORTED))
        self.assertEqual(site.MARKS, ("mirror", "petal", "ray"))
        for lang, copy in site.COPY.items():
            with self.subTest(lang=lang):
                self.assertEqual(len(copy["marks"]), 3)
                self.assertEqual(set(copy), set(site.COPY["en"]))
                page_path = site.PUBLIC / site.route(lang).lstrip("/") / "index.html"
                page = Page(page_path)
                self.assertEqual(len(page.find("html", lang=lang)), 1)
                self.assertCountEqual(
                    [option["lang"] for option in page.find("option")],
                    site.languages.SUPPORTED,
                )
                button, = page.find("button", **{"data-store-url": site.APP_STORE})
                self.assertIn("disabled", button)
                self.assertFalse(page.find("a", href=site.APP_STORE))
                game_json = page_path.read_text(encoding="utf-8").split(
                    '<script type="application/ld+json">', 1
                )[1].split("</script>", 1)[0]
                game = json.loads(game_json)["@graph"][1]
                self.assertEqual(game["@type"], ["VideoGame", "MobileApplication"])
                self.assertEqual(game["inLanguage"], lang)
                self.assertEqual(game["name"], copy["name"])
                self.assertEqual(game["alternateName"], ["Raypetal", site.COPY["ko"]["name"]])

    def test_home_hero_uses_app_art_and_accessible_controls(self):
        for lang, copy in site.COPY.items():
            with self.subTest(lang=lang):
                path = site.PUBLIC / site.route(lang).lstrip("/") / "index.html"
                page = Page(path)
                html = path.read_text(encoding="utf-8")
                garden, = page.find("img", **{"class": "garden-art"})
                self.assertEqual((garden["width"], garden["height"]), ("720", "600"))
                # Decorative art: empty alt + aria-hidden so the screen reader reads the hero
                # line once, not the same sentence twice (review W1). See test_hero_alt_is_not_duplicated.
                self.assertEqual(garden["alt"], "")
                self.assertEqual(garden["aria-hidden"], "true")
                self.assertEqual(garden["fetchpriority"], "high")
                self.assertEqual(len(page.find("img", **{"class": "brand-icon"})), 1)
                self.assertIn('<p class="intro hero-intro">', html)
                self.assertIn(f'<p class="scene-label"><span aria-hidden="true"></span>{site.esc(copy["tagline"])}</p>', html)

    def test_hero_alt_is_not_duplicated(self):
        # The first screen repeats the same sentence in several elements (tagline, hero line,
        # intro). The hero image is decorative, so it must carry no alt text at all rather than
        # repeat one of those sentences — the review flagged the hero <img alt> echoing
        # copy["hero"] verbatim (W1). It is also hidden from assistive tech so the sentence is
        # announced once.
        for lang, copy in site.COPY.items():
            with self.subTest(lang=lang):
                page = Page(site.PUBLIC / site.route(lang).lstrip("/") / "index.html")
                garden, = page.find("img", **{"class": "garden-art"})
                self.assertEqual(garden["alt"], "")
                self.assertEqual(garden["aria-hidden"], "true")
                # No <img> anywhere on the page may repeat a visible hero sentence as alt text,
                # which is what produced the duplicate announcement.
                for attrs in page.find("img"):
                    self.assertNotIn(attrs.get("alt", ""), {copy["tagline"], copy["hero"], copy["description"]})

    def test_cel_art_uses_flat_shapes(self):
        for name in ("garden", "mirror", "petal", "ray"):
            with self.subTest(art=name):
                root = ET.parse(site.ROOT / f"assets/design/{name}.svg").getroot()
                tags = {element.tag.rsplit("}", 1)[-1] for element in root.iter()}
                self.assertFalse(tags & {"linearGradient", "radialGradient"})

    def test_play_page_explains_rules_in_every_language(self):
        self.assertEqual(site.BLOOM_POINTS, 100)
        self.assertEqual(site.CHAIN_BONUS, 60)
        self.assertEqual(site.CHAIN_SECONDS, 9)
        self.assertEqual(site.COPY["ko"]["how"], "노는 법")
        for lang in site.languages.SUPPORTED:
            copy = site.COPY[lang]
            with self.subTest(lang=lang):
                page_path = site.PUBLIC / site.route(lang, "play/").lstrip("/") / "index.html"
                self.assertTrue(page_path.is_file())
                html = page_path.read_text(encoding="utf-8")
                page = Page(page_path)
                self.assertEqual(len(page.find("html", lang=lang)), 1)
                self.assertIn(f"<h1>{site.esc(copy['how'])}</h1>", html)
                self.assertEqual(len(copy["steps"]), 6)
                for step in copy["steps"]:
                    self.assertIn(f"<li>{site.esc(step)}</li>", html)
                self.assertIn(f"<td>{site.esc(copy['perBloom'])}</td><td>+{site.BLOOM_POINTS}</td>", html)
                self.assertIn(f'<tr class="bonus"><td>{site.esc(copy["chainBonus"])}</td><td>+{site.CHAIN_BONUS}</td></tr>', html)
                self.assertFalse(page.find("a", href=site.APP_STORE))
                self.assertNotIn("apps.apple.com", html)
                self.assertNotIn("play.google.com", html)
                home = Page(site.PUBLIC / site.route(lang).lstrip("/") / "index.html")
                self.assertGreaterEqual(len(home.find("a", href=site.route(lang, "play/"))), 1)

    def test_language_select_keeps_current_section(self):
        # The header language <select> must point each option at the same page in that language,
        # not always the home page — otherwise assets/language.js bounces non-English visitors
        # on /privacy/ (and friends) back to that language's home. See build_site.shell/select_href.
        for lang in site.languages.SUPPORTED:
            for section in site.SECTIONS:
                with self.subTest(lang=lang, section=section):
                    page = Page(site.PUBLIC / site.route(lang, section).lstrip("/") / "index.html")
                    values = {option["lang"]: option["value"] for option in page.find("option")}
                    self.assertEqual(
                        values,
                        {code: site.route(code, section) for code in site.languages.SUPPORTED},
                    )

    def test_language_select_on_journal_posts(self):
        # A post keeps its edition when it exists; every other language falls back to that
        # language's journal listing (the post is not translated there yet).
        #
        # A post page must never carry data-language-entry: the language auto-redirect in
        # assets/language.js follows the browser language, so on a post without that translation
        # it would bounce the reader to that language's journal listing — closing a listing↔post
        # loop. See build_site.render_post_page(entry=False).
        for slug, editions in site.POSTS.items():
            for lang in editions:
                with self.subTest(slug=slug, lang=lang):
                    path = site.PUBLIC / site.route(lang, "journal/" + slug + "/").lstrip("/") / "index.html"
                    html = path.read_text(encoding="utf-8")
                    self.assertNotIn("data-language-entry", html)
                    page = Page(path)
                    values = {option["lang"]: option["value"] for option in page.find("option")}
                    expected = {
                        code: site.route(code, "journal/" + slug + "/") if code in editions else site.route(code, "journal/")
                        for code in site.languages.SUPPORTED
                    }
                    self.assertEqual(values, expected)

    def test_language_entry_pages_are_same_page_translations(self):
        for lang in site.languages.SUPPORTED:
            for section in site.SECTIONS:
                with self.subTest(lang=lang, section=section):
                    path = site.PUBLIC / site.route(lang, section).lstrip("/") / "index.html"
                    html = path.read_text(encoding="utf-8")
                    if "data-language-entry" not in html:
                        continue
                    page = Page(path)
                    values = {option["lang"]: option["value"] for option in page.find("option")}
                    self.assertEqual(
                        values,
                        {code: site.route(code, section) for code in site.languages.SUPPORTED},
                    )

    def test_404_has_no_language_entry(self):
        html = (site.PUBLIC / "404.html").read_text(encoding="utf-8")
        self.assertNotIn("data-language-entry", html)

    def test_other_app_id_absent_from_public(self):
        # The site must not leak the unrelated app id 6838716235 anywhere in the generated output.
        foreign_app_id = "6838716235"
        for path in site.PUBLIC.rglob("*"):
            if not path.is_file():
                continue
            with self.subTest(path=path.relative_to(site.PUBLIC).as_posix()):
                self.assertNotIn(foreign_app_id, path.read_text(encoding="utf-8", errors="ignore"))

    def test_local_legal_pages(self):
        # Each page links the company-wide wording for its own document kind and the paired kind.
        # Korean readers get the /ko/ pages, every other language the /en/ ones (ipe.rest/legal/ is 404).
        for lang in site.languages.SUPPORTED:
            branch = "ko" if lang == "ko" else "en"
            for section, doc, other in (("privacy/", "privacy", "terms"), ("terms/", "terms", "privacy")):
                with self.subTest(lang=lang, section=section):
                    page = Page(site.PUBLIC / site.route(lang, section).lstrip("/") / "index.html")
                    self.assertEqual(len(page.find("html", lang=lang)), 1)
                    self.assertTrue(page.find("h1"))
                    self.assertEqual(len(page.find("a", href=f"https://ipe.rest/{branch}/legal/{doc}/")), 1)
                    self.assertEqual(len(page.find("a", href=f"https://ipe.rest/{branch}/legal/{other}/")), 1)

    def test_no_dead_company_legal_link(self):
        # https://ipe.rest/legal/ is a 404: no page may link it bare, nor the retired
        # https://ipe.rest/privacy/ path. Wording is out of scope here — hrefs only.
        dead = ("https://ipe.rest/legal/", "https://ipe.rest/privacy/")
        for path in site.PUBLIC.rglob("*.html"):
            text = path.read_text(encoding="utf-8")
            for url in dead:
                with self.subTest(path=path.relative_to(site.PUBLIC).as_posix(), url=url):
                    self.assertNotIn(f'href="{url}"', text)

    def test_privacy_body_matches_app_storage(self):
        # The privacy body must describe the real app behavior: device-only storage on iOS and
        # Android, with Game Center leaderboard sends on iOS. iCloud sync is not implemented yet,
        # so neither the iCloud wording nor the retired "shared cloud save" wording may appear.
        # Source wording: foundry/F-044_lightgarden/20261209-sync-leaderboard.md.
        no_tracking = {
            "en": "It has no ads, no analytics trackers, and does not collect your personal data.",
            "ko": "광고나 분석 추적이 없고 개인정보를 수집하지 않습니다.",
            "ja": "広告や解析トラッカーはなく、個人情報を収集しません。",
            "zh-Hant": "沒有廣告、沒有分析追蹤，也不蒐集你的個人資料。",
            "es": "No tiene anuncios, ni rastreadores de analítica, ni recoge tus datos personales.",
            "pt-BR": "Não tem anúncios, nem rastreadores de análise, nem coleta seus dados pessoais.",
            "fr": "Aucune publicité, aucun traceur d’analyse et aucune collecte de vos données personnelles.",
            "de": "Keine Werbung, keine Analyse-Tracker und keine Erhebung deiner persönlichen Daten.",
            "id": "Tidak ada iklan, tanpa pelacak analitik, dan tidak mengumpulkan data pribadimu.",
            "th": "ไม่มีโฆษณา ไม่มีตัวติดตาม analytics และไม่เก็บข้อมูลส่วนตัวของคุณ",
            "vi": "Không quảng cáo, không trình theo dõi phân tích, và không thu thập dữ liệu cá nhân của bạn.",
            "tr": "Reklam yok, analiz izleyicisi yok ve kişisel verilerini toplamaz.",
        }
        retired = ("iCloud", "cloud save", "본인 클라우드", "自分のクラウド", "雲端存檔", "guardado en la nube",
                   "save na nuvem", "sauvegarde cloud", "Cloud-Speicher", "penyimpanan awanmu",
                   "เซฟบนคลาวด์", "bản lưu đám mây", "bulut kayd")
        for lang in site.languages.SUPPORTED:
            with self.subTest(lang=lang):
                html = (site.PUBLIC / site.route(lang, "privacy/").lstrip("/") / "index.html").read_text(encoding="utf-8")
                privacy = site.COPY[lang]["privacyText"]
                self.assertTrue(privacy.endswith(no_tracking[lang]), lang)
                self.assertIn(site.esc(privacy), html)
                self.assertIn("Game Center", html)
                self.assertIn("Android", html)
                for phrase in retired:
                    self.assertNotIn(phrase, html)

    def test_site_links_alternates_and_cache_busting(self):
        for lang in site.languages.SUPPORTED:
            for section in site.SECTIONS:
                route = site.route(lang, section)
                with self.subTest(route=route):
                    page = Page(site.PUBLIC / route.lstrip("/") / "index.html")
                    self.assertEqual(len(page.find("link", rel="canonical", href=site.BASE + route)), 1)
                    alternates = {tag["hreflang"]: tag["href"] for tag in page.find("link", rel="alternate")}
                    self.assertEqual(
                        alternates,
                        {**site.alternate_urls(section), "x-default": site.BASE + site.route("en", section)},
                    )
                    for tag, attribute in (("a", "href"), ("option", "value"), ("link", "href"), ("script", "src"), ("img", "src")):
                        for attrs in page.find(tag):
                            target = urlsplit(attrs.get(attribute, ""))
                            if not target.path.startswith("/") or target.netloc:
                                continue
                            path = site.PUBLIC / target.path.lstrip("/")
                            self.assertTrue(
                                (path / "index.html").is_file() if target.path.endswith("/") else path.is_file(),
                                target.path,
                            )
                            if target.path.startswith("/assets/"):
                                self.assertTrue(target.query.startswith("v="), target.path)

    def test_layout_css(self):
        css = (site.ROOT / "assets/raypetal.css").read_text(encoding="utf-8")
        rules = {
            selector.strip(): " ".join(body.split())
            for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
        }
        self.assertIn("display: flex;", rules["body"])
        self.assertIn("flex-direction: column;", rules["body"])
        self.assertIn("min-height: 100dvh;", rules["body"])
        self.assertIn("flex: 1 0 auto;", rules["main"])
        self.assertIn("word-break: keep-all;", rules[":lang(ko) body"])

    def test_retired_languages_are_redirects_only(self):
        mapping = {"ru": "en", "ar": "en", "hi": "en", "zh-Hans": "zh-Hant"}
        for old, target in mapping.items():
            for section in site.SECTIONS:
                with self.subTest(lang=old, section=section):
                    page = Page(site.PUBLIC / old / section / "index.html")
                    dest = site.BASE + site.route(target, section)
                    self.assertEqual(len(page.find("meta", name="robots", content="noindex,follow")), 1)
                    self.assertEqual(len(page.find("meta", **{"http-equiv": "refresh", "content": "0; url=" + dest})), 1)
                    self.assertEqual(len(page.find("link", rel="canonical", href=dest)), 1)
                    self.assertFalse(page.find("link", rel="alternate"))

    def test_search_discovery(self):
        sitemap_file = site.PUBLIC / "sitemap.xml"
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        tree = ET.parse(sitemap_file)
        expected = [site.BASE + site.route(lang, section) for section in site.SECTIONS for lang in site.languages.SUPPORTED]
        for slug, editions in site.POSTS.items():
            expected += [site.BASE + site.route(lang, "journal/" + slug + "/") for lang in editions]
        self.assertCountEqual([loc.text for loc in tree.findall("s:url/s:loc", ns)], expected)
        self.assertIn(f"Sitemap: {site.BASE}/sitemap.xml", (site.PUBLIC / "robots.txt").read_text())
        self.assertEqual((site.PUBLIC / "CNAME").read_text().strip(), site.DOMAIN)
        llms = (site.PUBLIC / "llms.txt").read_text()
        self.assertIn(f"{site.BASE}/play/", llms)
        self.assertTrue(llms.startswith(f"# Raypetal / {site.COPY['ko']['name']}\n"), llms.splitlines()[0])
        self.assertEqual(len(Page(site.PUBLIC / "404.html").find("meta", name="robots", content="noindex,follow")), 1)

    def test_og_image_is_png(self):
        png = site.PUBLIC / site.OG_IMAGE
        self.assertTrue(png.is_file())
        self.assertEqual(png.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        width = int.from_bytes(png.read_bytes()[16:20], "big")
        height = int.from_bytes(png.read_bytes()[20:24], "big")
        self.assertEqual((width, height), (site.OG_IMAGE_WIDTH, site.OG_IMAGE_HEIGHT))
        og_url = site.og_image_url()
        for lang in site.languages.SUPPORTED:
            with self.subTest(lang=lang):
                page = Page(site.PUBLIC / site.route(lang).lstrip("/") / "index.html")
                self.assertEqual(page.find("meta", property="og:image")[0]["content"], f"{site.BASE}{og_url}")
                self.assertEqual(page.find("meta", property="og:image:width")[0]["content"], str(site.OG_IMAGE_WIDTH))
                self.assertEqual(page.find("meta", property="og:image:height")[0]["content"], str(site.OG_IMAGE_HEIGHT))
                self.assertEqual(page.find("meta", property="og:locale")[0]["content"], site.OG_LOCALE[lang])

    def test_icons_and_manifest(self):
        # Favicons, apple-touch, manifest and the square 512 all derive from the app icon
        # (foundry F-044 icon-B); app, web and hub share one source. Every size is a PNG of the
        # exact pixel size, present in public/, and linked from every page with cache-busting.
        sizes = {
            "favicon-16.png": 16, "favicon-32.png": 32, "favicon-48.png": 48,
            "apple-touch-icon.png": 180, "icon-192.png": 192, "icon-512.png": 512,
        }
        for name, size in sizes.items():
            with self.subTest(icon=name):
                data = (site.PUBLIC / "assets" / name).read_bytes()
                self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual((int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")), (size, size))
        manifest = json.loads((site.PUBLIC / "assets" / site.MANIFEST_FILE).read_text(encoding="utf-8"))
        self.assertEqual({i["sizes"] for i in manifest["icons"]}, {"192x192", "512x512"})
        self.assertEqual(manifest["theme_color"], site.THEME_COLOR)
        for lang in site.languages.SUPPORTED:
            with self.subTest(lang=lang):
                page = Page(site.PUBLIC / site.route(lang).lstrip("/") / "index.html")
                icons = page.find("link", rel="icon")
                self.assertEqual({i["sizes"] for i in icons}, {"16x16", "32x32", "48x48"})
                self.assertEqual(len(page.find("link", rel="apple-touch-icon")), 1)
                self.assertEqual(len(page.find("link", rel="manifest")), 1)
                self.assertEqual(page.find("meta", name="theme-color")[0]["content"], site.THEME_COLOR)

    def test_journal_posts_have_pages_and_alternates(self):
        for slug, editions in site.POSTS.items():
            alternates = {site.route(lang, "journal/" + slug + "/") for lang in editions}
            for lang in editions:
                with self.subTest(slug=slug, lang=lang):
                    path = site.PUBLIC / site.route(lang, "journal/" + slug + "/").lstrip("/") / "index.html"
                    self.assertTrue(path.is_file())
                    page = Page(path)
                    url = site.BASE + site.route(lang, "journal/" + slug + "/")
                    self.assertEqual(len(page.find("link", rel="canonical", href=url)), 1)
                    tag = {t["hreflang"]: t["href"] for t in page.find("link", rel="alternate")}
                    self.assertEqual(set(tag), set(editions) | {"x-default"})
                    for href in tag.values():
                        self.assertIn(urlsplit(href).path, alternates)
                    listing = Page(site.PUBLIC / site.route(lang, "journal/").lstrip("/") / "index.html")
                    self.assertTrue(listing.find("a", href=site.route(lang, "journal/" + slug + "/")))


if __name__ == "__main__":
    unittest.main()

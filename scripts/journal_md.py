"""Journal front matter and Markdown body: read, parse, and render.

A post lives in `content/journal/<slug>/` as one `<lang>.md` per edition. A post is published
only when all 12 editions exist and each carries Iris copy review (see ipe_web_kit.journal).
"""
import html
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "vendor"))
from ipe_web_kit import journal, languages  # noqa: E402

ORIGINALS = ("ko", "en")


def parse(text):
    """Split `---` front matter (flat `key: value`, optional quotes) from the body. Returns (meta, body)."""
    m = re.match(r"\A---\n(.*?)\n---\n(.*)\Z", text, re.S)
    if not m:
        raise ValueError("missing front matter")
    meta = {}
    for line in m.group(1).split("\n"):
        if not line.strip():
            continue
        k, _, v = line.partition(":")
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        meta[k.strip()] = v
    return meta, m.group(2).strip() + "\n"


def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![*\w])\*([^*\n]+)\*(?![*\w])", r"<em>\1</em>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{html.escape(m.group(2), quote=True)}">{m.group(1)}</a>', s)
    return s


def render(body):
    out, para, lst = [], [], None

    def flush_para():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()

    def flush_list():
        nonlocal lst
        if lst:
            tag, items = lst
            out.append(f"<{tag}>" + "".join(f"<li>{inline(i)}</li>" for i in items) + f"</{tag}>")
            lst = None

    for line in body.split("\n"):
        s = line.rstrip()
        mh = re.match(r"(#{2,3})\s+(.*)", s)
        mu = re.match(r"-\s+(.*)", s)
        mo = re.match(r"\d+\.\s+(.*)", s)
        if not s:
            flush_para(); flush_list()
        elif mh:
            flush_para(); flush_list()
            n = len(mh.group(1))
            out.append(f"<h{n}>{inline(mh.group(2))}</h{n}>")
        elif mu or mo:
            flush_para()
            tag = "ul" if mu else "ol"
            if lst and lst[0] != tag:
                flush_list()
            lst = lst or (tag, [])
            lst[1].append((mu or mo).group(1))
        else:
            flush_list()
            para.append(s.strip())
    flush_para(); flush_list()
    return "\n".join(out)


def read_editions(folder):
    """Every edition found in the folder, parsed.

    A post may only be published once all 12 editions exist and each carries Iris copy review
    (see ipe_web_kit.journal). The originals on their own are a draft, not a published post.
    """
    editions = {}
    for path in sorted(Path(folder).glob("*.md")):
        lang = path.stem
        if lang not in languages.SUPPORTED:
            raise ValueError(f"unsupported journal edition: {path}")
        meta, body = parse(path.read_text(encoding="utf-8"))
        if not (meta.get("title") and meta.get("desc") and body.strip()):
            raise ValueError(f"journal title, description and body are required: {path}")
        editions[lang] = (meta, body)
    return editions


def load_posts(root):
    """Published posts, keyed by slug -> {lang: (meta, body)}.

    A post is published only once all 12 editions exist and each carries Iris copy review.
    Posts with just the originals (or missing review) are drafts and are skipped.
    """
    base = os.path.join(root, "content", "journal")
    posts = {}
    if not os.path.isdir(base):
        return posts
    for slug in sorted(os.listdir(base)):
        d = os.path.join(base, slug)
        if not os.path.isdir(d):
            continue
        editions = read_editions(d)
        reviews = {
            lang: {**meta, "url": f"/{lang}/"} for lang, (meta, _) in editions.items()
        }
        if not all(Path(d, f"{lang}.md").is_file() for lang in ORIGINALS) or not journal.is_publishable(reviews):
            print(f"journal draft not publishable yet, skipping: content/journal/{slug}", file=sys.stderr)
            continue
        stamps = {(meta.get("date"), meta.get("time")) for meta, _ in editions.values()}
        if len(stamps) != 1:
            raise ValueError(f"journal editions disagree on publish time: {slug}")
        posts[slug] = editions
    return posts

#!/usr/bin/env python3
"""Builds the Nexid documentation website (HTML + CSS + JS) from the Markdown sources in docs/.

    python3 docs/tools/build_site.py                 # regenerates the reference, then writes docs/html/
    python3 docs/tools/build_site.py --no-reference  # skip gen_reference.py

Site structure (mirrors the source tree):
    index.html                      Documentation landing page (books, guides, API, release notes)
    guides/index.html               Guides grouped by category
    guides/<category>/<name>.html   Task guides (front matter: title, summary, category, order)
    books/<name>.html               Books: numbered chapters, full-height table of contents
    reference/<name>.html           Generated API and configuration references
    configuration/<name>.html       Configuration tab: every default value and where it is set (gen_configuration.py)
    release-notes/<version>.html    Release notes

Requirements: Python 3.9+, pandoc >= 2.11 (gfm reader), Pygments. The output works from file:// and any static web server.
Every internal link and anchor is validated; the build fails on a broken link.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_by_name
from pygments.util import ClassNotFound

DOCS = Path(__file__).resolve().parents[1]
REPO = DOCS.parent
OUT = DOCS / "html"
ASSETS = Path(__file__).resolve().parent / "assets"
PRODUCT = "Nexid"

GUIDE_CATEGORIES = ["Getting started", "Applications", "Server", "High availability", "Operations"]
CATEGORY_BLURBS = {
    "Getting started": "Run Nexid for the first time.",
    "Applications": "Connect your own applications to Nexid: single-page apps, configuration and token handling.",
    "Server": "Install, configure and harden the server.",
    "High availability": "Run Nexid across several nodes and recover from failures.",
    "Operations": "Day-to-day procedures for operators.",
}
REFERENCE_ORDER = ["admin-rest-api", "account-rest-api", "sign-in-api", "protocol-endpoints", "internal-api", "all-configuration"]
LANG_ALIASES = {"sh": "bash", "shell": "bash", "cs": "csharp", "ps1": "powershell", "ts": "typescript", "yml": "yaml", "conf": "nginx", "ini": "ini"}
ADMONITIONS = {
    "NOTE": ("note", "Note", '<path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm1 15h-2v-6h2v6zm0-8h-2V7h2v2z"/>'),
    "TIP": ("tip", "Tip", '<path d="M9 21h6v-1H9v1zm3-19a7 7 0 0 0-4 12.7V17h8v-2.3A7 7 0 0 0 12 2z"/>'),
    "IMPORTANT": ("important", "Important", '<path d="M12 2 1 21h22L12 2zm1 15h-2v-2h2v2zm0-4h-2V9h2v4z"/>'),
    "WARNING": ("warning", "Warning", '<path d="M12 2 1 21h22L12 2zm1 15h-2v-2h2v2zm0-4h-2V9h2v4z"/>'),
    "CAUTION": ("caution", "Caution", '<path d="M15.7 2H8.3L3 7.3v7.4L8.3 20h7.4l5.3-5.3V7.3L15.7 2zM13 17h-2v-2h2v2zm0-4h-2V7h2v6z"/>'),
}
FENCE = re.compile(r"^```([\w+-]*)[^\n]*\n(.*?)^```[ \t]*$", re.M | re.S)


# --------------------------------------------------------------------------- model
@dataclass
class Page:
    src: Path                      # docs/…/x.md
    out: PurePosixPath             # guides/server/tls.html (relative to OUT)
    kind: str                      # landing | guides-index | guide | book | reference | release-notes
    title: str
    summary: str = ""
    category: str = ""
    order: int = 100
    meta: dict = field(default_factory=dict)
    body: str = ""                 # converted HTML
    toc: list = field(default_factory=list)  # (level, id, number, text)
    diagrams: int = 0
    figures: list = field(default_factory=list)  # {id, title, type, thumb, heading}


def front_matter(text: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.index("\n---", 4)
    meta = {}
    for line in text[4:end].splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"')
    return meta, text[end + 4:].lstrip("\n")


def discover() -> list[Page]:
    pages: list[Page] = []
    for md in sorted(DOCS.rglob("*.md")):
        rel = md.relative_to(DOCS)
        if rel.parts[0] in ("html", "tools") or rel.name == "README.md":
            continue
        meta, _ = front_matter(md.read_text(encoding="utf-8"))
        section = rel.parts[0]
        if section == "diagrams" and len(rel.parts) != 2:
            continue  # sources and SVGs, not pages
        kind = {"guides": "guide", "books": "book", "reference": "reference", "release-notes": "release-notes", "diagrams": "diagram",
                "configuration": "configuration"}.get(section)
        if kind == "diagram" and meta.get("kind") == "diagram-index":
            kind = "diagram-index"
        if not kind:
            continue
        out = PurePosixPath(*rel.with_suffix(".html").parts)
        pages.append(Page(md, out, kind, meta.get("title", rel.stem), meta.get("summary", ""), meta.get("category", ""),
                          int(meta.get("order", 100)), meta))
    return pages


# --------------------------------------------------------------------------- markdown → html
def rel_url(from_out: PurePosixPath, to_out: PurePosixPath | str) -> str:
    return os.path.relpath(str(to_out), str(from_out.parent) or ".").replace(os.sep, "/")


def render_code(lang: str, code: str) -> str:
    if lang == "mermaid":
        return f'<div class="diagram"><pre class="mermaid">{html.escape(code)}</pre></div>'
    lang = LANG_ALIASES.get(lang, lang)
    try:
        lexer = get_lexer_by_name(lang) if lang else TextLexer()
    except ClassNotFound:
        lexer = TextLexer()
    body = highlight(code, lexer, HtmlFormatter(nowrap=True))
    label = html.escape(lang or "text")
    return (f'<div class="listing"><div class="listing-bar"><span class="lang">{label}</span>'
            f'<button type="button" class="copy" aria-label="Copy to clipboard">Copy</button></div>'
            f'<pre class="hl"><code>{body}</code></pre></div>')


DIAGRAM_SVG = DOCS / "diagrams" / "svg"
MERMAID_TYPES = {"flowchart": "Flowchart", "graph": "Flowchart", "sequenceDiagram": "Sequence", "erDiagram": "ER diagram",
                 "stateDiagram-v2": "State machine", "stateDiagram": "State machine", "classDiagram": "Class diagram", "mindmap": "Mind map",
                 "gitGraph": "Git flow", "packet-beta": "Packet", "requirementDiagram": "Requirements", "block-beta": "Block diagram",
                 "architecture-beta": "Architecture", "journey": "User journey", "timeline": "Timeline", "gantt": "Gantt", "C4Context": "C4"}


def inline_figures(page: Page, out: str) -> str:
    """![caption](…/diagrams/svg/x.svg) → numbered <figure> with the SVG inlined (zoom, download, dark-mode safe)."""
    def fig(m):
        src, alt = m.group(1), html.unescape(m.group(2))
        path = (page.src.parent / src).resolve()
        if path.parent != DIAGRAM_SVG.resolve() or not path.exists():
            return m.group(0)
        name = path.stem
        svg = path.read_text(encoding="utf-8")
        svg = re.sub(r'\sid="', f' id="{name}-', svg)
        n = sum(1 for f in page.figures if f.get("caption")) + 1
        page.figures.append({"id": f"fig-{name}", "title": alt, "type": "Graphviz", "thumb": name, "caption": True})
        generated = " · generated from source" if (DOCS / "diagrams/src/generated" / f"{name}.dot").exists() else ""
        return (f'<figure class="figure" id="fig-{name}"><div class="diagram static" data-title="{html.escape(alt)}" data-name="{name}">{svg}</div>'
                f'<figcaption><span class="fig-n">Figure {n}.</span> {html.escape(alt)}<span class="fig-meta">{generated}</span></figcaption></figure>')
    out = re.sub(r'<p>\s*<img src="([^"]+\.svg)"[^>]*?alt="([^"]*)"[^>]*?/?>\s*</p>', fig, out)
    return out


def index_diagrams(page: Page, out: str) -> str:
    """Give every Mermaid diagram an anchor (dgm-N) and record it for the diagram index."""
    counter = [0]
    def tag(m):
        counter[0] += 1
        did = f"dgm-{counter[0]}"
        src = html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))
        first = src.strip().split()[0] if src.strip() else ""
        before = out[:m.start()]
        heads = re.findall(r"<h[2-4][^>]*>(.*?)</h[2-4]>", before, re.S)
        heading = re.sub(r"<[^>]+>", "", heads[-1]).strip() if heads else page.title
        page.figures.append({"id": did, "title": heading, "type": MERMAID_TYPES.get(first, first), "thumb": None, "heading": heading})
        caption = ""
        if page.kind in ("diagram", "diagram-index"):
            n = len(page.figures)
            caption = f'<figcaption><span class="fig-n">Figure {n}.</span> {html.escape(heading)}<span class="fig-meta"> · {html.escape(MERMAID_TYPES.get(first, first))}</span></figcaption>'
        return f'<figure class="figure" id="{did}"><div class="diagram"><pre class="mermaid">{m.group(1)}</pre></div>{caption}</figure>'
    out = re.sub(r'<div class="diagram"><pre class="mermaid">(.*?)</pre></div>', tag, out, flags=re.S)
    # renumber captions in document order (static and Mermaid figures interleave)
    k = [0]
    def renum(m):
        k[0] += 1
        return f'<span class="fig-n">Figure {k[0]}.</span>'
    return re.sub(r'<span class="fig-n">Figure \d+\.</span>', renum, out)


def admonition(kind: str, inner: str) -> str:
    cls, label, path = ADMONITIONS[kind]
    return (f'<div class="admonition {cls}"><div class="adm-icon" aria-hidden="true">'
            f'<svg viewBox="0 0 24 24" width="22" height="22" fill="currentColor">{path}</svg><span>{label}</span></div>'
            f'<div class="adm-body">{inner}</div></div>')


def convert(page: Page, md_text: str, link_map: dict[Path, PurePosixPath]) -> None:
    _, text = front_matter(md_text)
    # the first H1 becomes the page title block
    text = re.sub(r"\A\s*# .*\n", "", text, count=1)
    blocks: list[str] = []

    def stash(m):
        blocks.append(render_code(m.group(1).strip().lower(), m.group(2)))
        return f"\n\nNEXIDBLOCK{len(blocks) - 1}END\n\n"

    text = FENCE.sub(stash, text)
    out = subprocess.run(["pandoc", "-f", "gfm", "-t", "html5", "--wrap=none", "--no-highlight"],
                         input=text, capture_output=True, text=True, check=True).stdout

    # code blocks (also inside list items)
    out = re.sub(r"<p>NEXIDBLOCK(\d+)END</p>", lambda m: blocks[int(m.group(1))], out)
    out = re.sub(r"NEXIDBLOCK(\d+)END", lambda m: blocks[int(m.group(1))], out)

    out = inline_figures(page, out)

    # GitHub alerts → admonitions
    def adm(m):
        inner = re.sub(r"^\s*(?:<br\s*/?>)?\s*", "", m.group(2))
        inner = re.sub(r"<p>\s*</p>", "", "<p>" + inner)
        return admonition(m.group(1), inner)
    out = re.sub(r"<blockquote>\s*<p>\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\](.*?)</blockquote>", adm, out, flags=re.S)

    # block titles (Procedure, Prerequisites, …)
    out = re.sub(r"<p><strong>(Procedure|Prerequisites|Verification|Additional resources|Next steps|Basic steps|Recommendations|Security checks on every response:|Set-up:)</strong></p>",
                 lambda m: f'<div class="block-title">{m.group(1).rstrip(":")}</div>', out)

    # tables
    out = out.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")

    # links
    def link(m):
        href = m.group(1)
        if re.match(r"^[a-z][a-z0-9+.-]*:", href) or href.startswith("#"):
            return m.group(0)
        path, _, frag = href.partition("#")
        target = (page.src.parent / path).resolve()
        frag = "#" + frag if frag else ""
        if target in link_map:
            return f'href="{rel_url(page.out, link_map[target])}{frag}"'
        if target.is_relative_to(REPO):  # repository file outside the site: link to the source tree
            return f'href="{rel_url(page.out, PurePosixPath("..", "..", *target.relative_to(REPO).parts))}{frag}"'
        return m.group(0)
    out = re.sub(r'href="([^"]+)"', link, out)

    page.diagrams = sum(1 for b in blocks if 'class="mermaid"' in b)
    page.body = index_diagrams(page, out)


def number_sections(page: Page) -> None:
    """Books: number h2/h3/h4 (1., 1.1., 1.1.1.) and build a TOC. Others: plain TOC."""
    counters = [0, 0, 0]
    numbered = page.kind == "book"
    toc_levels = {"book": (2, 3), "reference": (2,), "guide": (2, 3), "release-notes": (2, 3), "diagram": (2, 3), "diagram-index": (2, 3), "configuration": (2, 3)}.get(page.kind, (2,))

    def repl(m):
        level, attrs, inner = int(m.group(1)), m.group(2), m.group(3)
        idm = re.search(r'id="([^"]+)"', attrs)
        hid = idm.group(1) if idm else ""
        num = ""
        if numbered and level in (2, 3, 4):
            i = level - 2
            counters[i] += 1
            for j in range(i + 1, 3):
                counters[j] = 0
            num = ".".join(str(c) for c in counters[:i + 1]) + "."
        text = re.sub(r"<[^>]+>", "", inner)
        if level in toc_levels and hid:
            page.toc.append((level, hid, num, html.unescape(text)))
        anchor = f'<a class="anchor" href="#{hid}" aria-hidden="true">#</a>' if hid else ""
        sn = f'<span class="sectnum">{num}</span> ' if num else ""
        return f"<h{level}{attrs}>{anchor}{sn}{inner}</h{level}>"

    page.body = re.sub(r"<h([2-4])((?:\s[^>]*)?)>(.*?)</h\1>", repl, page.body, flags=re.S)


# --------------------------------------------------------------------------- templates
def svg_icon(name: str) -> str:
    icons = {
        "moon": '<path fill="currentColor" d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
        "sun": '<circle cx="12" cy="12" r="4.5" fill="currentColor"/><g stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M4.9 4.9l1.8 1.8M17.3 17.3l1.8 1.8M4.9 19.1l1.8-1.8M17.3 6.7l1.8-1.8"/></g>',
        "menu": '<path stroke="currentColor" stroke-width="2" stroke-linecap="round" d="M4 7h16M4 12h16M4 17h16"/>',
        "search": '<circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" stroke-width="2"/><path stroke="currentColor" stroke-width="2" stroke-linecap="round" d="m20 20-3.5-3.5"/>',
        "book": '<path fill="currentColor" d="M5 3h11a3 3 0 0 1 3 3v15H7a2 2 0 0 1-2-2V3zm2 14v2h10v-2H7z"/>',
        "api": '<path fill="currentColor" d="M8 6 2 12l6 6 1.4-1.4L4.8 12l4.6-4.6L8 6zm8 0-1.4 1.4 4.6 4.6-4.6 4.6L16 18l6-6-6-6z"/>',
        "notes": '<path fill="currentColor" d="M6 2h9l5 5v15H6V2zm8 1.5V8h4.5L14 3.5zM8 12v2h8v-2H8zm0 4v2h8v-2H8z"/>',
        "diagram": '<path fill="currentColor" d="M3 3h7v5H3V3zm11 0h7v5h-7V3zM8.5 16H15v5H8.5v-5zM6 8h1.5v3.2h9V8H18v4.7h-5.25V16h-1.5v-3.3H6V8z"/>',
        "compass": '<circle cx="12" cy="12" r="10" fill="none" stroke="currentColor" stroke-width="2"/><path fill="currentColor" d="m15.5 8.5-2 5-5 2 2-5 5-2z"/>',
    }
    return f'<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">{icons[name]}</svg>'


def layout(page_out: PurePosixPath, title: str, body: str, *, active: str, version: str, diagrams: bool, body_class: str,
           description: str = "") -> str:
    root = rel_url(page_out, PurePosixPath("index.html"))[:-len("index.html")] or "./"
    a = lambda path: rel_url(page_out, PurePosixPath(path))
    nav = [("docs", "Documentation", a("index.html")), ("guides", "Guides", a("guides/index.html")), ("diagrams", "Diagrams", a("diagrams/index.html")),
           ("api", "API", a("reference/admin-rest-api.html")), ("config", "Configuration", a("configuration/index.html")),
           ("notes", "Release notes", a(f"release-notes/{version}.html"))]
    nav_html = "".join(f'<a href="{href}"{" class=\"active\"" if key == active else ""}>{label}</a>' for key, label, href in nav)
    mermaid = f'<script src="{root}assets/js/mermaid.min.js" defer></script>\n' if diagrams else ""
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} - {PRODUCT} {version}</title>
<meta name="description" content="{html.escape(description)}">
<script>try{{var t=localStorage.getItem("nexid-docs-theme");if(!t)t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";document.documentElement.dataset.theme=t}}catch(e){{}}</script>
<link rel="stylesheet" href="{root}assets/css/site.css">
<link rel="stylesheet" href="{root}assets/css/highlight.css">
{mermaid}<script src="{root}assets/js/search-index.js" defer></script>
<script src="{root}assets/js/site.js" defer></script>
</head>
<body class="{body_class}" data-root="{root}">
<a class="skip" href="#main">Skip to content</a>
<header class="masthead">
  <div class="masthead-inner">
    <button type="button" class="icon-btn menu-btn" aria-label="Open navigation" aria-expanded="false">{svg_icon("menu")}</button>
    <a class="brand" href="{a('index.html')}"><span class="logo" aria-hidden="true"><svg viewBox="0 0 32 32" width="28" height="28"><path fill="currentColor" d="M16 2 4 7v8c0 7.4 5.1 13.6 12 15 6.9-1.4 12-7.6 12-15V7L16 2zm-2 21-6-6 2.1-2.1L14 18.8l7.9-7.9L24 13l-10 10z"/></svg></span><span class="brand-name">{PRODUCT}</span></a>
    <nav class="mainnav" aria-label="Main">{nav_html}</nav>
    <div class="search">
      <span class="search-icon">{svg_icon("search")}</span>
      <input type="search" id="search" placeholder="Search documentation" autocomplete="off" aria-label="Search documentation">
      <kbd>/</kbd>
      <div class="search-results" id="search-results" role="listbox" hidden></div>
    </div>
    <span class="version" title="Documentation version">{version}</span>
    <button type="button" class="icon-btn theme-btn" aria-label="Toggle dark mode" title="Toggle dark mode"><span class="i-moon">{svg_icon("moon")}</span><span class="i-sun">{svg_icon("sun")}</span></button>
  </div>
</header>
{body}
<div class="viewer" id="viewer" hidden>
  <div class="viewer-bar"><span class="viewer-title">Diagram</span>
    <button type="button" data-act="zoom-in" aria-label="Zoom in">+</button><button type="button" data-act="zoom-out" aria-label="Zoom out">−</button>
    <button type="button" data-act="reset">Fit</button><button type="button" data-act="svg">Download SVG</button>
    <button type="button" data-act="close" aria-label="Close">✕</button></div>
  <div class="viewer-stage" id="viewer-stage"></div>
</div>
</body>
</html>
"""


def footer(page_out: PurePosixPath, src: Path | None, version: str) -> str:
    edit = ""
    if src is not None:
        edit = f' · <a href="{rel_url(page_out, PurePosixPath("..", *src.relative_to(DOCS).parts))}">View source</a>'
    return (f'<footer class="sitefoot"><span>{PRODUCT} {version} documentation. Generated from <code>docs/</code> by '
            f'<code>docs/tools/build_site.py</code>{edit}</span></footer>')


def toc_html(page: Page, cls: str) -> str:
    if not page.toc:
        return ""
    items, open_sub = [], False
    for level, hid, num, text in page.toc:
        label = (f'<span class="n">{num}</span> ' if num else "") + html.escape(text)
        if level == 2:
            if open_sub:
                items.append("</ul></li>"); open_sub = False
            elif items:
                items.append("</li>")
            items.append(f'<li><a href="#{hid}">{label}</a>')
        else:
            if not open_sub:
                items.append("<ul>"); open_sub = True
            items.append(f'<li><a href="#{hid}">{label}</a></li>')
    items.append("</ul></li>" if open_sub else "</li>")
    return f'<ul class="{cls}">' + "".join(items) + "</ul>"


def crumbs(page_out: PurePosixPath, trail: list[tuple[str, str | None]]) -> str:
    parts = []
    for label, path in trail:
        parts.append(f'<a href="{rel_url(page_out, PurePosixPath(path))}">{html.escape(label)}</a>' if path else f"<span>{html.escape(label)}</span>")
    return '<nav class="crumbs" aria-label="Breadcrumb">' + '<span class="sep">›</span>'.join(parts) + "</nav>"


def render_guide(page: Page, guides: list[Page], version: str) -> str:
    side = []
    for cat in GUIDE_CATEGORIES:
        items = [g for g in guides if g.category == cat]
        if not items:
            continue
        side.append(f'<div class="side-cat">{html.escape(cat)}</div><ul>')
        for g in items:
            cur = ' class="current" aria-current="page"' if g is page else ""
            side.append(f'<li><a href="{rel_url(page.out, g.out)}"{cur}>{html.escape(g.title)}</a></li>')
        side.append("</ul>")
    same = [g for g in guides if g.category == page.category]
    idx = same.index(page)
    nxt = same[idx + 1] if idx + 1 < len(same) else None
    prv = same[idx - 1] if idx > 0 else None
    pager = '<nav class="pager">' + (f'<a class="prev" href="{rel_url(page.out, prv.out)}"><small>Previous</small>{html.escape(prv.title)}</a>' if prv else "<span></span>") + \
            (f'<a class="next" href="{rel_url(page.out, nxt.out)}"><small>Next</small>{html.escape(nxt.title)}</a>' if nxt else "<span></span>") + "</nav>"
    body = f"""<div class="guide-layout">
  <aside class="sidenav" id="sidenav" aria-label="Guides"><div class="side-title"><a href="{rel_url(page.out, PurePosixPath('guides/index.html'))}">All guides</a></div>{''.join(side)}</aside>
  <main id="main" class="guide-main">
    {crumbs(page.out, [("Documentation", "index.html"), ("Guides", "guides/index.html"), (page.category, None)])}
    <header class="guide-head"><h1>{html.escape(page.title)}</h1><p class="lead">{html.escape(page.summary)}</p></header>
    <article class="content">{page.body}</article>
    {pager}
    {footer(page.out, page.src, version)}
  </main>
  <aside class="pagetoc" aria-label="On this page"><div class="pagetoc-title">On this page</div>{toc_html(page, "toc-list")}</aside>
</div>"""
    return layout(page.out, page.title, body, active="guides", version=version, diagrams=page.diagrams > 0, body_class="kind-guide", description=page.summary)


def render_config(page: Page, cpages: list[Page], version: str) -> str:
    """Configuration tab: page list on the left, the page's headings on the right."""
    side = ['<div class="side-cat">Default configuration</div><ul>']
    for c in cpages:
        cur = ' class="current" aria-current="page"' if c is page else ""
        side.append(f'<li><a href="{rel_url(page.out, c.out)}"{cur}>{html.escape(c.title if c.src.stem != "index" else "Overview")}</a>'
                    + (f'<div class="side-toc">{toc_html(page, "toc-list")}</div>' if c is page else "") + '</li>')
    side.append("</ul>")
    idx = cpages.index(page)
    nxt = cpages[idx + 1] if idx + 1 < len(cpages) else None
    prv = cpages[idx - 1] if idx > 0 else None
    pager = '<nav class="pager">' + (f'<a class="prev" href="{rel_url(page.out, prv.out)}"><small>Previous</small>{html.escape(prv.title)}</a>' if prv else "<span></span>") + \
            (f'<a class="next" href="{rel_url(page.out, nxt.out)}"><small>Next</small>{html.escape(nxt.title)}</a>' if nxt else "<span></span>") + "</nav>"
    trail = [("Documentation", "index.html"), ("Configuration", "configuration/index.html" if page.src.stem != "index" else None)]
    if page.src.stem != "index":
        trail.append((page.title, None))
    body = f"""<div class="guide-layout">
  <aside class="sidenav" id="sidenav" aria-label="Configuration">{''.join(side)}</aside>
  <main id="main" class="guide-main">
    {crumbs(page.out, trail)}
    <header class="guide-head"><h1>{html.escape(page.title)}</h1><p class="lead">{html.escape(page.summary)}</p></header>
    <article class="content">{page.body}</article>
    {pager}
    {footer(page.out, page.src, version)}
  </main>
</div>"""
    return layout(page.out, page.title, body, active="config", version=version, diagrams=page.diagrams > 0, body_class="kind-guide kind-config", description=page.summary)


def render_diagram_page(page: Page, dpages: list[Page], version: str) -> str:
    side = ['<div class="side-cat">Diagrams</div><ul>']
    for d in dpages:
        cur = ' class="current" aria-current="page"' if d is page else ""
        count = len(d.figures) if d.kind == "diagram" else sum(len(x.figures) for x in dpages if x.kind == "diagram")
        side.append(f'<li><a href="{rel_url(page.out, d.out)}"{cur}>{html.escape(d.title if d.kind == "diagram" else "Overview and catalogue")}'
                    f'<span class="count">{count}</span></a></li>')
    side.append("</ul>")
    trail = [("Documentation", "index.html"), ("Diagrams", "diagrams/index.html" if page.kind == "diagram" else None)]
    if page.kind == "diagram":
        trail.append((page.title, None))
    body = f"""<div class="guide-layout">
  <aside class="sidenav" id="sidenav" aria-label="Diagrams">{''.join(side)}</aside>
  <main id="main" class="guide-main diagrams-main">
    {crumbs(page.out, trail)}
    <header class="guide-head"><h1>{html.escape(page.title)}</h1><p class="lead">{html.escape(page.summary)}</p></header>
    <article class="content">{page.body}</article>
    {footer(page.out, page.src, version)}
  </main>
  <aside class="pagetoc" aria-label="On this page"><div class="pagetoc-title">On this page</div>{toc_html(page, "toc-list")}</aside>
</div>"""
    return layout(page.out, page.title, body, active="diagrams", version=version, diagrams=page.diagrams > 0, body_class=f"kind-{page.kind}", description=page.summary)


def build_gallery(index_page: Page, dpages: list[Page], others: list[Page]) -> None:
    out = index_page.out
    parts = []
    for d in dpages:
        if d.kind != "diagram" or not d.figures:
            continue
        cards = []
        for f in d.figures:
            href = f"{rel_url(out, d.out)}#{f['id']}"
            thumb = (f'<img src="svg/{f["thumb"]}.svg" alt="">' if f["thumb"]
                     else f'<span class="thumb-type">{html.escape(f["type"])}</span>')
            gen = ' <span class="badge">generated</span>' if f["thumb"] and (DOCS / "diagrams/src/generated" / f"{f['thumb']}.dot").exists() else ""
            cards.append(f'<a class="gcard" href="{href}"><span class="gthumb">{thumb}</span><span class="gtitle">{html.escape(f["title"])}</span>'
                         f'<span class="gtype">{html.escape(f["type"])}{gen}</span></a>')
        slug = re.sub(r"[^a-z0-9]+", "-", d.title.lower()).strip("-")
        parts.append(f'<h3 id="catalogue-{slug}"><a href="{rel_url(out, d.out)}">{html.escape(d.title)}</a> <small>{len(d.figures)}</small></h3>'
                     f'<p class="section-intro">{html.escape(d.summary)}</p><div class="gallery">{"".join(cards)}</div>')
    rows = []
    total = 0
    for p in others:
        for f in p.figures:
            total += 1
            rows.append(f'<tr><td><a href="{rel_url(out, p.out)}">{html.escape(p.title)}</a></td><td><a href="{rel_url(out, p.out)}#{f["id"]}">{html.escape(f["title"])}</a></td><td>{html.escape(f["type"])}</td></tr>')
    table = (f'<h2 id="every-diagram-in-the-documentation">Every diagram in the documentation</h2>'
             f'<p>The guides, books and release notes contain {total} more diagrams, explained in context. They are listed here by page.</p>'
             f'<div class="table-wrap"><table><thead><tr><th>Page</th><th>Diagram (section)</th><th>Type</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')
    index_page.body = index_page.body.replace("<!-- gallery -->", "".join(parts) + table)


def render_book(page: Page, version: str, active: str, trail: list[tuple[str, str | None]]) -> str:
    body = f"""<div class="book-layout">
  <aside class="booktoc" id="sidenav" aria-label="Table of contents">
    <div class="booktoc-head"><div class="booktoc-product">{PRODUCT} {version}</div><div class="booktoc-title">{html.escape(page.title)}</div>
      <input type="search" class="toc-filter" placeholder="Filter contents" aria-label="Filter table of contents"></div>
    {toc_html(page, "toc-list numbered")}
  </aside>
  <main id="main" class="book-main">
    {crumbs(page.out, trail)}
    <header class="book-head"><div class="book-product">{PRODUCT} {version}</div><h1>{html.escape(page.title)}</h1><p class="lead">{html.escape(page.summary)}</p></header>
    <article class="content book">{page.body}</article>
    {footer(page.out, page.src, version)}
  </main>
</div>"""
    return layout(page.out, page.title, body, active=active, version=version, diagrams=page.diagrams > 0, body_class=f"kind-{page.kind}", description=page.summary)


def render_landing(books: list[Page], guides: list[Page], refs: list[Page], notes: list[Page], version: str, dpages: list[Page] = (),
                   cpages: list[Page] = ()) -> str:
    out = PurePosixPath("index.html")
    row = lambda p, icon: (f'<li><a class="doc-row" href="{rel_url(out, p.out)}"><span class="doc-icon">{svg_icon(icon)}</span>'
                           f'<span class="doc-text"><span class="doc-title">{html.escape(p.title)}</span><span class="doc-desc">{html.escape(p.summary)}</span></span></a></li>')
    latest = notes[0]
    cats = "".join(
        f'<li><a class="doc-row" href="guides/index.html#{re.sub(r"[^a-z0-9]+", "-", c.lower())}"><span class="doc-icon">{svg_icon("compass")}</span>'
        f'<span class="doc-text"><span class="doc-title">{html.escape(c)}</span><span class="doc-desc">{html.escape(CATEGORY_BLURBS[c])} '
        f'{(n := len([g for g in guides if g.category == c]))} guide{"s" if n != 1 else ""}.</span></span></a></li>' for c in GUIDE_CATEGORIES)
    body = f"""<main id="main" class="landing">
  <section class="hero"><div class="hero-inner">
    <h1>Documentation <span class="hero-version">{version}</span></h1>
    <p>{PRODUCT} is an identity and access management platform: single sign-on with OpenID Connect, OAuth 2.0, SAML 2.0 and WS-Federation,
    an LDAP directory and a RADIUS server for legacy systems and networks, SCIM provisioning, governance and audit, all as independently deployable services.</p>
    <div class="hero-actions"><a class="btn primary" href="guides/getting-started/docker-compose.html">Get started</a>
    <a class="btn" href="guides/index.html">Browse guides</a><a class="btn" href="{rel_url(out, latest.out)}">What's new in {version}</a></div>
  </div></section>
  <div class="landing-grid">
    <section class="doc-section"><h2>Release notes</h2><ul class="doc-list">{''.join(row(n, "notes") for n in notes)}</ul></section>
    <section class="doc-section"><h2>Guides</h2><p class="section-intro">Short, task-focused guides for installing, configuring and operating {PRODUCT}.</p><ul class="doc-list">{cats}</ul></section>
    <section class="doc-section wide"><h2>Documentation</h2><ul class="doc-list two">{''.join(row(b, "book") for b in books)}</ul></section>
    <section class="doc-section wide"><h2>Diagrams</h2><p class="section-intro">Architecture, microservice, infrastructure, database, flow, behaviour and security diagrams, {sum(len(d.figures) for d in dpages)} in total, most of them generated from the source code.</p><ul class="doc-list two">{''.join(row(d, "diagram") for d in dpages if d.kind == "diagram")}</ul></section>
    <section class="doc-section wide"><h2>Configuration</h2><p class="section-intro">The default of every setting of the server and the web console, and where it is set: in code, in appsettings, in the deployment files or in the console's environment files.</p><ul class="doc-list two">{''.join(row(c, "api") for c in cpages)}</ul></section>
    <section class="doc-section wide"><h2>API documentation</h2><ul class="doc-list two">{''.join(row(r, "api") for r in refs)}</ul></section>
  </div>
  {footer(out, None, version)}
</main>"""
    return layout(out, "Documentation", body, active="docs", version=version, diagrams=False, body_class="kind-landing",
                  description=f"{PRODUCT} {version} documentation")


def render_guides_index(guides: list[Page], version: str) -> str:
    out = PurePosixPath("guides/index.html")
    secs = []
    for c in GUIDE_CATEGORIES:
        items = [g for g in guides if g.category == c]
        cards = "".join(f'<a class="card" href="{rel_url(out, g.out)}"><span class="card-title">{html.escape(g.title)}</span>'
                        f'<span class="card-desc">{html.escape(g.summary)}</span></a>' for g in items)
        secs.append(f'<section class="guide-cat" id="{re.sub(r"[^a-z0-9]+", "-", c.lower())}"><h2>{html.escape(c)}</h2>'
                    f'<p class="section-intro">{html.escape(CATEGORY_BLURBS[c])}</p><div class="cards">{cards}</div></section>')
    body = f"""<main id="main" class="guides-index">
  {crumbs(out, [("Documentation", "index.html"), ("Guides", None)])}
  <header class="page-head"><h1>Guides</h1><p class="lead">Task-focused guides. Each one covers a single topic and takes a few minutes to read.</p></header>
  {''.join(secs)}
  {footer(out, None, version)}
</main>"""
    return layout(out, "Guides", body, active="guides", version=version, diagrams=False, body_class="kind-guides-index", description="All guides")


# --------------------------------------------------------------------------- search, validation
def strip_tags(s: str) -> str:
    s = re.sub(r'<pre class="mermaid">.*?</pre>', " ", s, flags=re.S)
    s = re.sub(r'<svg.*?</svg>', " ", s, flags=re.S)
    s = re.sub(r'<div class="listing-bar">.*?</div>', " ", s, flags=re.S)
    s = re.sub(r'<div class="adm-icon".*?</div>', " ", s, flags=re.S)
    s = re.sub(r'<span class="sectnum">.*?</span>', "", s)
    s = re.sub(r'<a class="anchor"[^>]*>#</a>', "", s)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def search_sections(page: Page, label: str) -> list[dict]:
    parts = re.split(r'(<h[2-3] id="[^"]*">.*?</h[2-3]>)', page.body, flags=re.S)
    cur = {"t": page.title, "a": "", "x": page.summary}
    found = []
    limit = 400 if page.kind == "reference" else 1500
    for p in parts:
        m = re.match(r'<h([2-3]) id="([^"]*)">(.*?)</h\1>', p, re.S)
        if m:
            found.append(cur)
            cur = {"t": strip_tags(m.group(3)), "a": m.group(2), "x": ""}
        else:
            cur["x"] += " " + strip_tags(p)
    found.append(cur)
    return [{"p": label, "u": str(page.out) + ("#" + s["a"] if s["a"] else ""), "t": s["t"], "x": s["x"][:limit].strip()} for s in found if s["t"]]


def validate(out_dir: Path) -> list[str]:
    ids: dict[str, set[str]] = {}
    pages = list(out_dir.rglob("*.html"))
    for f in pages:
        ids[str(f.resolve())] = set(re.findall(r'\sid="([^"]+)"', f.read_text(encoding="utf-8")))
    errors = []
    for f in pages:
        text = f.read_text(encoding="utf-8")
        for href in re.findall(r'href="([^"]+)"', text):
            if re.match(r"^[a-z][a-z0-9+.-]*:", href) or href == "#":
                continue
            path, _, frag = href.partition("#")
            target = (f.parent / path).resolve() if path else f.resolve()
            if not target.exists():
                errors.append(f"{f.relative_to(out_dir)}: missing file {href}")
            elif frag and target.suffix == ".html" and frag not in ids.get(str(target), set()):
                errors.append(f"{f.relative_to(out_dir)}: missing anchor {href}")
    return errors


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-reference", action="store_true", help="do not regenerate docs/reference from the source")
    ap.add_argument("--no-diagrams", action="store_true", help="do not regenerate docs/diagrams/svg (uses the committed SVGs)")
    args = ap.parse_args()
    if not args.no_reference:
        subprocess.run([sys.executable, str(Path(__file__).with_name("gen_reference.py"))], check=True)
        subprocess.run([sys.executable, str(Path(__file__).with_name("gen_configuration.py"))], check=True)
    if not args.no_diagrams:
        if shutil.which("dot"):
            subprocess.run([sys.executable, str(Path(__file__).with_name("gen_diagrams.py"))], check=True)
        else:
            print("graphviz not found: using the committed diagrams in docs/diagrams/svg")

    pages = discover()
    link_map = {p.src.resolve(): p.out for p in pages}
    guides = sorted([p for p in pages if p.kind == "guide"], key=lambda p: (GUIDE_CATEGORIES.index(p.category) if p.category in GUIDE_CATEGORIES else 99, p.order, p.title))
    books = sorted([p for p in pages if p.kind == "book"], key=lambda p: p.order)
    refs = sorted([p for p in pages if p.kind == "reference"], key=lambda p: REFERENCE_ORDER.index(p.src.stem) if p.src.stem in REFERENCE_ORDER else 99)
    dpages = sorted([p for p in pages if p.kind in ("diagram", "diagram-index")], key=lambda p: p.order)
    cpages = sorted([p for p in pages if p.kind == "configuration"], key=lambda p: (p.order, p.title))
    notes = sorted([p for p in pages if p.kind == "release-notes"], key=lambda p: [int(x) for x in p.meta.get("version", "0").split(".")], reverse=True)
    for g in guides:
        if g.category not in GUIDE_CATEGORIES:
            sys.exit(f"{g.src}: unknown category {g.category!r}")
    version = notes[0].meta.get("version", "dev") if notes else "dev"

    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "assets").mkdir(parents=True)
    shutil.copytree(ASSETS, OUT / "assets", dirs_exist_ok=True)
    css = HtmlFormatter(style="default").get_style_defs('[data-theme="light"] .hl') + "\n" + \
        HtmlFormatter(style="github-dark" if "github-dark" in __import__("pygments.styles", fromlist=["get_all_styles"]).get_all_styles() else "monokai").get_style_defs('[data-theme="dark"] .hl')
    (OUT / "assets/css/highlight.css").write_text(css + "\n.hl .hll{background:transparent}\n.hl .err{border:0 !important;background:none !important;color:inherit !important}\n")

    index, diagrams = [], 0
    for p in pages:
        convert(p, p.src.read_text(encoding="utf-8"), link_map)
    for p in pages:
        if p.kind == "diagram-index":
            build_gallery(p, dpages, [q for q in guides + books + refs + cpages + notes])
    for p in pages:
        number_sections(p)
        diagrams += len(p.figures)
    shutil.copytree(DIAGRAM_SVG, OUT / "diagrams" / "svg", dirs_exist_ok=True)
    for p in dpages:
        (OUT / p.out).parent.mkdir(parents=True, exist_ok=True)
        (OUT / p.out).write_text(render_diagram_page(p, dpages, version), encoding="utf-8")
        index += search_sections(p, "Diagrams")
    for p in guides:
        (OUT / p.out).parent.mkdir(parents=True, exist_ok=True)
        (OUT / p.out).write_text(render_guide(p, guides, version), encoding="utf-8")
        index += search_sections(p, f"Guide · {p.category}")
    for p in books:
        (OUT / p.out).parent.mkdir(parents=True, exist_ok=True)
        (OUT / p.out).write_text(render_book(p, version, "docs", [("Documentation", "index.html"), (p.title, None)]), encoding="utf-8")
        index += search_sections(p, p.title)
    for p in refs:
        (OUT / p.out).parent.mkdir(parents=True, exist_ok=True)
        (OUT / p.out).write_text(render_book(p, version, "api", [("Documentation", "index.html"), ("API documentation", "index.html"), (p.title, None)]), encoding="utf-8")
        index += search_sections(p, "API · " + p.title)
    for p in cpages:
        (OUT / p.out).parent.mkdir(parents=True, exist_ok=True)
        (OUT / p.out).write_text(render_config(p, cpages, version), encoding="utf-8")
        index += search_sections(p, "Configuration · " + p.title)
    for p in notes:
        (OUT / p.out).parent.mkdir(parents=True, exist_ok=True)
        (OUT / p.out).write_text(render_book(p, version, "notes", [("Documentation", "index.html"), ("Release notes", None)]), encoding="utf-8")
        index += search_sections(p, "Release notes")
    (OUT / "index.html").write_text(render_landing(books, guides, refs, notes, version, dpages, cpages), encoding="utf-8")
    (OUT / "guides").mkdir(exist_ok=True)
    (OUT / "guides/index.html").write_text(render_guides_index(guides, version), encoding="utf-8")
    (OUT / "assets/js/search-index.js").write_text("window.NEXID_SEARCH=" + json.dumps(index, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")

    errors = validate(OUT)
    print(f"site: {len(guides)} guides, {len(books)} books, {len(refs)} references, {len(cpages)} configuration pages, {len(notes)} release notes, "
          f"{diagrams} diagrams, {len(index)} search entries → {OUT}")
    if errors:
        print(f"{len(errors)} broken links:", *errors[:60], sep="\n  ")
        sys.exit(1)


if __name__ == "__main__":
    main()

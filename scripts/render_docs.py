"""Tiny, dependency-free Markdown -> HTML renderer for the repository's own docs.

Supports exactly what the docs use: ATX headings, paragraphs, bullet and numbered
lists, fenced code, pipe tables, block quotes, **bold**, *italic*, `code`, links.
All text is HTML-escaped first, so docs cannot inject markup.
"""
from __future__ import annotations

import html
import re

LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")


def _safe_href(url: str) -> str:
    # Repository docs link to each other as .md; the published site serves them as .html.
    url = re.sub(r"^((?!https?:)[^#?]*)\.md(#.*)?$", r"\1.html\2", url)
    # Absolute http(s)/mailto links, in-page anchors, or a plain relative path
    # (letters, digits and . _ - / only; no scheme colon, no query tricks).
    if re.fullmatch(r"(?:https?://[^\s\"'<>]+|mailto:[^\s\"'<>]+|#[\w\-]*|(?!/)(?:\.{1,2}/)*[A-Za-z0-9_.\-/]*(?:#[\w\-]*)?)", url):
        return url
    return "#"


def inline(text: str) -> str:
    codes: list[str] = []

    def stash(m: re.Match) -> str:
        codes.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00{len(codes) - 1}\x00"

    text = re.sub(r"`([^`]+)`", stash, text)
    text = html.escape(text, quote=False)
    text = LINK.sub(
        lambda m: f'<a href="{html.escape(_safe_href(html.unescape(m.group(2))), quote=True)}">{m.group(1)}</a>', text
    )
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![*\w])\*([^*\s][^*]*)\*(?!\w)", r"<em>\1</em>", text)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text)


def render(markdown: str) -> str:
    out: list[str] = []
    lines = markdown.replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("```"):
            block = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                block.append(lines[i])
                i += 1
            i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(block))}</code></pre>")
        elif re.match(r"^#{1,6} ", line):
            level = len(line) - len(line.lstrip("#"))
            title = line[level:].strip()
            slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
            out.append(f'<h{level} id="{slug}">{inline(title)}</h{level}>')
            i += 1
        elif line.lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            def cells(row: str) -> list[str]:
                return [c.strip() for c in row.strip().strip("|").split("|")]
            head = cells(line)
            i += 2
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            out.append(
                "<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>"
                + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows)
                + "</tbody></table>"
            )
        elif re.match(r"^\s*([-*]|\d+\.)\s+", line):
            ordered = bool(re.match(r"^\s*\d+\.", line))
            items = []
            while i < len(lines) and re.match(r"^\s*([-*]|\d+\.)\s+", lines[i]):
                item = re.sub(r"^\s*([-*]|\d+\.)\s+", "", lines[i])
                i += 1
                while i < len(lines) and lines[i].startswith("  ") and lines[i].strip() and not re.match(r"^\s*([-*]|\d+\.)\s+", lines[i]):
                    item += " " + lines[i].strip()
                    i += 1
                items.append(f"<li>{inline(item)}</li>")
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>{''.join(items)}</{tag}>")
        elif line.startswith(">"):
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i].lstrip("> "))
                i += 1
            out.append(f"<blockquote><p>{inline(' '.join(quote))}</p></blockquote>")
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not re.match(r"^(#{1,6} |```|\s*([-*]|\d+\.)\s+|>|\s*\|)", lines[i]):
                para.append(lines[i].strip())
                i += 1
            if not para:  # unmatched structural char; consume to avoid looping
                para.append(lines[i].strip())
                i += 1
            out.append(f"<p>{inline(' '.join(para))}</p>")
    return "\n".join(out)


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · Malaysia Election Atlas</title>
<meta name="color-scheme" content="light dark"><script src="{root}js/theme.js"></script>
<link rel="stylesheet" href="{root}css/style.css"></head>
<body class="doc"><header class="top"><a class="brand" href="{home}"><span class="brand-mark" aria-hidden="true"></span><span>Malaysia Election Atlas</span></a>
<a class="back" href="{home}">&larr; Back to the map</a></header>
<main class="doc-body">
{body}
</main></body></html>
"""


def page(markdown: str, root: str) -> str:
    m = re.search(r"^# (.+)$", markdown, re.M)
    title = html.escape(m.group(1).strip()) if m else "Documentation"
    # An empty href would reload the current page; the site root from a top-level doc is "./".
    return PAGE.format(title=title, root=root, home=root or "./", body=render(markdown))

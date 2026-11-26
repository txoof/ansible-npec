#!/usr/bin/env python3
"""Tiny image viewer: one folder per task, newest first, reloads when files change.

Installed on the controller by roles/imgview as the one scratch viewer for every agent
(docs/12-scratch-viewer.md). Not part of npec-camera-rig. Stdlib only.

    python3 imgview.py [ROOT] [--port 8001]

The front page lists the top-level folders of ROOT, newest first, and any loose files. Each
folder's page, /<folder>/, shows every subfolder in it as one section, newest first. Videos
(.mp4, .webm) are shown as players beside the images. Any notes.txt,
*.txt or *.json in a folder is shown above its images (the prompt, points, etc). A file is always
at /<folder>/<file>, except a .md file: that URL shows it as a formatted page (headings, lists,
tables, code, links, images), and /<folder>/<file>.md?raw=1 gives the plain text. In a folder's
page a .md note is shown formatted too.
"""
import argparse
import html
import json
import os
import posixpath
import re
import time
import urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

IMG = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
VID = {".mp4", ".webm"}
TXT = {".txt", ".json", ".md", ".csv"}
# Browser tab icon: a picture frame with a green leaf.
ICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
        '<rect x="2" y="4" width="28" height="24" rx="4" fill="#1f3a5f"/>'
        '<rect x="5" y="7" width="22" height="18" rx="2" fill="#dbe8f5"/>'
        '<path d="M9 22c0-8 6-12 14-12-1 8-6 12-14 12z" fill="#2e9e4f"/>'
        '<path d="M9 22l9-8" stroke="#1c6b33" stroke-width="1.5"/></svg>')


# ---- Markdown: a small renderer for the notes agents write (no outside packages) ----
# Covers headings, paragraphs, bold, italic, strike, code spans and fences, links, images, bullet,
# numbered and task lists (nested), block quotes, tables and rules. Raw HTML in a note is shown as
# text, never run. Links with a scheme other than http, https or mailto are dropped.
_FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})")
_HEAD = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
_RULE = re.compile(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$")
_QUOTE = re.compile(r"^\s{0,3}>\s?")
_ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
_TSEP = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
_TOKEN = re.compile(r"\x00(\d+)\x00")


def md_url(url, rel):
    """A link or image address made safe, with a relative one resolved against the note's folder."""
    parts = urllib.parse.urlparse(html.unescape(url).strip())
    if parts.scheme or parts.netloc:
        if parts.scheme not in ("http", "https", "mailto"):
            return "#"
        return html.escape(parts.geturl(), quote=True)
    path = urllib.parse.unquote(parts.path)
    if path:
        path = posixpath.normpath(path if path.startswith("/") else posixpath.join(rel, path))
        if path.startswith(".."):
            return "#"
        path = "/" + urllib.parse.quote(path.lstrip("/"))
    out = path + ("?" + parts.query if parts.query else "") + ("#" + parts.fragment if parts.fragment else "")
    return html.escape(out or "#", quote=True)


def md_inline(text, rel):
    """Inline markup of one paragraph, heading or cell, as HTML."""
    held = []

    def hold(markup):
        held.append(markup)
        return f"\x00{len(held) - 1}\x00"

    text = text.replace("\x00", "")
    text = re.sub(r"(`+)(.+?)\1", lambda m: hold(f"<code>{html.escape(m.group(2).strip())}</code>"), text)
    text = re.sub(r"\\([\\`*_{}\[\]()#+\-.!|~<>])", lambda m: hold(html.escape(m.group(1))), text)
    text = re.sub(r'!\[([^\]]*)\]\(\s*([^)\s]+)(?:\s+"[^"]*")?\s*\)',
                  lambda m: hold(f'<img src="{md_url(m.group(2), rel)}" alt="{html.escape(m.group(1))}">'),
                  text)
    text = re.sub(r'\[([^\]]+)\]\(\s*([^)\s]+)(?:\s+"[^"]*")?\s*\)',
                  lambda m: hold(f'<a href="{md_url(m.group(2), rel)}">{md_inline(m.group(1), rel)}</a>'),
                  text)
    text = re.sub(r"<(https?://[^>\s]+)>",
                  lambda m: hold(f'<a href="{md_url(m.group(1), rel)}">{html.escape(m.group(1))}</a>'), text)

    def bare(m):
        url = m.group(0).rstrip(".,;:!?")
        return hold(f'<a href="{md_url(url, rel)}">{html.escape(url)}</a>') + m.group(0)[len(url):]

    text = re.sub(r"(?<![\w/])https?://[^\s<>\]]+", bare, text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(?!\s)(.+?)(?<!\s)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\w)__(?!\s)(.+?)(?<!\s)__(?!\w)", r"<strong>\1</strong>", text)
    text = re.sub(r"\*(?![\s*])(.+?)(?<![\s*])\*", r"<em>\1</em>", text)
    text = re.sub(r"(?<!\w)_(?![\s_])(.+?)(?<![\s_])_(?!\w)", r"<em>\1</em>", text)
    text = re.sub(r"~~(?!\s)(.+?)(?<!\s)~~", r"<del>\1</del>", text)
    return _TOKEN.sub(lambda m: held[int(m.group(1))], text)


def _md_list(items, pos, rel):
    """One list from items [(indent, ordered, text)], starting at pos, nested by indent."""
    indent, ordered = items[pos][0], items[pos][1]
    tag = "ol" if ordered else "ul"
    out = [f"<{tag}>"]
    while pos < len(items) and (items[pos][0] > indent or (items[pos][0] == indent and items[pos][1] == ordered)):
        _, _, text = items[pos]
        pos += 1
        box = ""
        m = re.match(r"\[([ xX])\]\s+", text)
        if m:
            box = "☑ " if m.group(1) != " " else "☐ "
            text = text[m.end():]
        child = ""
        if pos < len(items) and items[pos][0] > indent:
            child, pos = _md_list(items, pos, rel)
        out.append(f"<li>{box}{md_inline(text, rel)}{child}</li>")
    out.append(f"</{tag}>")
    return "".join(out), pos


def _md_cells(line):
    line = line.strip()
    line = line[1:] if line.startswith("|") else line
    line = line[:-1] if line.endswith("|") and not line.endswith("\\|") else line
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)]


def _starts_block(lines, i):
    line = lines[i]
    return bool(_FENCE.match(line) or _HEAD.match(line) or _RULE.match(line) or _QUOTE.match(line)
                or _ITEM.match(line) or ("|" in line and i + 1 < len(lines) and _TSEP.match(lines[i + 1])))


def md_blocks(lines, rel):
    """HTML for a list of markdown lines."""
    out, i, n = [], 0, len(lines)
    while i < n:
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        m = _FENCE.match(line)
        if m:
            mark, indent, code = m.group(2), len(m.group(1)), []
            i += 1
            while i < n and not (lines[i].strip().startswith(mark) and not lines[i].strip().strip(mark[0])):
                code.append(lines[i][indent:] if not lines[i][:indent].strip() else lines[i].lstrip())
                i += 1
            i += 1
            out.append("<pre><code>" + html.escape("\n".join(code)) + "</code></pre>")
            continue
        m = _HEAD.match(line)
        if m:
            level, text = len(m.group(1)), m.group(2)
            slug = re.sub(r"[^\w\- ]", "", text.lower()).strip().replace(" ", "-")
            out.append(f'<h{level} id="{html.escape(slug)}">{md_inline(text, rel)}</h{level}>')
            i += 1
            continue
        if _RULE.match(line):
            out.append("<hr>")
            i += 1
            continue
        if _QUOTE.match(line):
            quoted = []
            while i < n and _QUOTE.match(lines[i]):
                quoted.append(_QUOTE.sub("", lines[i], count=1))
                i += 1
            out.append("<blockquote>" + md_blocks(quoted, rel) + "</blockquote>")
            continue
        if "|" in line and i + 1 < n and _TSEP.match(lines[i + 1]):
            head, sep = _md_cells(line), _md_cells(lines[i + 1])
            align = []
            for s in sep:
                left, right = s.startswith(":"), s.endswith(":")
                align.append("center" if left and right else "right" if right else "left" if left else "")

            def cell(tag, k, c):
                style = f' style="text-align:{align[k]}"' if k < len(align) and align[k] else ""
                return f"<{tag}{style}>{md_inline(c, rel)}</{tag}>"

            rows = ["<tr>" + "".join(cell("th", k, c) for k, c in enumerate(head)) + "</tr>"]
            i += 2
            while i < n and lines[i].strip() and "|" in lines[i]:
                rows.append("<tr>" + "".join(cell("td", k, c) for k, c in enumerate(_md_cells(lines[i]))) + "</tr>")
                i += 1
            out.append('<div class="wide"><table>' + "".join(rows) + "</table></div>")
            continue
        if _ITEM.match(line):
            items = []
            while i < n:
                m = _ITEM.match(lines[i])
                if m:
                    items.append((len(m.group(1).expandtabs(4)), m.group(2)[0].isdigit(), m.group(3)))
                elif lines[i].strip() and lines[i][:1] in " \t":
                    items[-1] = items[-1][:2] + (items[-1][2] + " " + lines[i].strip(),)
                elif not lines[i].strip() and i + 1 < n and (_ITEM.match(lines[i + 1])
                                                            or lines[i + 1][:1] in " \t" and lines[i + 1].strip()):
                    pass
                else:
                    break
                i += 1
            pos = 0
            while pos < len(items):
                markup, pos = _md_list(items, pos, rel)
                out.append(markup)
            continue
        para = []
        while i < n and lines[i].strip() and (not para or not _starts_block(lines, i)):
            para.append(lines[i])
            i += 1
        rendered = []
        for k, p in enumerate(para):
            hard = p.endswith("  ") or p.endswith("\\")
            rendered.append(md_inline(p.strip().rstrip("\\"), rel) + ("<br>" if hard and k < len(para) - 1 else ""))
        out.append("<p>" + "\n".join(rendered) + "</p>")
    return "".join(out)


def markdown(text, rel="."):
    """A markdown note as HTML. `rel` is the note's folder under the root, for relative links."""
    return md_blocks(text.replace("\r\n", "\n").replace("\r", "\n").expandtabs(4).split("\n"), rel)


def stamp(root):
    """Latest mtime under root, so the page knows when to reload."""
    if os.path.isfile(root):
        return os.path.getmtime(root)
    latest = 0.0
    for dirpath, _, files in os.walk(root):
        for f in files:
            try:
                latest = max(latest, os.path.getmtime(os.path.join(dirpath, f)))
            except OSError:
                pass
    return latest


def folders(root):
    out = []
    for dirpath, _, files in os.walk(root):
        d = Path(dirpath)
        imgs = sorted(f for f in files if Path(f).suffix.lower() in IMG | VID)
        txts = sorted(f for f in files if Path(f).suffix.lower() in TXT)
        if imgs or txts:
            out.append((d.stat().st_mtime, d, imgs, txts))
    return sorted(out, reverse=True)


def sections(root, base):
    """HTML sections for every folder under `base` (inside `root`) that has images or notes."""
    parts = []
    for _, d, imgs, txts in folders(base):
        rel = d.relative_to(root).as_posix()
        url = lambda f: urllib.parse.quote(f"{rel}/{f}" if rel != "." else f)
        parts.append(f"<section><h2>{html.escape(rel)}</h2>")
        for t in txts:
            if Path(t).suffix.lower() == ".md":
                try:
                    note = (d / t).read_text(errors="replace")
                except OSError:
                    continue
                parts.append(f'<details open><summary>{html.escape(t)}</summary><div class="md">'
                             f'{markdown(note, rel)}<p class="src"><a href="/{url(t)}">open as a page</a>'
                             f' . <a href="/{url(t)}?raw=1">plain text</a></p></div></details>')
                continue
            try:
                body = (d / t).read_text(errors="replace")[:4000]
            except OSError:
                continue
            opened = "" if Path(t).suffix.lower() in {".csv", ".json"} else " open"
            parts.append(f"<details{opened}><summary>{html.escape(t)}</summary>"
                         f"<pre>{html.escape(body)}</pre></details>")
        parts.append('<div class="grid">')
        for f in imgs:
            if Path(f).suffix.lower() in VID:
                # Not inside the link: a tap on the controls would open the file instead.
                parts.append(f'<figure><video controls loop muted preload="metadata" '
                             f'src="/{url(f)}"></video><figcaption><a href="/{url(f)}" '
                             f'target="_blank">{html.escape(f)}</a></figcaption></figure>')
                continue
            parts.append(f'<figure><a href="/{url(f)}" target="_blank">'
                         f'<img loading="lazy" src="/{url(f)}"></a>'
                         f"<figcaption>{html.escape(f)}</figcaption></figure>")
        parts.append("</div></section>")
    return parts


def index(root):
    """The front page: each top-level folder, newest first, with how many images it holds."""
    rows = []
    for d in root.iterdir():
        try:
            if not d.is_dir() or d.name.startswith("."):
                continue
            n = sum(1 for _, _, fs in os.walk(d) for f in fs if Path(f).suffix.lower() in IMG | VID)
            rows.append((stamp(d) or d.stat().st_mtime, d.name, n))
        except OSError:
            continue
    parts = ['<table class="index"><tr><th>Folder</th><th>Images</th><th>Changed</th></tr>']
    for mtime, name, n in sorted(rows, reverse=True):
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime))
        parts.append(f'<tr><td><a href="/{urllib.parse.quote(name)}/">{html.escape(name)}</a></td>'
                     f"<td>{n}</td><td>{when}</td></tr>")
    parts.append("</table>")
    loose = sorted(f.name for f in root.iterdir() if f.is_file() and not f.name.startswith("."))
    if loose:
        parts.append("<h2>Files at the top</h2><ul>" + "".join(
            f'<li><a href="/{urllib.parse.quote(f)}">{html.escape(f)}</a></li>' for f in loose) + "</ul>")
    return parts


def page(root, base=None):
    if base is None:
        parts, where = index(root), str(root)
    else:
        parts, where = ['<p><a href="/">All folders</a></p>'] + sections(root, base), str(base)
    return shell("imgview", where, "".join(parts) or "<p>No images yet.</p>")


def md_page(root, f):
    """One markdown file as a page of its own."""
    rel = f.parent.relative_to(root).as_posix()
    text = f.read_text(errors="replace")
    heading = re.search(r"^\s{0,3}#\s+(.+?)\s*#*\s*$", text, re.M)
    title = re.sub(r"[`*_]", "", heading.group(1)) if heading else f.name
    here = urllib.parse.quote(f.relative_to(root).as_posix())
    up = "/" + urllib.parse.quote(rel) + "/" if rel != "." else "/"
    nav = (f'<p><a href="/">All folders</a> . <a href="{up}">{html.escape(rel)}</a> . '
           f'<a href="/{here}?raw=1">plain text</a></p>')
    return shell(title, str(f), f'{nav}<article class="md">{markdown(text, rel)}</article>')


def shell(title, where, body):
    return f"""<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<style>
body{{font:15px system-ui,sans-serif;margin:16px;background:#111;color:#ddd}}
h2{{font-size:16px;border-top:1px solid #444;padding-top:12px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:12px}}
figure{{margin:0}} img,video{{width:100%;background:#222}}
figcaption{{font-size:13px;color:#aaa}}
pre{{background:#1b1b1b;padding:8px;white-space:pre-wrap;font-size:13px}}
a{{color:#9cf}} #st{{color:#888;font-size:13px}}
table.index{{border-collapse:collapse}} .index td,.index th{{padding:6px 16px 6px 0;text-align:left}}
.md{{max-width:900px;line-height:1.55}}
.md h1,.md h2,.md h3,.md h4{{line-height:1.25}} .md h1{{font-size:26px}}
.md h2{{font-size:20px}} .md h3{{font-size:17px}} .md h4,.md h5,.md h6{{font-size:15px}}
.md code{{background:#1b1b1b;padding:1px 5px;border-radius:3px;font-size:13px}}
.md pre{{overflow-x:auto;white-space:pre}} .md pre code{{background:none;padding:0}}
.md img{{width:auto;max-width:100%}} .md hr{{border:0;border-top:1px solid #444}}
.md blockquote{{margin:12px 0;padding:2px 14px;border-left:3px solid #555;color:#bbb}}
.md .wide{{overflow-x:auto}} .md table{{border-collapse:collapse;margin:12px 0}}
.md th,.md td{{border:1px solid #444;padding:5px 10px;text-align:left;vertical-align:top}}
.md th{{background:#1b1b1b}} .md .src{{font-size:13px;color:#888}}
</style>
<p id="st">{html.escape(where)} . reloads when a file changes</p>
{body}
<script>
let s=null;
setInterval(async()=>{{try{{const r=await(await fetch('/_stamp?p='+encodeURIComponent(location.pathname))).json();
if(s!==null&&r!==s)location.reload();s=r;}}catch(e){{}}}},2000);
</script>"""


class Handler(SimpleHTTPRequestHandler):
    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        root = Path(self.directory)
        if path == "/":
            data = page(root).encode()
            ctype = "text/html; charset=utf-8"
        elif path.endswith("/") and (root / urllib.parse.unquote(path).strip("/")).is_dir():
            base = (root / urllib.parse.unquote(path).strip("/")).resolve()
            if root not in base.parents:
                self.send_error(404)
                return
            data = page(root, base).encode()
            ctype = "text/html; charset=utf-8"
        elif path in ("/favicon.svg", "/favicon.ico"):
            data = ICON.encode()
            ctype = "image/svg+xml"
        elif path == "/_stamp":
            # Only the folder on show: a change elsewhere in the root does not reload it.
            shown = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("p", ["/"])[0]
            base = (root / urllib.parse.unquote(shown).strip("/")).resolve()
            if base != root and (root not in base.parents or not (base.is_dir() or base.suffix.lower() == ".md")):
                base = root
            data = json.dumps(stamp(base)).encode()
            ctype = "application/json"
        elif path.lower().endswith(".md") and self.markdown_file(root, path):
            f = self.markdown_file(root, path)
            if urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("raw"):
                data = f.read_bytes()
                ctype = "text/plain; charset=utf-8"
            else:
                data = md_page(root, f).encode()
                ctype = "text/html; charset=utf-8"
        elif self.headers.get("Range", "").startswith("bytes="):
            return self.send_range(root, path)
        else:
            return super().do_GET()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    @staticmethod
    def markdown_file(root, path):
        """The .md file a URL names, or None when it is missing or outside the root."""
        f = (root / urllib.parse.unquote(path).lstrip("/")).resolve()
        return f if root in f.parents and f.is_file() else None

    def send_range(self, root, path):
        """One byte range of a file (206), which Safari needs to play a video and browsers to seek."""
        f = (root / urllib.parse.unquote(path).lstrip("/")).resolve()
        if root not in f.parents or not f.is_file():
            self.send_error(404)
            return
        size = f.stat().st_size
        first, _, last = self.headers["Range"][6:].split(",")[0].strip().partition("-")
        try:
            if first:
                start, end = int(first), int(last) if last else size - 1
            else:
                start, end = max(size - int(last), 0), size - 1
        except ValueError:
            return super().do_GET()
        end = min(end, size - 1)
        if start > end:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(f)))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with f.open("rb") as fh:
            fh.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = fh.read(min(left, 1 << 20))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=os.path.expanduser("~/scratch"))
    ap.add_argument("--port", type=int, default=8001)
    a = ap.parse_args()
    root = Path(a.root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    handler = lambda *x, **k: Handler(*x, directory=str(root), **k)
    print(f"serving {root} on http://0.0.0.0:{a.port}/")
    ThreadingHTTPServer(("0.0.0.0", a.port), handler).serve_forever()

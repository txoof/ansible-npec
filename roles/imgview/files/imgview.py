#!/usr/bin/env python3
"""Tiny image viewer: one folder per task, newest first, reloads when files change.

Installed on the controller by roles/imgview as the one scratch viewer for every agent
(docs/12-scratch-viewer.md). Not part of npec-camera-rig. Stdlib only.

    python3 imgview.py [ROOT] [--port 8001]

The front page lists the top-level folders of ROOT, newest first, and any loose files. Each
folder's page, /<folder>/, shows every subfolder in it as one section, newest first. Videos
(.mp4, .webm) are shown as players beside the images. Any notes.txt,
*.txt or *.json in a folder is shown above its images (the prompt, points, etc). A file is always
at /<folder>/<file>.
"""
import argparse
import html
import json
import os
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


def stamp(root):
    """Latest mtime under root, so the page knows when to reload."""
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
    body = "".join(parts) or "<p>No images yet.</p>"
    return f"""<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>imgview</title>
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
            base = (root / shown.strip("/")).resolve()
            if base != root and (root not in base.parents or not base.is_dir()):
                base = root
            data = json.dumps(stamp(base)).encode()
            ctype = "application/json"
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

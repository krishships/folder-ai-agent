"""tools.py - what the agent can DO on the server: shell, files, web reading, notes.

Everything here is only reachable with the secret OWNER_TOKEN (checked in app.py).
Files live in DATA/workspace, notes in DATA/notes.
"""
import html.parser, ipaddress, json, os, re, shutil, socket, subprocess, time, urllib.parse, urllib.request

DATA = os.environ.get("DATA_DIR", "data")
WORK = os.path.abspath(os.path.join(DATA, "workspace"))
NOTES = os.path.abspath(os.path.join(DATA, "notes"))
MAX_READ = 200_000          # bytes returned by read
MAX_UPLOAD = 8_000_000      # bytes per uploaded file
MAX_OUT = 20_000            # chars of shell output returned
SECRET_ENV = ("OWNER_TOKEN", "GITHUB_TOKEN")
os.makedirs(WORK, exist_ok=True)
os.makedirs(NOTES, exist_ok=True)

# The shell must NOT run as the same user as the server, or it could read the server's secrets
# (GITHUB_TOKEN, OWNER_TOKEN) from /proc/<pid>/environ. When we are root we run it as "nobody".
NOBODY = 65534
ISOLATED = hasattr(os, "geteuid") and os.geteuid() == 0


def fix_owner(root=None):
    """Make the workspace belong to the unprivileged user so the shell can use it."""
    if not ISOLATED:
        return
    root = root or WORK
    for d, dirs, files in os.walk(root):
        for n in [d] + [os.path.join(d, x) for x in dirs + files]:
            try: os.chown(n, NOBODY, NOBODY)
            except OSError: pass


fix_owner()


class ToolError(Exception):
    pass


CWD = WORK                  # the terminal's current folder; it persists between commands
BIN = os.path.abspath(os.path.join(DATA, "bin"))
os.makedirs(BIN, exist_ok=True)
MARK = "__CWD__:"


def _inside(p):
    return p == WORK or p.startswith(WORK + os.sep)


def _cwd():
    global CWD
    if not _inside(CWD) or not os.path.isdir(CWD):
        CWD = WORK
    return CWD


def safe(rel):
    """Resolve a path inside the workspace (relative paths start at the terminal's folder)."""
    rel = rel or "."
    base = WORK if rel[:1] in "/\\" else _cwd()
    p = os.path.abspath(os.path.join(base, rel.lstrip("/\\")))
    if p != WORK and not p.startswith(WORK + os.sep):
        raise ToolError("path outside workspace")
    return p


def run(cmd, timeout=30):
    """Run a shell command. The folder you cd into is kept for the next command. Secrets are removed."""
    global CWD
    timeout = max(1, min(float(timeout or 30), 300))
    env = {k: v for k, v in os.environ.items() if k not in SECRET_ENV}
    env["HOME"] = WORK
    env["PATH"] = BIN + os.pathsep + env.get("PATH", "/usr/local/bin:/usr/bin:/bin")
    script = "%s\n__ec=$?\necho\necho '%s'\"$PWD\"\nexit $__ec" % (cmd, MARK)
    try:
        extra = {"user": NOBODY, "group": NOBODY, "extra_groups": []} if ISOLATED else {}
        r = subprocess.run(["bash", "-c", script], cwd=_cwd(), env=env, capture_output=True,
                           text=True, timeout=timeout, errors="replace", stdin=subprocess.DEVNULL, **extra)
        out = r.stdout
        k = out.rfind(MARK)
        if k >= 0:
            newdir = out[k + len(MARK):].strip().strip("'\"")
            out = out[:k].rstrip("\n") + "\n"
            if os.path.isdir(newdir) and _inside(os.path.abspath(newdir)):
                CWD = os.path.abspath(newdir)
        out = out + (("\n[stderr]\n" + r.stderr) if r.stderr else "")
        rel = os.path.relpath(_cwd(), WORK)
        return {"code": r.returncode, "out": out[-MAX_OUT:], "cwd": "/" if rel == "." else "/" + rel}
    except subprocess.TimeoutExpired:
        return {"code": -1, "out": "timed out after %ss (use a smaller step or a larger timeout)" % timeout, "cwd": "/"}


def listdir(rel="."):
    p = safe(rel)
    if not os.path.isdir(p):
        raise ToolError("not a folder")
    items = []
    for n in sorted(os.listdir(p)):
        fp = os.path.join(p, n)
        items.append({"name": n, "dir": os.path.isdir(fp),
                      "size": 0 if os.path.isdir(fp) else os.path.getsize(fp)})
    return items


def read(rel):
    p = safe(rel)
    if not os.path.isfile(p):
        raise ToolError("no such file")
    with open(p, "rb") as f:
        data = f.read(MAX_READ + 1)
    return data[:MAX_READ].decode("utf-8", "replace") + ("\n[truncated]" if len(data) > MAX_READ else "")


def write(rel, content, binary=False):
    p = safe(rel)
    if p == WORK:
        raise ToolError("need a file name")
    if len(content) > MAX_UPLOAD * 1.4:
        raise ToolError("file too large")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb" if binary else "w", **({} if binary else {"encoding": "utf-8"})) as f:
        f.write(content)
    fix_owner()
    return {"path": os.path.relpath(p, WORK), "bytes": os.path.getsize(p)}


def delete(rel):
    p = safe(rel)
    if p == WORK:
        raise ToolError("refusing to delete workspace root")
    if os.path.isdir(p):
        shutil.rmtree(p)
    elif os.path.exists(p):
        os.remove(p)
    return {"deleted": rel}


# ---------- reading the web ----------
class _Text(html.parser.HTMLParser):
    SKIP = {"script", "style", "nav", "footer", "header", "aside", "form", "noscript", "svg"}

    def __init__(self):
        super().__init__(); self.out, self.skip, self.title, self._t = [], 0, "", False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP: self.skip += 1
        if tag == "title": self._t = True
        if tag in ("p", "br", "li", "h1", "h2", "h3", "h4", "pre", "tr", "div"): self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip: self.skip -= 1
        if tag == "title": self._t = False

    def handle_data(self, d):
        if self._t: self.title += d
        elif not self.skip: self.out.append(d)


def _check_public(url):
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ToolError("only http(s) links")
    for info in socket.getaddrinfo(u.hostname, None):
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ToolError("refusing to fetch a private address")


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    """Re-check every redirect target, so a public page cannot bounce us to an internal address."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_public(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, limit=8000):
    """Download a page and return {title, text}. Blocks private/internal addresses."""
    _check_public(url)
    req = urllib.request.Request(url, headers={"User-Agent": "folder-ai-reader/1.0"})
    with urllib.request.build_opener(_SafeRedirect).open(req, timeout=20) as r:
        raw = r.read(1_500_000)
        ctype = r.headers.get("Content-Type", "")
    txt = raw.decode("utf-8", "replace")
    if "html" in ctype or txt.lstrip().startswith("<"):
        p = _Text(); p.feed(txt)
        title, txt = p.title.strip(), "".join(p.out)
    else:
        title = url
    txt = re.sub(r"[ \t]+", " ", txt)
    txt = re.sub(r"\n\s*\n+", "\n\n", txt).strip()
    return {"title": title or url, "url": url, "text": txt[:limit], "truncated": len(txt) > limit}


# ---------- notes: what the agent has understood and wants to remember ----------
def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60] or "note"


def note_save(title, text, source=""):
    title, text = str(title).strip()[:120], str(text).strip()[:4000]
    if not title or not text:
        raise ToolError("need title and text")
    path = os.path.join(NOTES, _slug(title) + ".md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("# %s\n%s\n\n%s\n" % (title, ("source: " + source) if source else "", text))
    return {"saved": os.path.basename(path)}


def _tokens(s):
    return re.findall(r"[a-z0-9_]{2,}", s.lower())


def note_search(q, k=3):
    qt = set(_tokens(q))
    if not qt:
        return []
    scored = []
    for n in os.listdir(NOTES):
        if not n.endswith(".md"):
            continue
        body = open(os.path.join(NOTES, n), encoding="utf-8", errors="ignore").read()
        toks = _tokens(body)
        if not toks:
            continue
        hit = sum(1 for t in toks if t in qt)
        title_hit = sum(2 for t in _tokens(body.split("\n", 1)[0]) if t in qt)
        score = (hit + title_hit) / (len(toks) ** 0.5)
        if hit or title_hit:
            scored.append((score, n, body))
    scored.sort(reverse=True)
    return [{"name": n, "text": b[:1500]} for _, n, b in scored[:k]]


def notes_list():
    return sorted(n for n in os.listdir(NOTES) if n.endswith(".md"))


def notes_bundle():
    return {n: open(os.path.join(NOTES, n), encoding="utf-8").read() for n in notes_list()}


def notes_restore(d):
    for n, body in d.items():
        if re.fullmatch(r"[a-z0-9\-]+\.md", n):
            open(os.path.join(NOTES, n), "w", encoding="utf-8").write(body)


# ================= extra tools (one entry point: call(d) -> used by POST /tool) =================
import html as _html, struct, threading, zipfile, zlib

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) folder-ai/2.0"}


def _open(url, timeout=25, data=None):
    _check_public(url)
    req = urllib.request.Request(url, data=data, headers=UA)
    return urllib.request.build_opener(_SafeRedirect).open(req, timeout=timeout)


def _strip(t):
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", "", t))).strip()


def web_search(q, n=6):
    """DuckDuckGo (no key). Returns [{title,url,snippet}]."""
    q = str(q).strip()
    if not q:
        raise ToolError("need q")
    with _open("https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(q)) as r:
        page = r.read(600_000).decode("utf-8", "replace")
    links = re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', page, re.S)
    snips = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', page, re.S)
    out = []
    for i, (href, title) in enumerate(links):
        if href.startswith("//"): href = "https:" + href
        u = urllib.parse.urlparse(href)
        if "uddg" in urllib.parse.parse_qs(u.query):
            href = urllib.parse.parse_qs(u.query)["uddg"][0]
        if not href.startswith("http"): continue
        out.append({"title": _strip(title), "url": href, "snippet": _strip(snips[i]) if i < len(snips) else ""})
        if len(out) >= int(n): break
    if not out:
        raise ToolError("no results (search engine may be blocking this server; try fetch on a known URL)")
    return out


def research(q, n=4, per=1800):
    """Search, read the top pages, return excerpts with sources, and save a note."""
    res, parts, srcs = web_search(q, 8), [], []
    for r in res:
        if len(srcs) >= int(n): break
        try:
            pg = fetch(r["url"], int(per))
        except Exception:
            continue
        if len(pg["text"]) < 200: continue
        srcs.append(r["url"])
        parts.append("## %s\n%s\n%s" % (pg["title"][:100], r["url"], pg["text"]))
    if not parts:
        return {"text": "Search worked but no page could be read.", "results": res}
    body = "\n\n".join(parts)
    try: note_save("Research: " + str(q)[:80], body[:3900], ", ".join(srcs))
    except Exception: pass
    return {"text": body, "sources": srcs, "tip": "Summarize in your own words and cite the sources."}


def download(url, path, limit=25_000_000):
    with _open(url, 60) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ToolError("file bigger than %d MB" % (limit // 1_000_000))
    return write(path, data, binary=True)


def screenshot(url, path="shot.png"):
    _check_public(url)
    try:                                   # best: a real browser, if this server has playwright
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 800})
            pg.goto(url, timeout=30000); pg.screenshot(path=safe(path)); b.close()
        fix_owner(); return {"path": path, "via": "playwright"}
    except ImportError:
        pass
    r = download("https://image.thum.io/get/width/1280/" + url, path)   # free third-party fallback
    r["via"] = "thum.io"; return r


def image_gen(prompt, path="image.png", w=768, h=768):
    """AI image from the free Pollinations service (third party, no key)."""
    u = "https://image.pollinations.ai/prompt/%s?width=%d&height=%d&nologo=true" % (
        urllib.parse.quote(str(prompt)[:500]), min(int(w), 1536), min(int(h), 1536))
    return download(u, path, 12_000_000)


def zip_make(paths, out="archive.zip"):
    out_p = safe(out)
    if isinstance(paths, str): paths = [paths]
    with zipfile.ZipFile(out_p, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in paths:
            p = safe(rel)
            if os.path.isdir(p):
                for d, _, fs in os.walk(p):
                    for f in fs:
                        fp = os.path.join(d, f)
                        if fp != out_p: z.write(fp, os.path.relpath(fp, WORK))
            elif os.path.isfile(p):
                z.write(p, os.path.relpath(p, WORK))
            else:
                raise ToolError("no such path: " + str(rel))
    fix_owner(); return {"path": out, "bytes": os.path.getsize(out_p)}


def unzip(path, dest="."):
    d = safe(dest); n = 0
    with zipfile.ZipFile(safe(path)) as z:
        for m in z.infolist():
            t = os.path.abspath(os.path.join(d, m.filename))
            if not _inside(t): raise ToolError("unsafe path in zip")
        z.extractall(d); n = len(z.namelist())
    fix_owner(); return {"extracted": n, "to": dest}


def pdf_make(path, text, title=""):
    p = safe(path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    text = (title + "\n\n" if title else "") + str(text)
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        c = canvas.Canvas(p, pagesize=A4); y = 800
        for line in sum([re.findall(r".{1,95}(?:\s|$)|.+", l) or [""] for l in text.split("\n")], []):
            if y < 50: c.showPage(); y = 800
            c.setFont("Helvetica", 10); c.drawString(50, y, line.rstrip()); y -= 14
        c.save()
    except ImportError:                    # tiny built-in PDF writer
        lines = sum([re.findall(r".{1,95}(?:\s|$)|.+", l) or [""] for l in text.split("\n")], [])
        pages = [lines[i:i + 52] for i in range(0, len(lines), 52)] or [[""]]
        objs = ["<</Type/Catalog/Pages 2 0 R>>", None, "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
        kids = []
        for pg in pages:
            esc = lambda s: s.encode("latin-1", "replace").decode("latin-1").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            stream = "BT /F1 10 Tf 50 800 Td 14 TL " + " ".join("(%s) '" % esc(l.rstrip()) for l in pg) + " ET"
            objs.append("<</Length %d>>\nstream\n%s\nendstream" % (len(stream), stream))
            objs.append("<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Resources<</Font<</F1 3 0 R>>>>/Contents %d 0 R>>" % (len(objs) - 0))
            kids.append(len(objs))
        objs[1] = "<</Type/Pages/Kids[%s]/Count %d>>" % (" ".join("%d 0 R" % k for k in kids), len(kids))
        buf, offs = b"%PDF-1.4\n", []
        for i, o in enumerate(objs, 1):
            offs.append(len(buf)); buf += ("%d 0 obj\n%s\nendobj\n" % (i, o)).encode("latin-1", "replace")
        x = len(buf)
        buf += ("xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + "".join("%010d 00000 n \n" % o for o in offs)
                + "trailer\n<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, x)).encode()
        open(p, "wb").write(buf)
    fix_owner(); return {"path": path, "bytes": os.path.getsize(p)}


def office_make(path, content):
    """.docx from text ('# Heading' lines allowed) or .xlsx from rows (list of lists, or CSV text)."""
    p = safe(path); os.makedirs(os.path.dirname(p), exist_ok=True)
    if p.endswith(".docx"):
        try: import docx
        except ImportError: raise ToolError("python-docx not installed on server (add python-docx to requirements.txt)")
        d = docx.Document()
        for l in str(content).split("\n"):
            m = re.match(r"(#{1,3})\s+(.*)", l)
            d.add_heading(m.group(2), len(m.group(1))) if m else d.add_paragraph(l)
        d.save(p)
    elif p.endswith(".xlsx"):
        try: import openpyxl
        except ImportError: raise ToolError("openpyxl not installed on server (add openpyxl to requirements.txt)")
        rows = content if isinstance(content, list) else [r.split(",") for r in str(content).strip().split("\n")]
        wb = openpyxl.Workbook(); ws = wb.active
        for r in rows: ws.append(list(r))
        wb.save(p)
    else:
        raise ToolError("use a .docx or .xlsx file name")
    fix_owner(); return {"path": path, "bytes": os.path.getsize(p)}


def _png(path, w, h, rgba):
    raw = b"".join(b"\x00" + bytes(rgba[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    png = b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + ch(b"IDAT", zlib.compress(raw, 9)) + ch(b"IEND", b"")
    p = safe(path); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "wb").write(png); fix_owner()
    return {"path": path, "bytes": len(png), "size": "%dx%d" % (w, h)}


def pixel_art(path, rows, palette, scale=16):
    """rows: lines of characters; palette: {"a":"#ff0000"}; '.' or ' ' = transparent."""
    rows = rows.split("\n") if isinstance(rows, str) else list(rows)
    rows = [r for r in rows if r != ""]
    if not rows or not isinstance(palette, dict): raise ToolError("need rows and palette")
    scale = max(1, min(int(scale), 64)); gw = max(len(r) for r in rows); gh = len(rows)
    if gw * scale > 2048 or gh * scale > 2048: raise ToolError("image too big; lower scale")
    col = {}
    for k, v in palette.items():
        v = str(v).lstrip("#")
        if len(v) == 6: col[k] = (int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16), 255)
    W, H = gw * scale, gh * scale; buf = bytearray(W * H * 4)
    for y, r in enumerate(rows):
        for x, c in enumerate(r):
            px = col.get(c)
            if not px: continue
            for dy in range(scale):
                o = ((y * scale + dy) * W + x * scale) * 4
                buf[o:o + scale * 4] = bytes(px) * scale
    return _png(path, W, H, buf)


_godot = {"state": "not installed"}
GODOT_VER = os.environ.get("GODOT_VERSION", "4.3-stable")


def _godot_job():
    try:
        _godot["state"] = "downloading"
        zname = "Godot_v%s_linux.x86_64" % GODOT_VER
        url = "https://github.com/godotengine/godot/releases/download/%s/%s.zip" % (GODOT_VER, zname)
        with _open(url, 300) as r: data = r.read(150_000_000)
        zp = os.path.join(BIN, "godot.zip"); open(zp, "wb").write(data)
        with zipfile.ZipFile(zp) as z: z.extract(zname, BIN)
        dst = os.path.join(BIN, "godot")
        os.replace(os.path.join(BIN, zname), dst); os.chmod(dst, 0o755); os.remove(zp)
        _godot["state"] = "installed: run `godot --headless --version`"
    except Exception as e:
        _godot["state"] = "failed: %s: %s" % (type(e).__name__, e)


def godot_install():
    if os.path.exists(os.path.join(BIN, "godot")): return {"state": "already installed"}
    if _godot["state"] == "downloading": return _godot
    threading.Thread(target=_godot_job, daemon=True).start()
    return {"state": "started in background; call godot_status in ~1 minute"}


def call(d):
    """Dispatcher for POST /tool. d = {"tool": name, ...args}."""
    t = d.get("tool")
    if t == "search": return web_search(d.get("q", ""), d.get("n", 6))
    if t == "research": return research(d.get("q", ""), d.get("n", 4))
    if t == "download": return download(d["url"], d["path"])
    if t == "screenshot": return screenshot(d["url"], d.get("path", "shot.png"))
    if t == "image": return image_gen(d["prompt"], d.get("path", "image.png"), d.get("w", 768), d.get("h", 768))
    if t == "zip": return zip_make(d["paths"], d.get("out", "archive.zip"))
    if t == "unzip": return unzip(d["path"], d.get("dest", "."))
    if t == "pdf": return pdf_make(d["path"], d.get("text", ""), d.get("title", ""))
    if t == "office": return office_make(d["path"], d.get("content", ""))
    if t == "pixel": return pixel_art(d["path"], d["rows"], d["palette"], d.get("scale", 16))
    if t == "godot_install": return godot_install()
    if t == "godot_status": return {"state": _godot["state"], "installed": os.path.exists(os.path.join(BIN, "godot"))}
    raise ToolError("unknown tool: %s" % t)

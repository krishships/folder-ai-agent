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


def safe(rel):
    """Resolve a user path inside the workspace; refuse anything that escapes it."""
    rel = (rel or ".").lstrip("/\\")
    p = os.path.abspath(os.path.join(WORK, rel))
    if p != WORK and not p.startswith(WORK + os.sep):
        raise ToolError("path outside workspace")
    return p


def run(cmd, timeout=30):
    """Run a shell command with cwd=workspace and secrets removed from the environment."""
    timeout = max(1, min(float(timeout or 30), 120))
    env = {k: v for k, v in os.environ.items() if k not in SECRET_ENV}
    env["HOME"] = WORK
    try:
        extra = {"user": NOBODY, "group": NOBODY, "extra_groups": []} if ISOLATED else {}
        r = subprocess.run(["bash", "-lc", cmd], cwd=WORK, env=env, capture_output=True,
                           text=True, timeout=timeout, errors="replace", **extra)
        out = (r.stdout + (("\n[stderr]\n" + r.stderr) if r.stderr else ""))
        return {"code": r.returncode, "out": out[-MAX_OUT:]}
    except subprocess.TimeoutExpired:
        return {"code": -1, "out": "timed out after %ss" % timeout}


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

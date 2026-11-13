"""
app.py - private live-training server for Render (stdlib + numpy).

What it does
  * Keeps training your from-scratch model in the background, forever.
  * Learns ONLY from chats sent with your secret OWNER_TOKEN (you connect the
    website with /connect URL TOKEN). Nobody else can send or read anything.
  * /health is public so an uptime pinger can keep the free server awake.
  * Free Render wipes its disk on restart, so it pushes model/model.npz to your
    GitHub repo every few hours and pulls it back on start.

Env vars (set in Render):
  OWNER_TOKEN    secret you invent (long random text)        [required]
  GITHUB_REPO    "yourname/yourrepo"                          [required]
  GITHUB_TOKEN   fine-grained token, Contents: read+write     [required]
  AGENT_REPO     PRIVATE repo for agent notes/files backup (defaults to CHATS_REPO; no backup if unset)
  CHATS_REPO     optional PRIVATE repo "yourname/private" to back up your chats
  TRAIN_SECONDS  length of each training round (default 600)
  PUSH_EVERY     seconds between GitHub saves (default 21600 = 6h)
  SHARED_PASS    password for SHARED learning (optional). People who know it can teach the
                 AI and benefit from what others taught. Never put it in a public file.
"""
import base64, hmac, io, json, os, subprocess, sys, threading, time, urllib.parse, urllib.request, zipfile
os.umask(0o077)   # everything the server creates is private
import tools
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

OWNER = os.environ.get("OWNER_TOKEN", "")
REPO = os.environ.get("GITHUB_REPO", "")
GH = os.environ.get("GITHUB_TOKEN", "")
CHATS_REPO = os.environ.get("CHATS_REPO", "")
AGENT_REPO = os.environ.get("AGENT_REPO", "") or CHATS_REPO   # must be PRIVATE
TRAIN_SECONDS = os.environ.get("TRAIN_SECONDS", "600")
PUSH_EVERY = float(os.environ.get("PUSH_EVERY", 21600))
DATA = os.environ.get("DATA_DIR", "data")
BRAIN, MODEL = os.path.join(DATA, "brain"), os.path.join(DATA, "model")
CHATS = os.path.join(DATA, "owner_chats.md")
MAX_CHAT, MAX_FILE = 2000, 2_000_000
SHARED_PASS = os.environ.get("SHARED_PASS", "")
SHARED_FILE = os.path.join(DATA, "shared.json")
CHATS_JSON = os.path.join(DATA, "chats.json")   # website chat history (backed up to AGENT_REPO)
shared = {"items": [], "next": 1, "fails": {}, "teach": {}}
lock = threading.Lock()
state = {"last_train": 0, "last_push": 0, "rounds": 0, "note": "starting"}


def gh(url, data=None, method=None, accept="application/vnd.github+json"):
    h = {"Authorization": "Bearer " + GH, "Accept": accept, "User-Agent": "folder-ai-server"}
    if data is not None:
        data = json.dumps(data).encode()
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def pull_repo():
    """Download brain/, model/model.npz and train.py (from ai_bundle.zip) from GitHub."""
    os.makedirs(BRAIN, exist_ok=True); os.makedirs(MODEL, exist_ok=True)
    if not (REPO and GH):
        state["note"] = "no GitHub settings; using local files only"; return
    z = zipfile.ZipFile(io.BytesIO(gh(f"https://api.github.com/repos/{REPO}/zipball")))
    for info in z.infolist():
        rel = info.filename.split("/", 1)[-1]
        if info.is_dir() or info.file_size > MAX_FILE * 5:
            continue
        if rel.startswith("brain/") and rel.lower().endswith((".txt", ".md")):
            dst = os.path.join(DATA, rel)
        elif rel == "model/model.npz":
            dst = os.path.join(MODEL, "model.npz")
        elif rel == "ai_bundle.zip":
            inner = zipfile.ZipFile(io.BytesIO(z.read(info)))
            if "train.py" in inner.namelist():
                open(os.path.join(DATA, "train.py"), "wb").write(inner.read("train.py"))
            continue
        else:
            continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(z.read(info))
    if CHATS_REPO:
        try:
            raw = gh(f"https://api.github.com/repos/{CHATS_REPO}/contents/owner_chats.md",
                     accept="application/vnd.github.raw")
            open(CHATS, "wb").write(raw)
        except Exception as e:
            print("no saved chats yet:", e)


def push(repo, path, content, msg):
    url = f"https://api.github.com/repos/{repo}/contents/{path}"
    body = {"message": msg + " [skip ci]", "content": base64.b64encode(content).decode()}
    try:
        body["sha"] = json.loads(gh(url))["sha"]
    except Exception:
        pass
    gh(url, body, "PUT")


def train_forever():
    try:
        pull_repo()
    except Exception as e:
        state["note"] = "pull failed: %s" % e; print(state["note"])
    script = os.path.join(DATA, "train.py")
    if not os.path.exists(script):
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "train.py")
    while True:
        try:
            with lock:
                chats = open(CHATS, encoding="utf-8").read() if os.path.exists(CHATS) else ""
            os.makedirs(os.path.join(BRAIN, "owner"), exist_ok=True)
            open(os.path.join(BRAIN, "owner", "chats.md"), "w", encoding="utf-8").write(chats)
            state["note"] = "training"
            env = dict(os.environ, TRAIN_SECONDS=str(TRAIN_SECONDS))
            out = subprocess.run([sys.executable, script, BRAIN, MODEL], env=env,
                                 capture_output=True, text=True, timeout=float(TRAIN_SECONDS) + 600)
            print(out.stdout[-400:], out.stderr[-400:])
            state["last_train"] = time.time(); state["rounds"] += 1
            state["note"] = "idle"
            npz = os.path.join(MODEL, "model.npz")
            if GH and REPO and os.path.exists(npz) and time.time() - state["last_push"] > PUSH_EVERY:
                push(REPO, "model/model.npz", open(npz, "rb").read(), "Server: save model")
                if CHATS_REPO and chats:
                    push(CHATS_REPO, "owner_chats.md", chats.encode(), "Server: save chats")
                state["last_push"] = time.time()
        except Exception as e:
            state["note"] = "error: %s" % e; print(state["note"])
        time.sleep(30)


def persist_forever():
    """Free Render wipes its disk: restore notes/workspace from GitHub at start, save them regularly."""
    if not (AGENT_REPO and GH):
        print("agent backup is OFF: set AGENT_REPO to a PRIVATE repo to keep notes/files across restarts")
        return
    try:
        if json.loads(gh(f"https://api.github.com/repos/{AGENT_REPO}")).get("private") is not True:
            print("agent backup REFUSED: %s is not a private repo" % AGENT_REPO); return
    except Exception as e:
        print("agent backup OFF: cannot check %s (%s)" % (AGENT_REPO, e)); return
    try:
        rawc = gh(f"https://api.github.com/repos/{AGENT_REPO}/contents/agent/chats.json", accept="application/vnd.github.raw")
        os.makedirs(DATA, exist_ok=True); open(CHATS_JSON, "wb").write(rawc)
    except Exception as e:
        print("no saved website chats yet:", e)
    try:
        raw = gh(f"https://api.github.com/repos/{AGENT_REPO}/contents/agent/notes.json", accept="application/vnd.github.raw")
        tools.notes_restore(json.loads(raw))
        try:
            rawsh = gh(f"https://api.github.com/repos/{AGENT_REPO}/contents/agent/shared.json", accept="application/vnd.github.raw")
            os.makedirs(DATA, exist_ok=True); open(SHARED_FILE, "wb").write(rawsh); shared_load()
        except Exception:
            pass
        raw = gh(f"https://api.github.com/repos/{AGENT_REPO}/contents/agent/workspace.zip", accept="application/vnd.github.raw")
        zipfile.ZipFile(io.BytesIO(raw)).extractall(tools.WORK)
        tools.fix_owner()
    except Exception as e:
        print("nothing to restore yet:", e)
    last = ""
    while True:
        time.sleep(min(PUSH_EVERY, 900))
        try:
            nb = json.dumps(tools.notes_bundle(), ensure_ascii=False)
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for root, _, names in os.walk(tools.WORK):
                    for n in names:
                        fp = os.path.join(root, n)
                        if os.path.getsize(fp) < 1_000_000:
                            z.write(fp, os.path.relpath(fp, tools.WORK))
            wz = buf.getvalue()
            shj = open(SHARED_FILE, "rb").read() if os.path.exists(SHARED_FILE) else b""
            chj = open(CHATS_JSON, "rb").read() if os.path.exists(CHATS_JSON) else b""
            sig = nb + str(len(wz)) + str(len(shj)) + str(hash(chj))
            if sig != last and len(wz) < 20_000_000:
                push(AGENT_REPO, "agent/notes.json", nb.encode(), "Agent: save notes")
                push(AGENT_REPO, "agent/workspace.zip", wz, "Agent: save workspace")
                if shj:
                    push(AGENT_REPO, "agent/shared.json", shj, "Agent: save shared knowledge")
                if chj:
                    push(AGENT_REPO, "agent/chats.json", chj, "Agent: save chats")
                last = sig
        except Exception as e:
            print("persist failed:", e)


import re as _re


def shared_load():
    try:
        d = json.load(open(SHARED_FILE, encoding="utf-8"))
        shared["items"], shared["next"] = d.get("items", []), d.get("next", 1)
    except Exception:
        pass


def shared_save():
    os.makedirs(DATA, exist_ok=True)
    json.dump({"items": shared["items"], "next": shared["next"]}, open(SHARED_FILE, "w", encoding="utf-8"), ensure_ascii=False)


def _clean(t, n):
    t = _re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(t)).strip()
    return t[:n]


def shared_search(q, n=3):
    qt = set(_re.findall(r"[a-z0-9_.]{3,}", q.lower()))
    scored = []
    for it in shared["items"]:
        words = set(_re.findall(r"[a-z0-9_.]{3,}", (it["title"] + " " + it["text"]).lower()))
        sc = len(qt & words)
        if sc >= 2:
            scored.append((sc, it))
    scored.sort(key=lambda x: -x[0])
    return [{"id": it["id"], "title": it["title"], "text": it["text"]} for _, it in scored[:n]]


def shared_teach(ip, title, text):
    title, text = _clean(title, 80) or "Shared tip", _clean(text, 1500)
    if len(text) < 10:
        raise tools.ToolError("text too short")
    now = time.time()
    hist = [t for t in shared["teach"].get(ip, []) if now - t < 3600]
    if len(hist) >= 20:
        raise tools.ToolError("teaching limit reached (20 per hour)")
    with lock:
        if any(it["text"] == text for it in shared["items"]):
            return {"ok": True, "duplicate": True}
        shared["items"].append({"id": shared["next"], "title": title, "text": text, "t": int(now)})
        shared["next"] += 1
        shared["items"] = shared["items"][-500:]
        hist.append(now); shared["teach"][ip] = hist
        shared_save()
    return {"ok": True, "count": len(shared["items"])}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, X-Shared-Pass")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")

    def send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(code); self.cors()
        self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def authed(self):
        got = self.headers.get("Authorization", "")
        return bool(OWNER) and hmac.compare_digest(got, "Bearer " + OWNER)

    def ip(self):
        return self.headers.get("X-Forwarded-For", "").split(",")[0].strip() or self.client_address[0]

    def shared_gate(self):
        """True = request was rejected (response already sent)."""
        if not SHARED_PASS:
            self.send(503, '{"error":"shared learning is not enabled on this server"}'); return True
        ip = self.ip(); fails, since = shared["fails"].get(ip, (0, 0))
        if fails >= 8 and time.time() - since < 900:
            self.send(429, '{"error":"too many wrong passwords; wait 15 minutes"}'); return True
        got = self.headers.get("X-Shared-Pass", "")
        if not hmac.compare_digest(got.encode(), SHARED_PASS.encode()):
            shared["fails"][ip] = (fails + 1, time.time())
            self.send(401, '{"error":"wrong shared password"}'); return True
        shared["fails"].pop(ip, None)
        return False

    def shared_get(self):
        if self.shared_gate():
            return
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if u.path == "/shared/search":
            return self.send(200, json.dumps(shared_search(q.get("q", "")[:300])))
        if u.path == "/shared/list":
            return self.send(200, json.dumps([{"id": i["id"], "title": i["title"]} for i in shared["items"][-100:]]))
        self.send(404, '{"error":"not found"}')

    def shared_post(self):
        if self.shared_gate():
            return
        try:
            if self.path == "/shared/teach":
                d = self.body(8_000)
                return self.send(200, json.dumps(shared_teach(self.ip(), d.get("title", ""), d.get("text", ""))))
        except tools.ToolError as e:
            return self.send(400, json.dumps({"error": str(e)}))
        except (KeyError, ValueError):
            return self.send(400, '{"error":"bad request"}')
        self.send(404, '{"error":"not found"}')

    def do_HEAD(self):
        # uptime pingers often use HEAD; answer /health without a body
        if self.path == "/health":
            self.send_response(200); self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", "2"); self.end_headers()
        else:
            self.send_response(401); self.send_header("Content-Length", "0"); self.end_headers()

    def do_OPTIONS(self):
        self.send(204, b"")

    def body(self, limit):
        n = int(self.headers.get("Content-Length", 0))
        if n > limit:
            raise tools.ToolError("request too large")
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        if self.path == "/health":
            return self.send(200, "ok", "text/plain")
        if self.path.startswith("/shared/"):
            return self.shared_get()
        if not self.authed():
            return self.send(401, '{"error":"unauthorized"}')
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        try:
            if u.path == "/status":
                m = {}
                try: m = json.load(open(os.path.join(MODEL, "model.json")))
                except Exception: pass
                return self.send(200, json.dumps({"steps": m.get("steps"), "val_loss": m.get("val_loss"),
                                 "chars": m.get("chars"), "notes": len(tools.notes_list()), "isolated": tools.ISOLATED, **state}))
            if u.path == "/model.json":
                try: return self.send(200, open(os.path.join(MODEL, "model.json"), "rb").read())
                except Exception: return self.send(404, '{"error":"no model yet"}')
            if u.path == "/fs/list":
                return self.send(200, json.dumps(tools.listdir(q.get("path", "."))))
            if u.path == "/fs/read":
                return self.send(200, json.dumps({"text": tools.read(q.get("path", ""))}))
            if u.path == "/fs/download":
                p = tools.safe(q.get("path", ""))
                if not os.path.isfile(p):
                    return self.send(404, '{"error":"no such file"}')
                return self.send(200, open(p, "rb").read(), "application/octet-stream")
            if u.path == "/chats/load":
                try: return self.send(200, open(CHATS_JSON, "rb").read())
                except Exception: return self.send(200, '{"chats":[]}')
            if u.path == "/notes/search":
                return self.send(200, json.dumps(tools.note_search(q.get("q", ""))))
            if u.path == "/notes/list":
                return self.send(200, json.dumps(tools.notes_list()))
        except tools.ToolError as e:
            return self.send(400, json.dumps({"error": str(e)}))
        except Exception as e:
            return self.send(500, json.dumps({"error": "%s: %s" % (type(e).__name__, e)}))
        self.send(404, '{"error":"not found"}')

    def do_POST(self):
        if self.path.startswith("/shared/") and self.path != "/shared/delete":
            return self.shared_post()
        if not self.authed():
            return self.send(401, '{"error":"unauthorized"}')
        try:
            if self.path == "/chat":
                text = str(self.body(10_000)["text"]).strip()[:MAX_CHAT]
                if text:
                    with lock:
                        if not os.path.exists(CHATS) or os.path.getsize(CHATS) < MAX_FILE:
                            os.makedirs(DATA, exist_ok=True)
                            open(CHATS, "a", encoding="utf-8").write(text.replace("\r", "") + "\n\n")
                return self.send(200, '{"ok":true}')
            if self.path == "/shared/delete":      # owner only: remove a bad shared entry by id
                i = int(self.body(1_000)["id"])
                with lock:
                    shared["items"] = [x for x in shared["items"] if x["id"] != i]; shared_save()
                return self.send(200, '{"ok":true}')
            if self.path == "/exec":
                d = self.body(20_000)
                return self.send(200, json.dumps(tools.run(str(d["cmd"]), d.get("timeout", 30))))
            if self.path == "/fs/write":
                d = self.body(tools.MAX_UPLOAD)
                return self.send(200, json.dumps(tools.write(d["path"], str(d["content"]))))
            if self.path == "/fs/upload":
                d = self.body(int(tools.MAX_UPLOAD * 1.4))
                return self.send(200, json.dumps(tools.write(d["path"], base64.b64decode(d["b64"]), binary=True)))
            if self.path == "/fs/delete":
                return self.send(200, json.dumps(tools.delete(self.body(5_000)["path"])))
            if self.path == "/fetch":
                return self.send(200, json.dumps(tools.fetch(self.body(5_000)["url"])))
            if self.path == "/tool":
                return self.send(200, json.dumps(tools.call(self.body(tools.MAX_UPLOAD))))
            if self.path == "/chats/save":
                d = self.body(4_000_000)
                chats = d.get("chats")
                if not isinstance(chats, list):
                    raise ValueError("chats must be a list")
                clean = [{"id": str(c["id"])[:40], "title": str(c.get("title", ""))[:80], "t": int(c.get("t", 0)),
                          "ui": c.get("ui", [])[-100:], "history": c.get("history", [])[-30:]}
                         for c in chats[:50] if isinstance(c, dict) and "id" in c]
                with lock:
                    os.makedirs(DATA, exist_ok=True)
                    json.dump({"chats": clean}, open(CHATS_JSON, "w", encoding="utf-8"), ensure_ascii=False)
                return self.send(200, '{"ok":true}')
            if self.path == "/notes/save":
                d = self.body(20_000)
                return self.send(200, json.dumps(tools.note_save(d["title"], d["text"], d.get("source", ""))))
        except tools.ToolError as e:
            return self.send(400, json.dumps({"error": str(e)}))
        except (KeyError, ValueError):
            return self.send(400, '{"error":"bad request"}')
        except Exception as e:
            return self.send(500, json.dumps({"error": "%s: %s" % (type(e).__name__, e)}))
        self.send(404, '{"error":"not found"}')


if __name__ == "__main__":
    if not OWNER or len(OWNER) < 16:
        sys.exit("Set OWNER_TOKEN to a long secret (16+ characters).")
    shared_load()
    threading.Thread(target=train_forever, daemon=True).start()
    threading.Thread(target=persist_forever, daemon=True).start()
    os.makedirs(DATA, exist_ok=True); os.chmod(DATA, 0o711)
    port = int(os.environ.get("PORT", 10000))
    print("listening on", port)
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()

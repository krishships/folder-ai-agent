"""Reads the brain folder and writes site/index.json + site/index.html."""
import json, os, re, shutil, sys

brain = sys.argv[1] if len(sys.argv) > 1 else "brain"
site = sys.argv[2] if len(sys.argv) > 2 else "site"
page = sys.argv[3] if len(sys.argv) > 3 else "index.html"
EXTS = {".txt", ".md", ".py", ".js", ".json", ".csv", ".html", ".lua", ".rs",
        ".c", ".cpp", ".cs", ".gd", ".java", ".kt"}

def sentences(t):
    return [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", t) if p.strip()]

def windows(para, limit=600):
    if len(para) <= limit:
        return [para]
    out, cur = [], ""
    for s in sentences(para):
        if cur and len(cur) + len(s) > limit:
            out.append(cur); cur = ""
        cur += (" " if cur else "") + s
    if cur:
        out.append(cur)
    return out

chunks, files = [], 0
for root, _, names in os.walk(brain):
    for n in sorted(names):
        path = os.path.join(root, n)
        if os.path.splitext(n)[1].lower() not in EXTS or os.path.getsize(path) > 1_000_000:
            continue
        files += 1
        raw = open(path, encoding="utf-8", errors="ignore").read()
        rel = os.path.relpath(path, brain)
        seen = set()                       # a sentence repeated in the same page is kept once
        for para in re.split(r"\n\s*\n", raw):
            para = para.strip()
            if not para or para.startswith("Topics of "):   # keyword lists are never an answer
                continue
            keep = []
            for sent in sentences(para):
                key = sent.lower()
                if key in seen:
                    continue
                seen.add(key); keep.append(sent)
            para = " ".join(keep)
            for piece in (windows(para) if para else []):
                chunks.append([rel, piece])               # [source, text] keeps the file small

os.makedirs(site, exist_ok=True)
with open(os.path.join(site, "index.json"), "w", encoding="utf-8") as f:
    json.dump({"chunks": chunks}, f, ensure_ascii=False, separators=(",", ":"))
shutil.copy(page, os.path.join(site, "index.html"))
print(f"Indexed {files} files, {len(chunks)} chunks -> {site}/")

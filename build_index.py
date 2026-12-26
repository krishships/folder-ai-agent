"""Reads the brain folder and writes site/index.json (small), site/data/ (pages) + site/index.html."""
import json, os, re, shutil, sys
from collections import Counter

brain = sys.argv[1] if len(sys.argv) > 1 else "brain"
site = sys.argv[2] if len(sys.argv) > 2 else "site"
page = sys.argv[3] if len(sys.argv) > 3 else "index.html"
EXTS = {".txt", ".md", ".py", ".js", ".json", ".csv", ".html", ".lua", ".rs",
        ".c", ".cpp", ".cs", ".gd", ".java", ".kt"}
STOP = set("""a an the and or but if then than so of to in on at for from by with as is are was were be been being it its
this that these those i you he she we they them his her our your their my me not no do does did done have has had will
would can could should may might about into over after before also just more most other some such only very there here
what which who whom when where why how all any each both few many much own same too up down out off again further once
their they're it's that's there's we're you're i'm don't doesn't didn't""".split())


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


pages, files = [], 0
data_dir = os.path.join(site, "data")
for root, _, names in os.walk(brain):
    for n in sorted(names):
        path = os.path.join(root, n)
        if os.path.splitext(n)[1].lower() not in EXTS or os.path.getsize(path) > 1_000_000:
            continue
        raw = open(path, encoding="utf-8", errors="ignore").read()
        if not raw.strip():
            continue
        files += 1
        rel = os.path.relpath(path, brain).replace(os.sep, "/")
        dst = os.path.join(data_dir, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(path, dst)                       # fetched only when the page is asked about
        title = (raw.split("\n")[0].split(". Source:")[0].strip() or os.path.splitext(n)[0])[:80]
        words = [w for w in re.findall(r"[a-z0-9]+", raw.lower()) if len(w) > 3 and w not in STOP]
        kw = [w for w, _ in Counter(words).most_common(10)]
        pages.append([rel, title, kw])

os.makedirs(site, exist_ok=True)
with open(os.path.join(site, "index.json"), "w", encoding="utf-8") as f:
    json.dump({"pages": pages}, f, ensure_ascii=False, separators=(",", ":"))
shutil.copy(page, os.path.join(site, "index.html"))
print(f"Indexed {files} pages -> {site}/ (index {os.path.getsize(os.path.join(site, 'index.json'))//1024} KB)")

"""Check repository-relative Markdown targets, including tracked names and headings."""
from pathlib import Path
import posixpath, re, subprocess
from urllib.parse import unquote, urlsplit


def check():
    tracked = set(subprocess.check_output(["git","ls-files","-z"]).decode().split("\0"))-{""}
    folders = {str(q).replace("\\","/") for name in tracked for q in Path(name).parents}
    docs = {name:Path(name).read_text("utf8") for name in tracked if name.lower().endswith(".md")}
    bad, total = [], 0
    for name, text in docs.items():
        text = re.sub(r"(?ms)^\x60\x60\x60.*?^\x60\x60\x60[ \t]*$", "", text)
        for link in re.findall(r'(?:\]\(\s*|^\[[^\]]+\]:\s*|(?:href|src)=["\x27])<?([^\s<>"\x27)]+)',text,re.M):
            url = urlsplit(link)
            if url.scheme in ("https","http","mailto","data") or url.netloc:
                continue
            total += 1
            path = unquote(url.path)
            key = posixpath.normpath(posixpath.join(posixpath.dirname(name),path)) if path else name
            frag = unquote(url.fragment)
            ok = (key in tracked or key in folders) and Path(key).exists()
            if ok and frag and key in docs:
                titles = re.findall(r"^#+\s+(.+)$",docs[key],re.M)
                ok = frag in {re.sub(r"[^\w\- ]","",s.lower()).replace(" ","-") for s in titles}
            elif ok and frag.startswith("L") and key in tracked:
                refs = [int(x) for x in re.findall(r"L(\d+)",frag)]
                ok = bool(refs) and 0 < min(refs) <= max(refs) <= len(Path(key).read_bytes().splitlines())
            if not ok:
                bad.append((name,link))
    if bad:
        raise ValueError(bad)
    print(len(docs),"Markdown files,",total,"internal links, 0 broken")


if __name__=="__main__":
    check()

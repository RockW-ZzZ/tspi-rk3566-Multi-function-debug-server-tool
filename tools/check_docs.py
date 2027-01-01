"""Validate the documentation inventory and bilingual dashboard gallery from the repo root."""
from pathlib import Path
from urllib.parse import unquote
import json,re,struct,subprocess

ROOT=Path(__file__).resolve().parents[1]
def read(file):
    return (ROOT/file).read_text(encoding="utf-8")

def verify():
    guide=read("agent.md")
    docs={Path(p) for p in subprocess.check_output(
        ["git","ls-files","-co","--exclude-standard","-z","--","*.md"],cwd=ROOT
    ).decode().split("\0") if p}
    assert all(f.name.lower()!="agents.md" for f in docs),"Keep a single agent.md"
    for doc in docs:
        if doc!=Path("agent.md"):
            assert f"({doc.as_posix()})" in guide, f"Register {doc} in agent.md"
        source=read(doc)
        for path in re.findall(r'(?:\]\(|(?:src|href)=")([^"\s)]+)',source):
            if path.startswith(("#","http:","https:","mailto:")):continue
            target=(ROOT/doc.parent/unquote(path.split("#")[0])).resolve()
            assert target.is_relative_to(ROOT) and target.exists(),f"{doc} has an invalid link to {path}"
    previews=ROOT/"docs/images"
    required=set()
    web=Path("firmware/tspi-terminal/web")
    labels=re.findall(r'<button[^>]*data-tab="[^"]+"[^>]*>([^<]+)</button>',read(web/"index.html"))
    translations=json.loads(read(web/"en.json"))
    assert labels and len(labels)==len(set(labels)), "Expected distinct Web tabs"
    src=web.parent/"src"
    view=read(src/"view.c")
    ids=re.search(r'enum page\s*\{([^}]+)\}',read(src/"view.h"))[1].split(",")
    titles=re.findall(r'"([^"]+)"',re.search(r'\btitles\[\]\s*=\s*\{([^}]+)\}',view)[1])
    order=re.search(r'\bpages\[\]\s*=\s*\{([^}]+)\}',view)[1].split(",")
    menu=dict(zip((i.strip() for i in ids),titles))
    entries=[menu[i.strip()] for i in order]
    def check_web(section,lang):
        expected=labels if lang=="zh" else [translations.get(k,k) for k in labels]
        rows=re.findall(r"^\| ([^|]+?) \|",section,re.M)
        assert rows[2:]==expected, f"Missing or misplaced {lang} Web tabs: {rows[2:]} vs {expected}"
    check_web(read("docs/FEATURES.md").split("## Web 管理功能\n",1)[1].split("\n#",1)[0],"zh")
    for lang,doc in [("zh","README.md"),("en","readme_en.md")]:
        content=read(doc)
        suffix="-en" if lang=="en" else ""
        names={f"home{orient}{tone}{suffix}.png" for orient in ("","-landscape")
               for tone in ("","-ivory","-pink")}
        for name in names:
            with (previews/name).open("rb") as fp:
                dimensions=struct.unpack(">II",fp.read(24)[16:24])
            assert dimensions==((800,480) if "landscape" in name else (480,800)),name
        names.add(f"web-home-{lang}.png")
        assert set(re.findall(r'docs/images/([\w.-]+\.png)',content))==names,doc
        items=entries if lang=="zh" else [translations.get(k,k) for k in entries]
        rows=re.findall(r'^\| (\d+ · [^|]+) \|',content,re.M)
        assert rows==[f"{n} · {label}" for n,label in enumerate(items,1)],doc
        title,section=("功能清单","Web 管理功能") if lang=="zh" else ("Features","Web features")
        features=content.split("## "+title+"\n",1)[1].split("\n## ",1)[0]
        check_web(features.split("### "+section+"\n",1)[1].split("\n#",1)[0],lang)
        assert "@@DEFAULT@@" not in content
        required.update(names)
    assert {p.name for p in previews.iterdir() if p.is_file()}==required
    print(f"{len(docs)} Markdown files, bilingual menus, {len(labels)} Web tabs, local links and {len(required)} UI previews OK")

if __name__=="__main__":
    verify()

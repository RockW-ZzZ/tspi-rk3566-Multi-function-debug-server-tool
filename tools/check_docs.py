"""Validate the documentation inventory and bilingual dashboard gallery from the repo root."""
from pathlib import Path
from urllib.parse import unquote
import re,struct,subprocess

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
        assert re.findall(r'^\| (\d) · ',content,re.M)==list("123456789"),doc
        assert "@@DEFAULT@@" not in content
        required.update(names)
    assert {p.name for p in previews.iterdir() if p.is_file()}==required
    print(f"{len(docs)} Markdown files, bilingual menus, local links and {len(required)} UI previews OK")

if __name__=="__main__":
    verify()

"""Cache the Jammy arm64 WebKit packages selected by the target's APT solver."""
import concurrent.futures, hashlib, os, shlex, subprocess, urllib.parse
from pathlib import Path

def main():
    root = Path(os.environ['W'])/'root'
    cache = root.parent/'browser-debs'
    cache.mkdir(exist_ok=True)
    def apt(*cmd):
        return subprocess.check_output(['sudo','-n','chroot',str(root),*cmd],text=True)
    packages = ['gir1.2-webkit2-4.0','xvfb','python3-gi','python3-gi-cairo','xauth','libxtst6','fonts-wqy-zenhei','python3-pil','poppler-utils','catdoc','ffmpeg','python3-defusedxml']
    lines = apt('apt-get','--print-uris','--no-install-recommends','-y','install',*packages)
    rows = [shlex.split(line) for line in lines.splitlines() if line.startswith("'")]
    if not rows:
        return
    index = {}
    records = apt('apt-cache','show',*[row[1].split('_')[0] for row in rows])
    for entry in records.split('\n\n'):
        values = dict(s.split(': ',1) for s in entry.splitlines() if ': ' in s and not s.startswith(' '))
        if 'Filename' in values and 'SHA256' in values:
            index[Path(values['Filename']).name] = values['SHA256']
    def fetch(row):
        url,name,size,_ = row
        if not url.startswith("https://") or '/' in name or not name.endswith('.deb'):
            raise ValueError('Invalid package URL')
        expected = index[urllib.parse.unquote(Path(url).name)]
        target = cache/name
        def valid():
            return target.is_file() and target.stat().st_size==int(size) and hashlib.sha256(target.read_bytes()).hexdigest()==expected
        if not valid():
            subprocess.run(['curl','-fsSL','--proto','=https','--retry','2','--max-time','100','-o',str(target),url],check=True)
        if not valid():
            raise ValueError('Package digest mismatch: '+name)
        return str(target)
    with concurrent.futures.ThreadPoolExecutor(6) as jobs:
        files = list(jobs.map(fetch,rows))
    subprocess.run(['sudo','-n','install','-m644',*files,str(root/'var/cache/apt/archives')],check=True)
    print(len(files),'verified WebKit and X11 dependency packages')

if __name__=='__main__':
    main()

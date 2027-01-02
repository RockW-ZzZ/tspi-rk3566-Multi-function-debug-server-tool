"""Keep the touch panel, device notices and Cockpit on a single bilingual vocabulary."""
from pathlib import Path
from html.parser import HTMLParser
import json, re

base=Path(__file__).resolve().parents[1]
dictionary=json.loads((base/'web/en.json').read_text(encoding='utf8'))
missing=set()

def check(value):
    if not re.search(r'[\u3400-\u9fff]',value) or value in dictionary:
        return
    if value in {'简体中文','选择语言   /   Language','%d 秒后进入中文   /   Chinese in %d s','网关 '}:
        return
    missing.add(value)

class Text(HTMLParser):
    def handle_data(self,data):
        check(data.strip())
    def handle_starttag(self,tag,attrs):
        for name,value in attrs:
            if name in ('aria-label','placeholder'):
                check(value)

Text().feed((base/'web/index.html').read_text(encoding='utf8'))
for file in ['src/view.c','src/work.inc','src/hid.inc','src/browser.inc','src/viewer.inc','src/ai.inc','src/modbus.inc','src/console.inc','src/net.inc','src/theme.inc','linux/netcheck.py','linux/wireless.py','linux/tailnet.py','web/network.js','web/modbus.js','web/agent.js','web/engine.js','linux/hub.py','linux/disk.py','linux/control.py',
             'linux/upgrade.py','linux/isp.py','web/app.js','web/screen.js']:
    code=(base/file).read_text(encoding='utf8')
    for value in re.findall(r"""["']([^"'\n\r]*[\u3400-\u9fff][^"'\r\n]*)["']""",code):
        check(value.replace('\\n','\n'))
if missing:
    raise SystemExit('Missing English text: '+str(sorted(missing)))
print('Bilingual UI, notices and web labels covered')

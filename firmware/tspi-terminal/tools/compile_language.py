"""Embed the same UI translations used by the Cockpit page. No JSON parser on the panel."""
import json, re, sys
from pathlib import Path

def translations(items):
    data = {}
    for source, target in items:
        if (not target or source in data or
                re.findall(r'%[a-zA-Z%]', source) != re.findall(r'%[a-zA-Z%]', target) or
                '%' in re.sub(r'%[ds%]', '', target)):
            raise ValueError(source)
        data[source] = target
    return data

pairs = json.loads(Path(sys.argv[1]).read_text(encoding='utf8'), object_pairs_hook=translations)
def literal(s):
    return json.dumps(s, ensure_ascii=False)
Path(sys.argv[2]).write_text(''.join(
    f'    {{{literal(k)}, {literal(v)}}},\n' for k,v in sorted(pairs.items())), encoding='utf8')

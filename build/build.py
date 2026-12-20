"""Kokoaa index.html-tiedoston: template.html + stats.json -> ../index.html"""
import json, pathlib
here = pathlib.Path(__file__).parent
data = (here / 'stats.json').read_text(encoding='utf-8')
json.loads(data)
assert '</' not in data
page = (here / 'template.html').read_text(encoding='utf-8').replace('__DATA__', data)
(here.parent / 'index.html').write_text(page, encoding='utf-8')
print('index.html', len(page), 'tavua')

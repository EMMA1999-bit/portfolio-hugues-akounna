"""Verify generated routes, translations, anchors, forms, metadata and static assets."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
import json

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
CFG = json.loads((ROOT / 'config' / 'site.json').read_text())
CONTENT = json.loads((ROOT / 'content.json').read_text())


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.ids = set(); self.links = []; self.assets = []; self.title = False
        self.lang = None; self.robots = None; self.forms = []; self.labels = 0
        self.controls = []; self.h1 = 0; self.alternates = {}; self.canonical = None; self.og = set()
        self.feed(source)

    def handle_starttag(self, tag, pairs):
        a = dict(pairs)
        if 'id' in a:
            assert a['id'] not in self.ids, f'Duplicate ID: {a["id"]}'
            self.ids.add(a['id'])
        if tag == 'html': self.lang = a.get('lang')
        if tag == 'title': self.title = True
        if tag == 'h1': self.h1 += 1
        if tag == 'meta' and a.get('name') == 'robots': self.robots = a.get('content')
        if tag == 'meta' and (a.get('property') or '').startswith('og:'): self.og.add(a['property'])
        if tag == 'link' and a.get('rel') == 'alternate': self.alternates[a.get('hreflang')] = a.get('href')
        if tag == 'link' and a.get('rel') == 'canonical': self.canonical = a.get('href')
        if tag == 'a' and a.get('href'): self.links.append(a['href'])
        if tag in ('img', 'script') and a.get('src'): self.assets.append(a['src'])
        if tag == 'img' and a.get('srcset'): self.assets += [part.split()[0] for part in a['srcset'].split(',')]
        if tag == 'link' and a.get('rel') in ('stylesheet', 'icon'): self.assets.append(a['href'])
        if tag == 'form': self.forms.append(a)
        if tag == 'label': self.labels += 1
        if tag in ('input', 'textarea', 'select'): self.controls.append((tag, a))


def local(url):
    """Map a URL on the site origin to its file in dist."""
    path = urlsplit(url).path
    target = DIST / unquote(path).lstrip('/')
    return target / 'index.html' if not target.suffix else target


pages = {p: Page(p.read_text(encoding='utf-8')) for p in DIST.rglob('index.html')}
expected = 2 * (1 + 1 + len(CONTENT['SERVICES']) + 1 + len(CONTENT['WORK']) + 1 + 1 + 1 + len(CONTENT['INSIGHTS']) + 1 + 1)
assert len(pages) == expected, f'Expected {expected} pages, got {len(pages)}'
link_count = 0
for file, page in pages.items():
    rel = file.relative_to(DIST)
    expected_lang = 'en' if rel.parts[0] == 'en' else 'fr'
    assert page.lang == expected_lang, (rel, page.lang)
    assert page.title and page.h1 == 1, rel
    assert (page.robots == 'noindex,nofollow') != CFG.get('indexable', False), (rel, page.robots)
    assert {'main', 'site-nav'} <= page.ids, rel
    assert page.canonical and page.canonical.startswith(CFG['origin']), rel
    assert {'og:title', 'og:description', 'og:image', 'og:url'} <= page.og, rel
    for lang in ('fr', 'en', 'x-default'):
        href = page.alternates.get(lang)
        assert href and href.startswith(CFG['origin']) and local(href).exists(), (rel, lang, href)
    assert local(page.canonical) == file, (rel, page.canonical)
    for asset in page.assets:
        assert (DIST / asset.lstrip('/')).is_file(), (rel, asset)
    for href in page.links:
        link_count += 1
        url = urlsplit(href)
        if url.scheme or url.netloc: continue
        target = local(href) if url.path else file
        assert target.exists(), f'{rel} links to missing {href}'
        if url.fragment:
            assert target in pages and unquote(url.fragment) in pages[target].ids, (rel, href)
    if file.parent.name == 'contact':
        assert len(page.forms) == 1 and page.forms[0].get('data-netlify') == 'true', rel
        names = {a.get('name') for t, a in page.controls}
        assert {'form-name', 'bot-field', 'profile', 'name', 'email', 'service', 'message'} <= names, names
        assert local(page.forms[0]['action']).exists(), rel

for item in CONTENT['WORK'] + CONTENT['INSIGHTS'] + CONTENT['SERVICES']:
    for key in ('title', 'summary'):
        assert item[key] and item[key + '_en'], item['slug']
for key in ('EXPERIENCES', 'SURVEYS', 'EDUCATION'):
    assert CONTENT[key], key
for service in CONTENT['SERVICES']:
    assert all(c in {w['slug'] for w in CONTENT['WORK']} for c in service['cases']), service['slug']
robots = (DIST / 'robots.txt').read_text()
assert ('Disallow: /' in robots) != CFG.get('indexable', False)
assert (DIST / 'sitemap.xml').exists() and (DIST / '_redirects').exists() and (DIST / '404.html').exists()
for line in (DIST / '_redirects').read_text().splitlines():
    if line and not line.startswith('#') and ' 301' in line:
        assert local(line.split()[1]).exists(), line
assert (DIST / 'assets/site.js').read_bytes() == (ROOT / 'assets/site.js').read_bytes()
print(f'PASS: {len(pages)} pages, {link_count} links, translations, canonical and hreflang, redirects, assets and contact form.')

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
        if tag == 'link' and a.get('rel') == 'alternate' and a.get('hreflang'): self.alternates[a.get('hreflang')] = a.get('href')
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
def is_draft(path):
    header = path.read_text(encoding='utf-8').split('---')[1]
    return any(line.strip().lower() == 'draft: true' for line in header.splitlines())


posts = {lang: [f for f in (ROOT / 'posts' / lang).glob('*.md') if not f.name.startswith('_') and not is_draft(f)] for lang in ('fr', 'en')}
expected = 2 * (7 + len(CONTENT['PROJECTS'])) + len(posts['fr']) + len(posts['en'])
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
    assert page.alternates.get(expected_lang), (rel, 'missing own hreflang')
    for lang, href in page.alternates.items():
        assert href.startswith(CFG['origin']) and local(href).exists(), (rel, lang, href)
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
        assert {'form-name', 'bot-field', 'profile', 'name', 'email', 'message'} <= names, names
        assert local(page.forms[0]['action']).exists(), rel

for item in CONTENT['PROJECTS']:
    for key in ('title', 'summary', 'kind', 'status'):
        assert item[key] and item[key + '_en'], item['slug']
for key in ('EXPERIENCES', 'SURVEYS', 'EDUCATION', 'SKILLS'):
    assert CONTENT[key], key
slugs = {p['slug'] for p in CONTENT['PROJECTS']}
assert all(c in slugs for e in CONTENT['EXPERIENCES'] for c in e['cases'])
assert all(s['proof'] in slugs | {''} for g in CONTENT['SKILLS'] for s in g['items'])
for lang in ('fr', 'en'):
    assert (DIST / ('en/' if lang == 'en' else '') / 'blog/feed.xml').exists(), lang
robots = (DIST / 'robots.txt').read_text()
assert ('Disallow: /' in robots) != CFG.get('indexable', False)
assert (DIST / 'sitemap.xml').exists() and (DIST / '_redirects').exists() and (DIST / '404.html').exists()
for line in (DIST / '_redirects').read_text().splitlines():
    if line and not line.startswith('#') and ' 301' in line:
        assert local(line.split()[1]).exists(), line
assert (DIST / 'assets/site.js').read_bytes() == (ROOT / 'assets/site.js').read_bytes()
print(f'PASS: {len(pages)} pages ({len(posts["fr"])} FR and {len(posts["en"])} EN articles), {link_count} links, hreflang, redirects, feeds, assets and contact form.')

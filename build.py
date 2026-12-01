"""Build the bilingual portfolio and blog from content.json, posts/ and assets/.

- content.json: background, projects, skills and wording that changes rarely
- posts/fr/*.md and posts/en/*.md: blog articles (Markdown with a short header)
- config/site.json: name, contact, site origin and whether search engines may index
Run: python3 build.py
"""
from pathlib import Path
from html import escape
from urllib.parse import quote
from datetime import date
import json
import os
import re
import shutil

BASE = Path(__file__).resolve().parent
OUT = BASE / 'dist'
C = json.loads((BASE / 'content.json').read_text(encoding='utf-8'))
CFG = json.loads((BASE / 'config' / 'site.json').read_text(encoding='utf-8'))
NAME = CFG['name']
EMAIL = os.environ.get('SITE_EMAIL', CFG['email'])
LINKEDIN = CFG['linkedin']
ORIGIN = os.environ.get('SITE_ORIGIN', CFG['origin']).rstrip('/')
INDEXABLE = CFG.get('indexable', False)

PROJECTS = C['PROJECTS']
PROJ = {p['slug']: p for p in PROJECTS}
RUB = {r['id']: r for r in C['RUBRIQUES']}
FMT = {f['id']: f for f in C['FORMATS']}

R = {'home': ('', ''), 'blog': ('blog', 'blog'), 'projects': ('projets', 'projects'), 'about': ('parcours', 'about'),
     'skills': ('competences', 'skills'), 'contact': ('contact', 'contact'), 'thanks': ('merci', 'thanks')}
NAV = [('blog', 'Blog', 'Blog'), ('projects', 'Projets', 'Projects'), ('about', 'Parcours', 'About'), ('skills', 'Compétences', 'Skills')]
MEDIA = {'trade': ('trade-illustration', 2056, 765, 1000), 'desk': ('research-desk', 1122, 1402, 640),
         'agriculture': ('agriculture-editorial', 1536, 1024, 800)}
MONTHS = {'fr': ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'],
          'en': ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']}
PAGES = []  # (fr_path, en_path or None) for the sitemap
IDENTITY = ('Économiste · Analyse de données et économie du développement', 'Economist · Data analysis and development economics')


def tr(lang, fr, en):
    return en if lang == 'en' else fr


def txt(lang, item, key):
    return item.get(key + '_en', '') if lang == 'en' else item.get(key, '')


def esc(value):
    return escape(str(value), quote=True)


def route(lang, key, slug=None):
    section = R[key][1 if lang == 'en' else 0]
    parts = (['en'] if lang == 'en' else []) + ([section] if section else []) + ([slug] if slug else [])
    return '/' + ''.join(p + '/' for p in parts)


def pslug(lang, p):
    return p['slug_en'] if lang == 'en' else p['slug']


def link(href, label, cls='text-link'):
    return f'<a class="{cls}" href="{esc(href)}">{escape(label)} <span aria-hidden="true">↗</span></a>'


def eyebrow(label):
    return f'<p class="eyebrow"><span aria-hidden="true"></span>{escape(label)}</p>'


def tags_html(values):
    return '<div class="tags">' + ''.join(f'<span>{escape(t)}</span>' for t in values) + '</div>' if values else ''


def image_asset(name, eager=False, cls='', sizes='(max-width: 800px) 100vw, 50vw'):
    stem, width, height, small = MEDIA[name]
    priority = 'fetchpriority="high"' if eager else 'loading="lazy"'
    srcset = f'/assets/images/{stem}-{small}.webp {small}w, /assets/images/{stem}.webp {width}w'
    return (f'<img class="{cls}" src="/assets/images/{stem}.webp" srcset="{srcset}" sizes="{sizes}" alt="" '
            f'width="{width}" height="{height}" decoding="async" {priority}>')


def nice_date(lang, iso):
    d = date.fromisoformat(iso)
    return f'{d.day} {MONTHS[lang][d.month - 1]} {d.year}'


def pagehead(label, title, desc):
    return f'<section class="pagehead wrap">{eyebrow(label)}<h1>{title}</h1><p class="lead">{escape(desc)}</p></section>'


# ---------- Markdown (small, dependency-free subset) ----------

def inline(text):
    codes = []

    def keep(m):
        codes.append(m.group(1))
        return f'\x00{len(codes) - 1}\x00'
    text = re.sub(r'`([^`]+)`', keep, text)
    text = escape(text, quote=False)
    text = re.sub(r'!\[([^\]]*)\]\(([^)\s]+)\)', lambda m: f'<img src="{esc(m.group(2))}" alt="{esc(m.group(1))}" loading="lazy">', text)
    text = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', lambda m: f'<a href="{esc(m.group(2))}"{" rel=noopener target=_blank" if m.group(2).startswith("http") else ""}>{m.group(1)}</a>', text)
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'<em>\1</em>', text)
    return re.sub('\x00(\\d+)\x00', lambda m: f'<code>{escape(codes[int(m.group(1))])}</code>', text)


def markdown(source):
    out, para, lines, i = [], [], source.replace('\r\n', '\n').split('\n'), 0

    def flush():
        if para:
            out.append(f'<p>{inline(" ".join(para))}</p>')
            para.clear()
    while i < len(lines):
        line = lines[i]
        if line.startswith('```'):
            flush()
            lang = line[3:].strip()
            code = []
            i += 1
            while i < len(lines) and not lines[i].startswith('```'):
                code.append(lines[i])
                i += 1
            label = f'<span class="code-lang">{escape(lang)}</span>' if lang else ''
            out.append(f'<div class="code-block">{label}<pre><code>{escape(chr(10).join(code))}</code></pre></div>')
        elif re.match(r'#{2,4} ', line):
            flush()
            level = len(line.split(' ')[0])
            out.append(f'<h{level}>{inline(line[level + 1:].strip())}</h{level}>')
        elif line.startswith('>'):
            flush()
            quote_lines = []
            while i < len(lines) and lines[i].startswith('>'):
                quote_lines.append(lines[i][1:].strip())
                i += 1
            out.append(f'<blockquote><p>{inline(" ".join(quote_lines))}</p></blockquote>')
            continue
        elif re.match(r'([-*]|\d+\.) ', line):
            flush()
            ordered = bool(re.match(r'\d+\.', line))
            items = []
            while i < len(lines) and re.match(r'([-*]|\d+\.) ', lines[i]):
                items.append(re.sub(r'^([-*]|\d+\.) ', '', lines[i]))
                i += 1
            tag = 'ol' if ordered else 'ul'
            out.append(f'<{tag}>' + ''.join(f'<li>{inline(t)}</li>' for t in items) + f'</{tag}>')
            continue
        elif re.match(r'!\[[^\]]*\]\([^)]+\)\s*$', line):
            flush()
            out.append(f'<figure>{inline(line.strip())}</figure>')
        elif not line.strip():
            flush()
        else:
            para.append(line.strip())
        i += 1
    flush()
    return '\n'.join(out)


def load_posts(lang):
    posts = []
    for path in sorted((BASE / 'posts' / lang).glob('*.md')):
        if path.name.startswith('_'):
            continue
        match = re.match(r'---\n(.*?)\n---\n(.*)', path.read_text(encoding='utf-8'), re.S)
        assert match, f'{path}: missing header'
        meta = {}
        for row in match.group(1).splitlines():
            key, _, value = row.partition(':')
            meta[key.strip()] = value.strip()
        if meta.get('draft', '').lower() == 'true':
            continue
        for key in ('title', 'date', 'rubrique', 'format', 'summary'):
            assert meta.get(key), f'{path}: missing {key}'
        assert meta['rubrique'] in RUB, f'{path}: unknown rubrique {meta["rubrique"]}'
        assert meta['format'] in FMT, f'{path}: unknown format {meta["format"]}'
        date.fromisoformat(meta['date'])
        body = match.group(2)
        posts.append({**meta, 'slug': path.stem, 'lang': lang, 'tags': [t.strip() for t in meta.get('tags', '').split(',') if t.strip()],
                      'html': markdown(body), 'minutes': max(1, round(len(body.split()) / 200))})
    return sorted(posts, key=lambda p: (p['date'], p['slug']), reverse=True)


POSTS = {'fr': load_posts('fr'), 'en': load_posts('en')}
POST = {(p['lang'], p['slug']): p for lang in POSTS for p in POSTS[lang]}


def post_pair(post):
    """(French path, English path) of a post, None where that version does not exist."""
    if post['lang'] == 'fr':
        other = POST.get(('en', post.get('translation', '')))
        return (route('fr', 'blog', post['slug']), route('en', 'blog', other['slug']) if other else None)
    other = POST.get(('fr', post.get('original', '')))
    return (route('fr', 'blog', other['slug']) if other else None, route('en', 'blog', post['slug']))


# ---------- Layout ----------

def person_ld():
    return {'@context': 'https://schema.org', '@type': 'Person', 'name': NAME, 'jobTitle': 'Économiste', 'url': ORIGIN + '/', 'sameAs': [LINKEDIN],
            'address': {'@type': 'PostalAddress', 'addressLocality': 'Cotonou', 'addressCountry': 'BJ'},
            'alumniOf': {'@type': 'CollegeOrUniversity', 'name': 'Université d’Abomey-Calavi'},
            'knowsAbout': ['Économie appliquée', 'Économétrie', 'Statistiques', 'Analyse de données', 'Économie du développement']}


def layout(lang, paths, title, description, body, active='', ld=None, page_class=''):
    here = paths[1] if lang == 'en' else paths[0]
    other = 'fr' if lang == 'en' else 'en'
    other_path = (paths[0] if lang == 'en' else paths[1]) or route(other, 'blog')
    nav = ''.join(f'<a class="nav-link {"active" if k == active else ""}" href="{route(lang, k)}" {"aria-current=page" if k == active else ""}>{en if lang == "en" else fr}</a>' for k, fr, en in NAV)
    switch = f'<a class="lang-switch" href="{other_path}" lang="{other}" hreflang="{other}" aria-label="{tr(lang, "Read in English", "Lire en français")}"><span {"class=selected" if lang == "fr" else ""}>FR</span><span aria-hidden="true">/</span><span {"class=selected" if lang == "en" else ""}>EN</span></a>'
    full_title = f'{title} — {NAME}'
    alternates = ''.join(f'<link rel="alternate" hreflang="{l}" href="{ORIGIN}{p}">' for l, p in (('fr', paths[0]), ('en', paths[1])) if p)
    if paths[0]:
        alternates += f'<link rel="alternate" hreflang="x-default" href="{ORIGIN}{paths[0]}">'
    robots = '' if INDEXABLE else '<meta name="robots" content="noindex,nofollow">'
    ld_tag = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>' if ld else ''
    feed_link = f'<link rel="alternate" type="application/rss+xml" title="{esc(NAME)} — Blog" href="{route(lang, "blog")}feed.xml">'
    og_type = 'article' if ld and ld.get('@type') == 'BlogPosting' else 'website'
    head = (f'<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light"><meta name="theme-color" content="#172d43">{robots}'
            f'<title>{escape(full_title)}</title><meta name="description" content="{esc(description)}"><link rel="canonical" href="{ORIGIN}{here}">{alternates}{feed_link}'
            f'<meta property="og:type" content="{og_type}"><meta property="og:site_name" content="{esc(NAME)}"><meta property="og:title" content="{esc(full_title)}"><meta property="og:description" content="{esc(description)}">'
            f'<meta property="og:url" content="{ORIGIN}{here}"><meta property="og:image" content="{ORIGIN}/assets/images/og-default.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:locale" content="{tr(lang, "fr_FR", "en_GB")}"><meta name="twitter:card" content="summary_large_image">'
            f'<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="/assets/style.css"><link rel="stylesheet" href="/assets/premium.css"><script defer src="/assets/site.js"></script>{ld_tag}')
    footer = f'''<footer class="footer"><div class="wrap footer-grid"><div class="footer-intro"><a class="footer-brand" href="{route(lang, 'home')}">Hugues Emmanuel<br>Akounna<span>.</span></a><p>{tr(lang, 'Économie appliquée, économétrie et analyse de données.<br>Analyses, projets et parcours.', 'Applied economics, econometrics and data analysis.<br>Analysis, projects and background.')}</p><span class="location"><span aria-hidden="true">◎</span> Cotonou, {tr(lang, 'Bénin', 'Benin')}</span></div><div><span class="footer-label">{tr(lang, 'Lire', 'Read')}</span><a href="{route(lang, 'blog')}">Blog</a><a href="{route(lang, 'projects')}">{tr(lang, 'Projets', 'Projects')}</a><a href="{route(lang, 'blog')}feed.xml">{tr(lang, 'Flux RSS', 'RSS feed')}</a></div><div><span class="footer-label">{tr(lang, 'Découvrir', 'About')}</span><a href="{route(lang, 'about')}">{tr(lang, 'Parcours', 'Background')}</a><a href="{route(lang, 'skills')}">{tr(lang, 'Compétences', 'Skills')}</a></div><div><span class="footer-label">{tr(lang, 'Échanger', 'Connect')}</span><a href="mailto:{EMAIL}">Email ↗</a><a href="{LINKEDIN}" target="_blank" rel="noopener noreferrer">LinkedIn ↗</a><a href="{route(lang, 'contact')}">Contact</a></div></div><div class="wrap foot-bottom"><span>© 2026 {NAME}</span><span>{tr(lang, 'Économie appliquée et développement', 'Applied economics and development')}</span><a href="#main">{tr(lang, 'Retour en haut', 'Back to top')} ↑</a></div></footer>'''
    return f'''<!doctype html>
<html lang="{lang}"><head>{head}</head>
<body class="page-{active or 'home'} {page_class}"><a class="skip" href="#main">{tr(lang, 'Aller au contenu', 'Skip to content')}</a>
<header class="site-header"><div class="header-inner"><a class="brand" href="{route(lang, 'home')}" aria-label="{NAME} — {tr(lang, 'accueil', 'home')}"><span class="brand-monogram" aria-hidden="true">h<span>.</span>a</span><span class="brand-name">Hugues Emmanuel<br><strong>Akounna</strong></span></a><nav class="nav" id="site-nav" aria-label="{tr(lang, 'Navigation principale', 'Main navigation')}">{nav}<a class="nav-mobile-contact" href="{route(lang, 'contact')}">Contact ↗</a></nav><div class="header-tools">{switch}{link(route(lang, 'contact'), 'Contact', 'header-contact')}<button class="menu-toggle" type="button" aria-expanded="false" aria-controls="site-nav"><span>Menu</span><span class="menu-icon" aria-hidden="true"><i></i><i></i></span></button></div></div></header>
<main id="main">{body}</main>
{footer}</body></html>'''


def cta(lang):
    return f'''<section class="cta"><div class="wrap cta-inner"><div>{eyebrow(tr(lang, 'Échanger', 'Get in touch'))}<h2>{tr(lang, 'Un sujet, un poste,<br>un projet de recherche ?', 'A topic, a role,<br>a research project?')}</h2><p>{tr(lang, 'Je suis joignable par le formulaire de contact, par email ou sur LinkedIn.', 'You can reach me through the contact form, by email or on LinkedIn.')}</p></div>{link(route(lang, 'contact'), tr(lang, 'Me contacter', 'Contact me'), 'btn btn-lime')}</div></section>'''


# ---------- Blocks ----------

def project_image(p):
    if 'Agriculture' in p['tags']:
        return 'agriculture'
    return 'desk' if 'Finance' in p['tags'] else 'trade'


def project_card(lang, p, index=0):
    href = route(lang, 'projects', pslug(lang, p))
    cat = next(c for c in C['CATEGORIES'] if c['id'] == p['category'])
    return f'''<article class="work-card"><div class="card-meta"><span>{p['year']}</span><span class="card-type">{escape(txt(lang, p, 'kind'))}</span></div><div class="card-art art-{index % 4}" aria-hidden="true">{image_asset(project_image(p), sizes='(max-width: 580px) 100vw, 33vw')}<span>{escape(txt(lang, cat, 'label').upper())}</span><i></i><b>↗</b></div><div class="card-body"><h3><a href="{href}">{escape(txt(lang, p, 'title'))}</a></h3><p>{escape(txt(lang, p, 'summary'))}</p><div class="card-foot">{link(href, tr(lang, 'Lire la fiche', 'Read more'))}</div></div></article>'''


def post_row(lang, post, filterable=False):
    href = route(lang, 'blog', post['slug'])
    rub, fmt = txt(lang, RUB[post['rubrique']], 'label'), txt(lang, FMT[post['format']], 'label')
    if filterable:
        search = ' '.join([post['title'], post['summary'], rub, fmt, *post['tags']])
        attrs = f' class="post-item filter-item" data-tags="{post["rubrique"]}" data-type="{post["format"]}" data-year="{post["date"].replace("-", "")}" data-search="{esc(search)}"'
    else:
        attrs = ' class="post-item"'
    return f'''<article{attrs}><div class="post-meta"><time datetime="{post['date']}">{nice_date(lang, post['date'])}</time><span>{escape(rub)}</span><span>{escape(fmt)} · {post['minutes']} min</span></div><h3><a href="{href}">{escape(post['title'])}</a></h3><p>{escape(post['summary'])}</p></article>'''


# ---------- Pages ----------

def home(lang):
    posts = POSTS[lang]
    chips = ''.join(f'<span class="orbit-label">{escape(txt(lang, r, "label"))}</span>' for r in C['RUBRIQUES'][:4])
    count = tr(lang, 'articles publiés', 'articles published') if len(posts) != 1 else tr(lang, 'article publié', 'article published')
    latest_date = (tr(lang, 'Dernier : ', 'Latest: ') + nice_date(lang, posts[0]['date'])) if posts else ''
    visual = f'''<aside class="research-visual"><div class="visual-top"><span>{tr(lang, 'Sujets du blog', 'Blog topics')}</span></div><div class="orbit">{chips}</div><div class="visual-bottom"><span class="research-number">{len(posts)}</span><span>{count}<small>{latest_date}</small></span></div></aside>'''
    hero = f'''<section class="hero wrap">{image_asset("trade", eager=True, cls="hero-backdrop", sizes="100vw")}<div class="hero-grid"><div class="hero-copy">{eyebrow(tr(lang, *IDENTITY))}<h1>{tr(lang, 'J’analyse des données<br><em>économiques et je publie<br>ce que j’apprends.</em>', 'I analyse economic data<br><em>and publish<br>what I learn.</em>')}</h1><p class="hero-intro">{tr(lang, 'Je suis Hugues Emmanuel Akounna. Titulaire d’un Master 2 en économie appliquée (mention Très bien), je travaille sur l’économétrie, les statistiques et l’économie du développement. Ici, je partage mes analyses, mes projets et mon parcours.', 'I am Hugues Emmanuel Akounna. I hold a master’s in applied economics (highest distinction) and work on econometrics, statistics and development economics. Here I share my analyses, projects and background.')}</p><div class="hero-actions">{link(route(lang, 'blog'), tr(lang, 'Lire le blog', 'Read the blog'), 'btn btn-dark')}{link(route(lang, 'about'), tr(lang, 'Voir mon parcours', 'See my background'))}</div><p class="hero-location"><span class="status-dot" aria-hidden="true"></span>{tr(lang, 'Cotonou, Bénin · ouvert aux opportunités en Afrique et à l’international', 'Cotonou, Benin · open to opportunities in Africa and internationally')}</p></div>{visual}</div></section>'''
    facts = tr(lang, ['Master 2 · mention Très bien (2026)', 'Enquêtes de terrain depuis 2021', 'Stata · EViews · R'], ['Master’s · highest distinction (2026)', 'Field surveys since 2021', 'Stata · EViews · R'])
    strip = f'<div class="scope-strip"><div class="wrap"><span>{tr(lang, "En bref", "At a glance")}</span><p>{"<i>+</i>".join(escape(f) for f in facts)}</p></div></div>'
    blog = f'''<section class="section wrap"><div class="section-heading"><div>{eyebrow('Blog')}<h2>{tr(lang, 'Derniers articles', 'Latest articles')}</h2></div>{link(route(lang, 'blog'), tr(lang, 'Tous les articles', 'All articles'))}</div><div class="post-list">{''.join(post_row(lang, p) for p in posts[:6])}</div></section>'''
    featured = [PROJ[s] for s in ('digitalisation-cedeao', 'referentiel-orange', 'irrigation-securite-alimentaire')]
    projects = f'''<section class="section band"><div class="wrap"><div class="section-heading"><div>{eyebrow(tr(lang, 'Projets', 'Projects'))}<h2>{tr(lang, 'Travaux et projets', 'Work and projects')}</h2></div>{link(route(lang, 'projects'), tr(lang, 'Tous les projets', 'All projects'))}</div><div class="cards-grid three">{''.join(project_card(lang, p, i) for i, p in enumerate(featured))}</div></div></section>'''
    exps = ''.join(f'<li><span>{escape(txt(lang, e, "period"))}</span><strong>{escape(txt(lang, e, "title"))}</strong><em>{escape(txt(lang, e, "org"))}</em></li>' for e in C['EXPERIENCES'][:3])
    now = f'''<section class="section wrap now-grid"><div>{eyebrow(tr(lang, 'En ce moment', 'Right now'))}<h2>{tr(lang, 'Ce sur quoi<br><em>je travaille.</em>', 'What I am<br><em>working on.</em>')}</h2><p class="now-text">{escape(txt(lang, C['NOW'], 'text'))}</p></div><div>{eyebrow(tr(lang, 'Parcours en bref', 'Background in brief'))}<ul class="compact-list"><li><span>2026</span><strong>{tr(lang, 'Master 2 · Économie appliquée et politiques de développement', 'Master’s · Applied Economics and Development Policy')}</strong><em>{tr(lang, 'Université d’Abomey-Calavi · mention Très bien', 'University of Abomey-Calavi · highest distinction')}</em></li>{exps}</ul>{link(route(lang, 'about'), tr(lang, 'Parcours complet', 'Full background'))}</div></section>'''
    return hero + strip + blog + projects + now + cta(lang)


def blog_list(lang):
    posts = POSTS[lang]
    rubs = [r for r in C['RUBRIQUES'] if any(p['rubrique'] == r['id'] for p in posts)]
    buttons = f'<button type="button" class="filter-btn selected" data-filter="Tous" aria-pressed="true">{tr(lang, "Toutes", "All")}</button>' + ''.join(f'<button type="button" class="filter-btn" data-filter="{r["id"]}" aria-pressed="false">{escape(txt(lang, r, "label"))}</button>' for r in rubs)
    fmts = '<option value="all">' + tr(lang, 'Tous les formats', 'All formats') + '</option>' + ''.join(f'<option value="{f["id"]}">{escape(txt(lang, f, "label"))}</option>' for f in C['FORMATS'] if any(p['format'] == f['id'] for p in posts))
    note = '' if lang == 'fr' else f'<p class="article-note blog-lang-note">This English blog lists the articles I have translated. <a href="{route("fr", "blog")}">Every article is published in French.</a></p>'
    body = f'''<section class="wrap collection" data-filter-root>{note}<div class="filter-heading"><h2>{tr(lang, 'Articles', 'Articles')}</h2><span class="filter-count" aria-live="polite">{len(posts)} {tr(lang, 'résultats', 'results')}</span></div><div class="filter-buttons" role="group" aria-label="{tr(lang, 'Filtrer par rubrique', 'Filter by topic')}">{buttons}</div><div class="search-row"><label class="search-label"><span class="search-icon" aria-hidden="true">⌕</span><span class="sr-only">{tr(lang, 'Rechercher un article', 'Search articles')}</span><input type="search" class="filter-search" placeholder="{tr(lang, 'Rechercher un sujet, un outil…', 'Search a topic or tool…')}"></label><label class="select-label"><span>Format</span><select class="filter-type">{fmts}</select></label><label class="select-label"><span>{tr(lang, 'Trier', 'Sort')}</span><select class="filter-sort"><option value="newest">{tr(lang, 'Plus récents', 'Newest first')}</option><option value="oldest">{tr(lang, 'Plus anciens', 'Oldest first')}</option><option value="title">{tr(lang, 'Titre A-Z', 'Title A-Z')}</option></select></label></div><div class="cards-grid post-list">{''.join(post_row(lang, p, True) for p in posts)}</div><div class="empty-state" hidden><span aria-hidden="true">⌕</span><h3>{tr(lang, 'Aucun article pour ces critères.', 'No articles match these filters.')}</h3><p>{tr(lang, 'Essayez une autre rubrique ou un mot-clé plus court.', 'Try another topic or a shorter keyword.')}</p><button type="button" class="reset-filters btn btn-dark">{tr(lang, 'Réinitialiser', 'Reset')} ↗</button></div></section>'''
    return pagehead('Blog', tr(lang, 'Analyses, tutoriels<br><em>et notes de travail.</em>', 'Analysis, tutorials<br><em>and working notes.</em>'), tr(lang, 'Économétrie, statistiques, analyse de données, finance et économie du développement. Chaque article indique ses sources et ses limites.', 'Econometrics, statistics, data analysis, finance and development economics. Each article states its sources and limits.')) + body + cta(lang)


def post_page(lang, post, paths):
    rub, fmt = txt(lang, RUB[post['rubrique']], 'label'), txt(lang, FMT[post['format']], 'label')
    others = [p for p in POSTS[lang] if p is not post and p['rubrique'] == post['rubrique']][:2] or [p for p in POSTS[lang] if p is not post][:2]
    translation = paths[1] if lang == 'fr' else paths[0]
    trans_link = f'<p class="post-translation"><a href="{translation}" hreflang="{"en" if lang == "fr" else "fr"}">{tr(lang, "Read this article in English", "Lire cet article en français")} ↗</a></p>' if translation else ''
    head = f'''<div class="wrap detail-breadcrumb">{link(route(lang, 'blog'), tr(lang, 'Tous les articles', 'All articles'))}<span>{post['minutes']} min {tr(lang, 'de lecture', 'read')}</span></div><header class="wrap post-head">{eyebrow(rub + ' · ' + fmt)}<h1>{escape(post['title'])}</h1><p class="lead">{escape(post['summary'])}</p><div class="post-byline"><span>{NAME}</span><time datetime="{post['date']}">{nice_date(lang, post['date'])}</time></div>{tags_html(post['tags'])}{trans_link}</header>'''
    body = f'<div class="wrap"><article class="post-body">{post["html"]}</article></div>'
    more = (f'<section class="section band"><div class="wrap"><h2 class="band-title">{tr(lang, "À lire aussi", "Read next")}</h2><div class="post-list">' + ''.join(post_row(lang, p) for p in others) + '</div></div></section>') if others else ''
    return head + body + more + cta(lang)


def projects_page(lang):
    intros = {'academic': tr(lang, 'Mémoires et recherches réalisés pendant ma formation.', 'Theses and research carried out during my studies.'),
              'professional': tr(lang, 'Ce que j’ai fait dans des missions et des stages. Les clients ne sont pas nommés et leurs données ne sont pas publiées.', 'What I did on assignments and internships. Clients are not named and their data are not published.'),
              'personal': tr(lang, 'Analyses et petits projets sur données publiques, avec les données et le code.', 'Analyses and small projects on public data, with the data and code.')}
    sections = ''
    for cat in C['CATEGORIES']:
        items = [p for p in PROJECTS if p['category'] == cat['id']]
        inner = f'<div class="cards-grid three">{"".join(project_card(lang, p, i) for i, p in enumerate(items))}</div>' if items else f'<p class="article-note">{tr(lang, "Les premiers projets personnels seront publiés ici, avec leurs données et leur code.", "The first personal projects will be published here, with their data and code.")}</p>'
        sections += f'<section class="wrap project-group" id="{cat["id"]}"><div class="section-heading"><div><h2>{escape(txt(lang, cat, "label"))}</h2><p class="group-intro">{intros[cat["id"]]}</p></div></div>{inner}</section>'
    nav = f'<nav class="wrap jump-nav" aria-label="{tr(lang, "Catégories", "Categories")}">' + ''.join(f'<a href="#{c["id"]}">{escape(txt(lang, c, "label"))}</a>' for c in C['CATEGORIES']) + '</nav>'
    return pagehead(tr(lang, 'Projets', 'Projects'), tr(lang, 'Ce que j’ai<br><em>réalisé.</em>', 'What I have<br><em>worked on.</em>'), tr(lang, 'Travaux académiques, expériences professionnelles et projets personnels, clairement séparés. Chaque fiche présente la question, les données, la méthode et les limites.', 'Academic work, professional experience and personal projects, kept clearly apart. Each page sets out the question, data, method and limits.')) + nav + sections + cta(lang)


def project_page(lang, p):
    if p['category'] == 'professional':
        keys = [('context', 'Le contexte', 'Context'), ('role', 'Mon rôle', 'My role'), ('method', 'Méthodes et outils', 'Methods and tools'), ('deliverables', 'Livrables', 'Outputs')]
    else:
        keys = [('question', 'La question', 'The question'), ('data', 'Les données', 'Data'), ('method', 'La méthode', 'Method'), ('tools', 'Les outils', 'Tools'),
                ('results', 'Les résultats', 'Findings'), ('lessons', 'Enseignements et limites', 'Lessons and limits'), ('files', 'Les fichiers', 'Files')]
    sections = []
    for key, fr, en in keys:
        value = txt(lang, p, key)
        if not value:
            continue
        body = ('<ul class="check-list">' + ''.join(f'<li>{escape(v)}</li>' for v in value) + '</ul>') if isinstance(value, list) else f'<p>{escape(value)}</p>'
        sections.append((key, tr(lang, fr, en), body))
    prose = ''.join(f'<section id="{k}"><span class="section-num">{n + 1:02d}</span><h2>{h}</h2>{b}</section>' for n, (k, h, b) in enumerate(sections))
    cat = next(c for c in C['CATEGORIES'] if c['id'] == p['category'])
    aside = f'''<aside class="detail-aside"><span class="aside-label">{tr(lang, 'En bref', 'At a glance')}</span><nav aria-label="{tr(lang, 'Sommaire', 'Contents')}">{''.join(f'<a href="#{k}">{escape(h)}</a>' for k, h, b in sections)}</nav><dl><div><dt>{tr(lang, 'Catégorie', 'Category')}</dt><dd>{escape(txt(lang, cat, 'label'))}</dd></div><div><dt>{tr(lang, 'Cadre', 'Setting')}</dt><dd>{escape(txt(lang, p, 'frame'))}</dd></div><div><dt>{tr(lang, 'Année', 'Year')}</dt><dd>{p['year']}</dd></div></dl>{link(route(lang, 'contact') + '?project=' + quote(txt(lang, p, 'title')), tr(lang, 'Échanger sur ce travail', 'Discuss this work'), 'btn btn-dark')}</aside>'''
    head = f'<div class="wrap detail-breadcrumb">{link(route(lang, "projects"), tr(lang, "Tous les projets", "All projects"))}</div>' + pagehead(txt(lang, p, 'kind'), escape(txt(lang, p, 'title')), txt(lang, p, 'summary'))
    return head + f'<div class="wrap detail-visual" aria-hidden="true">{image_asset(project_image(p), sizes="100vw")}</div><section class="wrap detail-layout"><article class="article-prose">{prose}<div class="article-note"><strong>{tr(lang, "Statut", "Status")}</strong><p>{escape(txt(lang, p, "status"))}</p></div></article>{aside}</section>' + cta(lang)


def cv_button(lang):
    pdf = BASE / 'assets' / 'cv' / f'hugues-emmanuel-akounna-cv-{lang}.pdf'
    return link(f'/assets/cv/{pdf.name}', tr(lang, 'Télécharger le CV (PDF)', 'Download the CV (PDF)'), 'btn btn-dark') if pdf.exists() else ''


def about(lang):
    edu = ''.join(f'<div><span>{e["year"]}</span><div><h3>{escape(txt(lang, e, "title"))}</h3><p>{escape(txt(lang, e, "school"))}. {escape(txt(lang, e, "detail"))}</p><p class="exp-cases"><a href="{route(lang, "projects", pslug(lang, PROJ[e["work"]]))}">{tr(lang, "Voir la fiche du mémoire", "See the thesis page")} ↗</a></p></div></div>' for e in C['EDUCATION'])
    rows = ''
    for e in C['EXPERIENCES']:
        points = ''.join(f'<li>{escape(x)}</li>' for x in txt(lang, e, 'points'))
        cases = ''.join(f'<a href="{route(lang, "projects", pslug(lang, PROJ[c]))}">{escape(txt(lang, PROJ[c], "title"))} ↗</a>' for c in e['cases'])
        place = f' · {escape(e["place"])}' if e['place'] else ''
        rows += f'<div><span>{escape(txt(lang, e, "period"))}</span><div><h3>{escape(txt(lang, e, "title"))}</h3><p class="exp-org">{escape(txt(lang, e, "org"))}{place}</p>{f"<ul class=exp-points>{points}</ul>" if points else ""}{f"<p class=exp-cases>{cases}</p>" if cases else ""}</div></div>'
    surveys = ''.join(f'<li><span>{escape(txt(lang, s, "period"))}</span><strong>{escape(txt(lang, s, "role"))} · {escape(s["org"])}</strong><em>{escape(txt(lang, s, "what"))}</em></li>' for s in C['SURVEYS'])
    engagement = ''.join(f'<li><strong>{escape(txt(lang, g, "title"))} · {escape(g["org"])}</strong><em>{escape(txt(lang, g, "what"))}</em></li>' for g in C['ENGAGEMENT'])
    body = f'''<section class="wrap split-content"><div class="prose"><h2>{tr(lang, 'En quelques lignes', 'In a few lines')}</h2><p>{tr(lang, 'Je suis économiste, titulaire d’un Master 2 en économie appliquée et politiques de développement de l’Université d’Abomey-Calavi, obtenu en novembre 2026 avec la mention Très bien.', 'I am an economist with a master’s in applied economics and development policy from the University of Abomey-Calavi, awarded in November 2026 with the highest distinction.')}</p><p>{tr(lang, 'Depuis 2021, j’ai participé à des enquêtes de terrain, à des études économiques, au suivi-évaluation de projets et à des analyses statistiques. Je m’intéresse surtout à l’économétrie appliquée, à l’agriculture, à la transformation structurelle et au développement financier en Afrique de l’Ouest.', 'Since 2021 I have worked on field surveys, economic studies, project monitoring and evaluation, and statistical analysis. My main interests are applied econometrics, agriculture, structural transformation and financial development in West Africa.')}</p><h2>{tr(lang, 'Formation', 'Education')}</h2><div class="timeline">{edu}</div><h2>{tr(lang, 'Expériences professionnelles', 'Professional experience')}</h2><div class="timeline exp-timeline">{rows}</div><h2>{tr(lang, 'Enquêtes de terrain', 'Field surveys')}</h2><ul class="compact-list">{surveys}</ul><h2>{tr(lang, 'Engagement associatif', 'Volunteering')}</h2><ul class="compact-list">{engagement}</ul></div><aside class="profile-card"><div class="profile-monogram" aria-hidden="true">{image_asset("desk", sizes="(max-width: 800px) 100vw, 30vw")}<span class="profile-initials">h<span>.</span>a</span></div><h2>Hugues Emmanuel<br>Akounna</h2><p>{tr(lang, *IDENTITY)}</p><dl><div><dt>{tr(lang, 'Basé à', 'Based in')}</dt><dd>Cotonou, {tr(lang, 'Bénin', 'Benin')}</dd></div><div><dt>{tr(lang, 'Formation', 'Education')}</dt><dd>{tr(lang, 'Master 2, mention Très bien (2026)', 'Master’s, highest distinction (2026)')}</dd></div><div><dt>{tr(lang, 'Langues', 'Languages')}</dt><dd>{tr(lang, 'Français courant<br>Anglais en progression (A2)', 'French (fluent)<br>English (developing, A2)')}</dd></div></dl>{cv_button(lang)}{link(route(lang, 'contact'), tr(lang, 'Me contacter', 'Contact me'))}</aside></section>'''
    return pagehead(tr(lang, 'Parcours', 'Background'), tr(lang, 'Formation<br><em>et expériences.</em>', 'Education<br><em>and experience.</em>'), tr(lang, 'Ma formation en économie appliquée, mes expériences professionnelles et mes enquêtes de terrain depuis 2021.', 'My training in applied economics, my professional experience and my field surveys since 2021.')) + body + cta(lang)


def skills(lang):
    groups = ''
    for g in C['SKILLS']:
        rows = ''
        for s in g['items']:
            if s['proof']:
                proof = f'<a href="{route(lang, "projects", pslug(lang, PROJ[s["proof"]]))}">{escape(txt(lang, PROJ[s["proof"]], "title"))} ↗</a>'
            else:
                proof = f'<a href="{route(lang, "about")}">{tr(lang, "Voir le parcours", "See background")} ↗</a>'
            rows += f'<li><strong>{escape(txt(lang, s, "name"))}</strong><em>{escape(txt(lang, s, "context"))}</em>{proof}</li>'
        groups += f'<h2>{escape(txt(lang, g, "group"))}</h2><ul class="skill-table">{rows}</ul>'
    tools = ''.join(f'<div><h3>{escape(txt(lang, g, "group"))}</h3><div class="tool-tags">{"".join(f"<span>{escape(t)}</span>" for t in g["items"])}</div></div>' for g in C['TOOLS'])
    learning = ''
    if C['LEARNING']:
        learning = f'<h2>{tr(lang, "En cours d’apprentissage", "Currently learning")}</h2><ul class="compact-list">' + ''.join(f'<li><span>{escape(x["since"])}</span><strong>{escape(txt(lang, x, "name"))}</strong><em>{escape(txt(lang, x, "detail"))}</em></li>' for x in C['LEARNING']) + '</ul>'
    body = f'<section class="wrap skills-page"><div class="prose">{groups}<h2>{tr(lang, "Outils", "Tools")}</h2><div class="tool-columns three">{tools}</div>{learning}</div></section>'
    return pagehead(tr(lang, 'Compétences', 'Skills'), tr(lang, 'Ce que je sais faire,<br><em>et où le voir.</em>', 'What I can do,<br><em>and where to see it.</em>'), tr(lang, 'Chaque compétence est reliée au travail qui la montre. Cette page évolue avec mes nouveaux projets et les outils que j’apprends.', 'Each skill links to the work that shows it. This page grows with my new projects and the tools I learn.')) + body + cta(lang)


def contact(lang):
    profiles = [('job', tr(lang, 'Un recruteur', 'A recruiter')), ('research', tr(lang, 'Un chercheur ou une institution', 'A researcher or an institution')),
                ('reader', tr(lang, 'Un lecteur du blog', 'A blog reader')), ('other', tr(lang, 'Autre', 'Other'))]
    opts = ''.join(f'<option value="{v}">{escape(l)}</option>' for v, l in profiles)
    form = f'''<form id="contact-form" name="contact" method="POST" action="{route(lang, 'thanks')}" data-netlify="true" netlify-honeypot="bot-field"><input type="hidden" name="form-name" value="contact"><input type="hidden" name="language" value="{lang}"><p class="hidden-field"><label>{tr(lang, 'Ne pas remplir', 'Do not fill')}<input name="bot-field" tabindex="-1" autocomplete="off"></label></p><label>{tr(lang, 'Vous êtes', 'You are')}<select name="profile">{opts}</select></label><div class="form-row"><label>{tr(lang, 'Votre nom', 'Your name')}<input name="name" autocomplete="name" required maxlength="100"></label><label>{tr(lang, 'Votre email', 'Your email')}<input name="email" type="email" autocomplete="email" required maxlength="160"></label></div><label>{tr(lang, 'Organisation', 'Organisation')} <span class="optional">({tr(lang, 'facultatif', 'optional')})</span><input name="organisation" autocomplete="organization" maxlength="140"></label><label data-show-for="job">{tr(lang, 'Intitulé du poste', 'Job title')} <span class="optional">({tr(lang, 'facultatif', 'optional')})</span><input name="role" maxlength="140"></label><label>{tr(lang, 'Votre message', 'Your message')}<textarea name="message" required minlength="10" maxlength="5000" rows="6"></textarea></label><button type="submit" class="btn btn-dark">{tr(lang, 'Envoyer le message', 'Send the message')} <span aria-hidden="true">↗</span></button><p class="form-note">{tr(lang, 'Vos informations servent uniquement à vous répondre.', 'Your details are only used to reply to you.')}</p></form>'''
    return pagehead('Contact', tr(lang, 'Échangeons.', 'Let’s talk.'), tr(lang, 'Un poste, un projet de recherche, une question sur un article : écrivez-moi, je vous réponds par email.', 'A role, a research project, a question about an article: write to me and I will reply by email.')) + f'''<section class="wrap contact-grid"><aside class="contact-primary"><span class="eyebrow">{tr(lang, 'Écrire directement', 'Write directly')}</span><h2>{tr(lang, 'Vous pouvez aussi<br>m’écrire directement.', 'You can also<br>email me directly.')}</h2><a class="email-large" href="mailto:{EMAIL}">{EMAIL} ↗</a><button class="copy-email" type="button" data-copy="{EMAIL}">{tr(lang, 'Copier l’adresse', 'Copy address')} <span aria-hidden="true">⧉</span></button><span class="copy-status" role="status" aria-live="polite"></span><div class="contact-details"><span>◎ Cotonou, {tr(lang, 'Bénin', 'Benin')}</span><a href="{LINKEDIN}" target="_blank" rel="noopener noreferrer">LinkedIn ↗</a></div></aside><div class="contact-composer"><h2>{tr(lang, 'Votre message', 'Your message')}</h2><p>{tr(lang, 'Les champs facultatifs sont indiqués.', 'Optional fields are marked.')}</p>{form}</div></section>'''


def thanks(lang):
    return pagehead(tr(lang, 'Message envoyé', 'Message sent'), tr(lang, 'Merci,<br><em>votre message est bien arrivé.</em>', 'Thank you,<br><em>your message has arrived.</em>'), tr(lang, 'Je vous réponds par email dès que possible.', 'I will reply by email as soon as possible.')) + f'<section class="wrap thanks-actions">{link(route(lang, "blog"), tr(lang, "Lire le blog", "Read the blog"), "btn btn-dark")}{link(route(lang, "home"), tr(lang, "Retour à l’accueil", "Back to home"))}</section>'


# ---------- Output ----------

def write(lang, paths, title, desc, body, active='', ld=None, listed=True, page_class=''):
    here = paths[1] if lang == 'en' else paths[0]
    dest = OUT / here.strip('/') / 'index.html'
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(layout(lang, paths, title, desc, body, active, ld, page_class), encoding='utf-8')
    if listed and (lang == 'fr' or not paths[0]):
        PAGES.append(paths)


def pair(key, fr_slug=None, en_slug=None):
    return (route('fr', key, fr_slug), route('en', key, en_slug))


def feed(lang):
    items = ''.join(f'<item><title>{escape(p["title"])}</title><link>{ORIGIN}{route(lang, "blog", p["slug"])}</link><guid>{ORIGIN}{route(lang, "blog", p["slug"])}</guid><pubDate>{date.fromisoformat(p["date"]).strftime("%a, %d %b %Y")} 08:00:00 +0100</pubDate><description>{escape(p["summary"])}</description></item>' for p in POSTS[lang][:30])
    xml = f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{escape(NAME)} — Blog</title><link>{ORIGIN}{route(lang, "blog")}</link><description>{tr(lang, "Économie appliquée, économétrie et analyse de données", "Applied economics, econometrics and data analysis")}</description><language>{lang}</language>{items}</channel></rss>\n'
    (OUT / route(lang, 'blog').strip('/') / 'feed.xml').write_text(xml, encoding='utf-8')


def redirects():
    old = [('/apropos/', '/parcours/'), ('/expertises/', '/competences/'), ('/ressources/', '/blog/'), ('/publications/', '/blog/'), ('/services/', '/competences/'),
           ('/en/apropos/', '/en/about/'), ('/en/expertises/', '/en/skills/'), ('/en/ressources/', '/en/blog/'), ('/en/publications/', '/en/blog/'),
           ('/en/services/', '/en/skills/'), ('/en/projets/', '/en/projects/')]
    for p in PROJECTS:
        old.append((f'/en/projets/{p["slug"]}/', f'/en/projects/{p["slug_en"]}/'))
    for post in POSTS['fr']:
        old.append((f'/publications/{post["slug"]}/', f'/blog/{post["slug"]}/'))
        if ('en', post.get('translation', '')) in POST:
            old.append((f'/en/publications/{post["slug"]}/', f'/en/blog/{post["translation"]}/'))
    lines = ['# Former addresses, kept so that shared links still work']
    for src, dst in old:
        lines += [f'{src} {dst} 301', f'{src.rstrip("/")} {dst} 301']
    lines.append('/en/* /en/404.html 404')
    (OUT / '_redirects').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def not_found():
    for lang, dest in (('fr', OUT / '404.html'), ('en', OUT / 'en' / '404.html')):
        body = pagehead('404', tr(lang, 'Cette page<br><em>n’existe pas.</em>', 'This page<br><em>does not exist.</em>'), tr(lang, 'L’adresse a peut-être changé.', 'The address may have changed.')) + f'<section class="wrap thanks-actions">{link(route(lang, "home"), tr(lang, "Accueil", "Home"), "btn btn-dark")}{link(route(lang, "blog"), "Blog")}{link(route(lang, "projects"), tr(lang, "Projets", "Projects"))}</section>'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(layout(lang, ('/', '/en/'), '404', tr(lang, 'Page introuvable', 'Page not found'), body), encoding='utf-8')


def sitemap():
    urls = ''
    for fr, en in PAGES:
        alts = ''.join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{ORIGIN}{p}"/>' for l, p in (('fr', fr), ('en', en)) if p)
        urls += ''.join(f'<url><loc>{ORIGIN}{loc}</loc>{alts}</url>' for loc in (fr, en) if loc)
    (OUT / 'sitemap.xml').write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">{urls}</urlset>\n', encoding='utf-8')
    (OUT / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {ORIGIN}/sitemap.xml\n' if INDEXABLE else 'User-agent: *\nDisallow: /\n', encoding='utf-8')


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(BASE / 'assets', OUT / 'assets')
    for lang in ('fr', 'en'):
        write(lang, pair('home'), tr(lang, 'Économiste · analyse de données', 'Economist · data analysis'), tr(lang, 'Hugues Emmanuel Akounna, économiste : blog d’économie appliquée, d’économétrie et d’analyse de données, projets et parcours.', 'Hugues Emmanuel Akounna, economist: a blog on applied economics, econometrics and data analysis, projects and background.'), home(lang), '', person_ld())
        write(lang, pair('blog'), 'Blog', tr(lang, 'Articles, tutoriels et analyses en économétrie, statistiques, finance et économie du développement.', 'Articles, tutorials and analyses on econometrics, statistics, finance and development economics.'), blog_list(lang), 'blog')
        for post in POSTS[lang]:
            paths = post_pair(post)
            ld = {'@context': 'https://schema.org', '@type': 'BlogPosting', 'headline': post['title'], 'datePublished': post['date'], 'inLanguage': lang, 'author': {'@type': 'Person', 'name': NAME}, 'description': post['summary']}
            write(lang, paths, post['title'], post['summary'], post_page(lang, post, paths), 'blog', ld, page_class='page-post')
        write(lang, pair('projects'), tr(lang, 'Projets', 'Projects'), tr(lang, 'Travaux académiques, expériences professionnelles et projets personnels.', 'Academic work, professional experience and personal projects.'), projects_page(lang), 'projects')
        for p in PROJECTS:
            write(lang, pair('projects', p['slug'], p['slug_en']), txt(lang, p, 'title'), txt(lang, p, 'summary'), project_page(lang, p), 'projects')
        write(lang, pair('about'), tr(lang, 'Parcours', 'Background'), tr(lang, 'Formation, expériences professionnelles et enquêtes de terrain.', 'Education, professional experience and field surveys.'), about(lang), 'about', person_ld())
        write(lang, pair('skills'), tr(lang, 'Compétences', 'Skills'), tr(lang, 'Compétences en économétrie, statistiques, collecte et analyse de données, reliées aux travaux qui les montrent.', 'Skills in econometrics, statistics, data collection and analysis, linked to the work that shows them.'), skills(lang), 'skills')
        write(lang, pair('contact'), 'Contact', tr(lang, 'Contacter Hugues Emmanuel Akounna.', 'Contact Hugues Emmanuel Akounna.'), contact(lang), 'contact')
        write(lang, pair('thanks'), tr(lang, 'Message envoyé', 'Message sent'), tr(lang, 'Votre message a bien été envoyé.', 'Your message has been sent.'), thanks(lang), 'contact', listed=False)
        feed(lang)
    not_found()
    redirects()
    sitemap()
    print(f'Built {len(list(OUT.rglob("index.html")))} pages, {len(POSTS["fr"])} French and {len(POSTS["en"])} English articles.')


if __name__ == '__main__':
    main()

"""Build the bilingual portfolio from curated content and shared assets.

Content lives in content.json, site settings (contact, origin, indexing) in
config/site.json. Run: python3 build.py
"""
from pathlib import Path
from html import escape
from urllib.parse import quote
import json
import os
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

POLES = {p['id']: p for p in C['POLES']}
SERVICES = C['SERVICES']
SERVICE = {s['slug']: s for s in SERVICES}
WORK = C['WORK']
WORKS = {w['slug']: w for w in WORK}
INSIGHTS = C['INSIGHTS']

# Section routes: key -> (French path, English path)
R = {
    'home': ('', ''), 'services': ('services', 'services'), 'work': ('realisations', 'work'),
    'experience': ('experiences', 'experience'), 'profile': ('profil', 'about'),
    'insights': ('analyses', 'insights'), 'contact': ('contact', 'contact'), 'thanks': ('merci', 'thanks'),
}
NAV = [('services', 'Services', 'Services'), ('work', 'Réalisations', 'Work'), ('experience', 'Expériences', 'Experience'),
       ('profile', 'Profil', 'About'), ('insights', 'Analyses', 'Insights')]
TAGS = {'Tous': 'All', 'Économie': 'Economics', 'Données': 'Data', 'Développement': 'Development', 'Finance': 'Finance',
        'Agriculture': 'Agriculture', 'Numérique': 'Digital', 'IA': 'AI'}
TYPE_LABEL = {'case': ('Étude de cas', 'Case study'), 'research': ('Recherche', 'Research'),
              'method': ('Fiche méthode', 'Methods note')}
MEDIA = {
    'trade': ('trade-illustration', 2056, 765, 1000),
    'desk': ('research-desk', 1122, 1402, 640),
    'agriculture': ('agriculture-editorial', 1536, 1024, 800),
}
PAGES = []  # (fr_path, en_path) of every generated page, for the sitemap


def tr(lang, fr, en):
    return en if lang == 'en' else fr


def txt(lang, item, key):
    return item[key + '_en'] if lang == 'en' else item[key]


def esc(value):
    return escape(str(value), quote=True)


def route(lang, key, slug=None):
    """Public path of a section (and optional child slug) in one language."""
    section = R[key][1 if lang == 'en' else 0]
    parts = ['en'] if lang == 'en' else []
    if section:
        parts.append(section)
    if slug:
        parts.append(slug)
    return '/' + ''.join(p + '/' for p in parts)


def item_slug(lang, item):
    return item['slug_en'] if lang == 'en' else item['slug']


def tag(lang, value):
    return TAGS.get(value, value) if lang == 'en' else value


def link(href, label, cls='text-link'):
    return f'<a class="{cls}" href="{esc(href)}">{escape(label)} <span aria-hidden="true">↗</span></a>'


def eyebrow(label):
    return f'<p class="eyebrow"><span aria-hidden="true"></span>{escape(label)}</p>'


def tags(lang, values):
    return '<div class="tags">' + ''.join(f'<span>{escape(tag(lang, t))}</span>' for t in values) + '</div>'


def image_asset(name, eager=False, cls='', sizes='(max-width: 800px) 100vw, 50vw'):
    """Decorative illustrations, served in two widths."""
    stem, width, height, small = MEDIA[name]
    priority = 'fetchpriority="high"' if eager else 'loading="lazy"'
    srcset = f'/assets/images/{stem}-{small}.webp {small}w, /assets/images/{stem}.webp {width}w'
    return (f'<img class="{cls}" src="/assets/images/{stem}.webp" srcset="{srcset}" sizes="{sizes}" alt="" '
            f'width="{width}" height="{height}" decoding="async" {priority}>')


def pagehead(label, title, desc):
    return f'<section class="pagehead wrap">{eyebrow(label)}<h1>{title}</h1><p class="lead">{escape(desc)}</p></section>'


def cta(lang, mode='client'):
    if mode == 'recruiter':
        heading = tr(lang, 'Un poste à pourvoir<br>dans votre équipe ?', 'A role to fill<br>in your team?')
        body = tr(lang, 'Écrivez-moi avec l’intitulé du poste et le contexte. Je vous réponds avec les informations utiles à votre recrutement.',
                  'Write to me with the job title and context. I will reply with the information you need for your recruitment.')
        button = link(route(lang, 'contact') + '?profile=job', tr(lang, 'Me contacter pour un poste', 'Contact me about a role'), 'btn btn-lime')
    else:
        heading = tr(lang, 'Une étude, une enquête,<br>une analyse à confier ?', 'A study, a survey<br>or an analysis to run?')
        body = tr(lang, 'Décrivez votre besoin, l’échéance et le contexte. Je vous réponds avec une proposition de démarche et un devis.',
                  'Describe your needs, timeline and context. I will reply with a proposed approach and a quote.')
        button = link(route(lang, 'contact') + '?profile=project', tr(lang, 'Demander un devis', 'Request a quote'), 'btn btn-lime')
    return f'''<section class="cta"><div class="wrap cta-inner"><div>{eyebrow(tr(lang, 'Travailler ensemble', 'Working together'))}<h2>{heading}</h2><p>{body}</p></div>{button}</div></section>'''


def person_ld():
    return {
        '@context': 'https://schema.org', '@type': 'Person', 'name': NAME,
        'jobTitle': 'Économiste du développement · Analyste de données',
        'url': ORIGIN + '/', 'sameAs': [LINKEDIN],
        'address': {'@type': 'PostalAddress', 'addressLocality': 'Cotonou', 'addressCountry': 'BJ'},
        'alumniOf': {'@type': 'CollegeOrUniversity', 'name': 'Université d’Abomey-Calavi'},
        'knowsAbout': ['Économie appliquée', 'Économétrie', 'Analyse de données', 'Suivi-évaluation', 'Politiques publiques', 'Développement'],
    }


def layout(lang, paths, title, description, body, active='', ld=None):
    """paths = (French path, English path) of this page."""
    here, other_path = (paths[1], paths[0]) if lang == 'en' else (paths[0], paths[1])
    other = 'fr' if lang == 'en' else 'en'
    nav = ''.join(f'<a class="nav-link {"active" if k == active else ""}" href="{route(lang, k)}" {"aria-current=page" if k == active else ""}>{en if lang == "en" else fr}</a>' for k, fr, en in NAV)
    switch = f'<a class="lang-switch" href="{other_path}" lang="{other}" hreflang="{other}" aria-label="{tr(lang, "Read this page in English", "Lire cette page en français")}"><span {"class=selected" if lang == "fr" else ""}>FR</span><span aria-hidden="true">/</span><span {"class=selected" if lang == "en" else ""}>EN</span></a>'
    full_title = f'{title} — {NAME}'
    robots = '' if INDEXABLE else '<meta name="robots" content="noindex,nofollow">'
    ld_tag = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>' if ld else ''
    head = (f'<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="color-scheme" content="light">'
            f'<meta name="theme-color" content="#172d43">{robots}<title>{escape(full_title)}</title><meta name="description" content="{esc(description)}">'
            f'<link rel="canonical" href="{ORIGIN}{here}"><link rel="alternate" hreflang="fr" href="{ORIGIN}{paths[0]}"><link rel="alternate" hreflang="en" href="{ORIGIN}{paths[1]}"><link rel="alternate" hreflang="x-default" href="{ORIGIN}{paths[0]}">'
            f'<meta property="og:type" content="website"><meta property="og:site_name" content="{esc(NAME)}"><meta property="og:title" content="{esc(full_title)}"><meta property="og:description" content="{esc(description)}">'
            f'<meta property="og:url" content="{ORIGIN}{here}"><meta property="og:image" content="{ORIGIN}/assets/images/og-default.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
            f'<meta property="og:locale" content="{tr(lang, "fr_FR", "en_GB")}"><meta name="twitter:card" content="summary_large_image">'
            f'<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml"><link rel="stylesheet" href="/assets/style.css"><link rel="stylesheet" href="/assets/premium.css"><script defer src="/assets/site.js"></script>{ld_tag}')
    footer = f'''<footer class="footer"><div class="wrap footer-grid"><div class="footer-intro"><a class="footer-brand" href="{route(lang, 'home')}">Hugues Emmanuel<br>Akounna<span>.</span></a><p>{tr(lang, 'Économiste du développement et analyste de données.<br>Basé en Afrique de l’Ouest, ouvert aux missions internationales.', 'Development economist and data analyst.<br>Based in West Africa, open to international assignments.')}</p><span class="location"><span aria-hidden="true">◎</span> Cotonou, {tr(lang, 'Bénin', 'Benin')}</span></div><div><span class="footer-label">{tr(lang, 'Pour vos projets', 'For your projects')}</span><a href="{route(lang, 'services')}">{tr(lang, 'Services', 'Services')}</a><a href="{route(lang, 'work')}">{tr(lang, 'Réalisations', 'Work')}</a><a href="{route(lang, 'insights')}">{tr(lang, 'Analyses', 'Insights')}</a></div><div><span class="footer-label">{tr(lang, 'Pour les recruteurs', 'For recruiters')}</span><a href="{route(lang, 'experience')}">{tr(lang, 'Expériences', 'Experience')}</a><a href="{route(lang, 'profile')}">{tr(lang, 'Profil et formation', 'Profile and education')}</a></div><div><span class="footer-label">{tr(lang, 'Échanger', 'Connect')}</span><a href="mailto:{EMAIL}">Email ↗</a><a href="{LINKEDIN}" target="_blank" rel="noopener noreferrer">LinkedIn ↗</a><a href="{route(lang, 'contact')}">{tr(lang, 'Contact et devis', 'Contact and quotes')}</a></div></div><div class="wrap foot-bottom"><span>© 2026 {NAME}</span><span>{tr(lang, 'Économie appliquée, données et développement', 'Applied economics, data and development')}</span><a href="#main">{tr(lang, 'Retour en haut', 'Back to top')} ↑</a></div></footer>'''
    return f'''<!doctype html>
<html lang="{lang}"><head>{head}</head>
<body class="page-{active or 'home'}"><a class="skip" href="#main">{tr(lang, 'Aller au contenu', 'Skip to content')}</a>
<header class="site-header"><div class="header-inner"><a class="brand" href="{route(lang, 'home')}" aria-label="{NAME} — {tr(lang, 'accueil', 'home')}"><span class="brand-monogram" aria-hidden="true">h<span>.</span>a</span><span class="brand-name">Hugues Emmanuel<br><strong>Akounna</strong></span></a><nav class="nav" id="site-nav" aria-label="{tr(lang, 'Navigation principale', 'Main navigation')}">{nav}<a class="nav-mobile-contact" href="{route(lang, 'contact')}">{tr(lang, 'Me contacter', 'Contact me')} ↗</a></nav><div class="header-tools">{switch}{link(route(lang, 'contact'), tr(lang, 'Me contacter', 'Contact me'), 'header-contact')}<button class="menu-toggle" type="button" aria-expanded="false" aria-controls="site-nav"><span>Menu</span><span class="menu-icon" aria-hidden="true"><i></i><i></i></span></button></div></div></header>
<main id="main">{body}</main>
{footer}</body></html>'''


# ---------- Shared blocks ----------

def work_card(lang, item, index=0):
    title, summary = txt(lang, item, 'title'), txt(lang, item, 'summary')
    label = tr(lang, *TYPE_LABEL[item['type']])
    pole = txt(lang, POLES[item['pole']], 'title')
    searchable = ' '.join([title, summary, txt(lang, item, 'kind'), pole, item['year'], *(tag(lang, t) for t in item['tags'])])
    href = route(lang, 'work', item_slug(lang, item))
    return f'''<article class="work-card filter-item" data-tags="{esc('|'.join(item['tags']))}" data-search="{esc(searchable)}" data-year="{item['year']}" data-type="{item['type']}"><div class="card-meta"><span>{item['year']}</span><span class="card-type">{escape(txt(lang, item, 'kind'))}</span></div><div class="card-art art-{index % 4}" aria-hidden="true">{image_asset(POLES[item['pole']]['image'], sizes='(max-width: 580px) 100vw, 33vw')}<span>{escape(label.upper())}</span><i></i><b>↗</b></div><div class="card-body"><h3><a href="{href}">{escape(title)}</a></h3><p>{escape(summary)}</p><div class="card-foot">{tags(lang, item['tags'])}{link(href, tr(lang, 'Lire la fiche', 'Read more'))}</div></div></article>'''


def insight_card(lang, item, index=0):
    title, summary = txt(lang, item, 'title'), txt(lang, item, 'summary')
    searchable = ' '.join([title, summary, txt(lang, item, 'kind'), item['year'], *(tag(lang, t) for t in item['tags'])])
    href = route(lang, 'insights', item_slug(lang, item))
    reading = max(1, round(len(' '.join(txt(lang, item, 'paragraphs')).split()) / 180))
    image = ['trade', 'desk', 'agriculture'][index % 3]
    return f'''<article class="work-card filter-item" data-tags="{esc('|'.join(item['tags']))}" data-search="{esc(searchable)}" data-year="{item['year']}" data-type="{item['format']}"><div class="card-meta"><span>{item['year']}</span><span class="card-type">{escape(txt(lang, item, 'kind'))}</span></div><div class="card-art art-{index % 4}" aria-hidden="true">{image_asset(image, sizes='(max-width: 580px) 100vw, 33vw')}<span>{escape(txt(lang, item, 'kind').upper())}</span><i></i><b>Aa</b></div><div class="card-body"><h3><a href="{href}">{escape(title)}</a></h3><p>{escape(summary)}</p><div class="card-foot">{tags(lang, item['tags'])}{link(href, tr(lang, 'Lire l’analyse', 'Read'))}</div></div><span class="reading-time">{reading} min {tr(lang, "de lecture", "read")}</span></article>'''


def filters(lang, items, kind):
    available = ['Tous'] + [t for t in TAGS if t != 'Tous' and any(t in p['tags'] for p in items)]
    buttons = ''.join(f'<button type="button" class="filter-btn {"selected" if i == 0 else ""}" data-filter="{esc(t)}" aria-pressed="{"true" if i == 0 else "false"}">{escape(tag(lang, t))}</button>' for i, t in enumerate(available))
    if kind == 'work':
        options = [('all', tr(lang, 'Tous les types', 'All types')), ('case', tr(lang, 'Études de cas', 'Case studies')), ('research', tr(lang, 'Recherche', 'Research'))]
        cards = ''.join(work_card(lang, p, i) for i, p in enumerate(items))
    else:
        options = [('all', tr(lang, 'Tous les formats', 'All formats')), ('research', tr(lang, 'Résumés de recherche', 'Research summaries')), ('method', tr(lang, 'Fiches méthode', 'Methods notes'))]
        cards = ''.join(insight_card(lang, p, i) for i, p in enumerate(items))
    opts = ''.join(f'<option value="{v}">{label}</option>' for v, label in options)
    return f'''<section class="wrap collection" data-filter-root><div class="filter-heading"><h2>{tr(lang, 'Explorer', 'Explore')}</h2><span class="filter-count" aria-live="polite">{len(items)} {tr(lang, 'résultats', 'results')}</span></div><div class="filter-buttons" role="group" aria-label="{tr(lang, 'Filtrer par thème', 'Filter by topic')}">{buttons}</div><div class="search-row"><label class="search-label"><span class="search-icon" aria-hidden="true">⌕</span><span class="sr-only">{tr(lang, 'Rechercher un sujet, une méthode, un mot-clé', 'Search a topic, method or keyword')}</span><input type="search" class="filter-search" placeholder="{tr(lang, 'Rechercher un sujet, une méthode…', 'Search a topic or method…')}"></label><label class="select-label"><span>{tr(lang, 'Type', 'Type')}</span><select class="filter-type">{opts}</select></label><label class="select-label"><span>{tr(lang, 'Trier', 'Sort')}</span><select class="filter-sort"><option value="newest">{tr(lang, 'Plus récents', 'Newest first')}</option><option value="oldest">{tr(lang, 'Plus anciens', 'Oldest first')}</option><option value="title">{tr(lang, 'Titre A-Z', 'Title A-Z')}</option></select></label></div><noscript><p class="article-note">{tr(lang, 'Tous les contenus sont affichés ci-dessous. Activez JavaScript pour utiliser les filtres.', 'Everything is listed below. Enable JavaScript to use the filters.')}</p></noscript><div class="cards-grid">{cards}</div><div class="empty-state" hidden><span aria-hidden="true">⌕</span><h3>{tr(lang, 'Aucun résultat pour ces critères.', 'No matches for these filters.')}</h3><p>{tr(lang, 'Essayez un autre thème ou un mot-clé plus court.', 'Try another topic or a shorter keyword.')}</p><button type="button" class="reset-filters btn btn-dark">{tr(lang, 'Réinitialiser les filtres', 'Reset filters')} ↗</button></div></section>'''


def process(lang, title=None):
    steps = [(tr(lang, 'Cadrer', 'Scope'), tr(lang, 'Nous précisons la question, les données disponibles, les livrables et l’échéance.', 'We define the question, the available data, the outputs and the timeline.')),
             (tr(lang, 'Analyser', 'Analyse'), tr(lang, 'Je collecte ou prépare les données et je réalise l’analyse, avec les vérifications nécessaires.', 'I collect or prepare the data and carry out the analysis, with the checks it requires.')),
             (tr(lang, 'Restituer', 'Report'), tr(lang, 'Je vous remets les livrables et vous explique les résultats et leurs limites.', 'I deliver the outputs and explain the findings and their limits.'))]
    heading = title or tr(lang, 'Comment je travaille', 'How I work')
    return f'<section class="wrap process-section"><h2>{heading}</h2><div class="process-grid">' + ''.join(f'<div><span>0{i + 1}</span><h3>{t}</h3><p>{d}</p></div>' for i, (t, d) in enumerate(steps)) + '</div></section>'


# ---------- Pages ----------

def home(lang):
    poles_chips = ''.join(f'<span class="orbit-label">{escape(txt(lang, p, "title").split(" et ")[0].split(" and ")[0])}</span>' for p in C['POLES'])
    visual = f'''<aside class="research-visual"><div class="visual-top"><span>{tr(lang, 'Ce que je fais', 'What I do')}</span></div><div class="orbit">{poles_chips}</div><div class="visual-bottom"><span class="research-number">2021</span><span>{tr(lang, 'Sur le terrain depuis 2021', 'In the field since 2021')}<small>{tr(lang, 'Enquêtes · études · suivi-évaluation', 'Surveys · studies · M&E')}</small></span></div></aside>'''
    hero = f'''<section class="hero wrap">{image_asset("trade", eager=True, cls="hero-backdrop", sizes="100vw")}<div class="hero-grid"><div class="hero-copy">{eyebrow(tr(lang, 'Économiste du développement · Analyste de données', 'Development economist · Data analyst'))}<h1>{tr(lang, 'Des données fiables<br><em>pour des décisions<br>économiques solides.</em>', 'Reliable data<br><em>for sound economic<br>decisions.</em>')}</h1><p class="hero-intro">{tr(lang, 'Je suis Hugues Emmanuel Akounna. J’accompagne les institutions, les cabinets et les entreprises, de la collecte des données jusqu’à l’analyse économétrique et au rapport final.', 'I am Hugues Emmanuel Akounna. I support institutions, consultancies and businesses, from data collection to econometric analysis and the final report.')}</p><div class="hero-actions">{link(route(lang, 'services'), tr(lang, 'Confier une mission', 'Work with me'), 'btn btn-dark')}{link(route(lang, 'experience'), tr(lang, 'Voir mon parcours', 'See my experience'))}</div><p class="hero-location"><span class="status-dot" aria-hidden="true"></span>{tr(lang, 'Basé à Cotonou · missions au Bénin, en Afrique de l’Ouest et à distance', 'Based in Cotonou · assignments in Benin, West Africa and remotely')}</p></div>{visual}</div></section>'''
    proofs = tr(lang, ['Master 2 · mention Très bien', 'Sur le terrain depuis 2021', 'Enquêtes pour l’INStaD, des ONG et des cabinets', 'Études pour des programmes de développement'],
                ['Master’s · highest distinction', 'In the field since 2021', 'Surveys for INStaD, NGOs and consultancies', 'Studies for development programmes'])
    strip = f'''<div class="scope-strip"><div class="wrap"><span>{tr(lang, 'En bref', 'At a glance')}</span><p>{'<i>+</i>'.join(escape(p) for p in proofs)}</p></div></div>'''
    audience = f'''<section class="section wrap"><div class="audience-grid"><article class="audience-card audience-dark">{eyebrow(tr(lang, 'Pour les organisations qui recrutent', 'For organisations hiring'))}<h2>{tr(lang, 'Un économiste<br>opérationnel.', 'A hands-on<br>economist.')}</h2><p>{tr(lang, 'Formation en économie appliquée, expérience du conseil, du suivi-évaluation et des enquêtes de terrain.', 'Trained in applied economics, with experience in consulting, monitoring and evaluation, and field surveys.')}</p><ul><li><a href="{route(lang, 'experience')}">{tr(lang, 'Expériences professionnelles', 'Professional experience')}</a></li><li><a href="{route(lang, 'profile')}">{tr(lang, 'Formation et méthodes', 'Education and methods')}</a></li><li><a href="{route(lang, 'work')}">{tr(lang, 'Réalisations', 'Work samples')}</a></li></ul>{link(route(lang, 'experience'), tr(lang, 'Voir mon parcours', 'See my experience'), 'btn btn-lime')}</article><article class="audience-card">{eyebrow(tr(lang, 'Pour vos études et projets', 'For your studies and projects'))}<h2>{tr(lang, 'Des missions<br>clés en main.', 'Assignments<br>delivered end to end.')}</h2><p>{tr(lang, 'Enquêtes, analyses économétriques, études sectorielles, suivi-évaluation et analyse budgétaire, avec des livrables définis à l’avance.', 'Surveys, econometric analysis, sector studies, monitoring and evaluation, and budget analysis, with outputs agreed up front.')}</p><ul>{''.join(f'<li><a href="{route(lang, "services", item_slug(lang, s))}">{escape(txt(lang, s, "title"))}</a></li>' for s in SERVICES[:3])}</ul>{link(route(lang, 'services'), tr(lang, 'Voir les offres', 'See the services'), 'btn btn-dark')}</article></div></section>'''
    poles = f'''<section class="section band"><div class="wrap"><div class="section-heading"><div>{eyebrow(tr(lang, 'Expertise', 'Expertise'))}<h2>{tr(lang, 'Quatre domaines,<br><em>un même souci de rigueur.</em>', 'Four areas,<br><em>one standard of rigour.</em>')}</h2></div>{link(route(lang, 'services'), tr(lang, 'Toutes les offres', 'All services'))}</div><div class="topic-grid four">{''.join(f'<a href="{route(lang, "services", item_slug(lang, SERVICE[p["service"]]))}"><span class="topic-num">0{i + 1}</span><h3>{escape(txt(lang, p, "title"))}</h3><p>{escape(txt(lang, p, "summary"))}</p><span class="topic-image" aria-hidden="true">{image_asset(p["image"], sizes="(max-width: 800px) 100vw, 25vw")}</span><span class="topic-arrow" aria-hidden="true">↗</span></a>' for i, p in enumerate(C["POLES"]))}</div></div></section>'''
    featured = [WORKS[s] for s in ('referentiel-orange', 'digitalisation-cedeao', 'analyse-budgetaire-federations')]
    cases = f'''<section class="section wrap"><div class="section-heading"><div>{eyebrow(tr(lang, 'Réalisations', 'Work'))}<h2>{tr(lang, 'Des missions<br><em>et des recherches concrètes.</em>', 'Real assignments<br><em>and research.</em>')}</h2></div>{link(route(lang, 'work'), tr(lang, 'Toutes les réalisations', 'All work'))}</div><div class="cards-grid three">{''.join(work_card(lang, w, i) for i, w in enumerate(featured))}</div></section>'''
    notes = f'''<section class="section band"><div class="wrap"><div class="section-heading"><div>{eyebrow(tr(lang, 'Analyses', 'Insights'))}<h2>{tr(lang, 'Notes d’analyse<br><em>et fiches méthode.</em>', 'Analysis<br><em>and methods notes.</em>')}</h2></div>{link(route(lang, 'insights'), tr(lang, 'Toutes les analyses', 'All insights'))}</div><div class="notes-list">{''.join(f'<a href="{route(lang, "insights", item_slug(lang, p))}"><span class="note-thumb" aria-hidden="true">{image_asset(["trade", "desk", "agriculture"][i % 3], sizes="(max-width: 800px) 100vw, 33vw")}</span><span class="note-num">{i + 1:02d}</span><div><span class="card-meta">{escape(txt(lang, p, "kind"))}</span><h3>{escape(txt(lang, p, "title"))}</h3></div><span class="note-arrow" aria-hidden="true">↗</span></a>' for i, p in enumerate(INSIGHTS))}</div></div></section>'''
    return hero + strip + audience + poles + cases + process(lang) + notes + cta(lang)


def services(lang):
    cards = ''.join(f'<article class="service-card"><span class="row-num">0{i + 1}</span><h2>{escape(txt(lang, s, "title"))}</h2><p>{escape(txt(lang, s, "summary"))}</p><div class="service-output"><span>{tr(lang, "Pour qui", "For")}</span>{escape(txt(lang, s, "audience"))}</div>{link(route(lang, "services", item_slug(lang, s)), tr(lang, "Voir l’offre", "See the service"))}</article>' for i, s in enumerate(SERVICES))
    cards += f'<article class="service-card"><span class="row-num">+</span><h2>{tr(lang, "Rapports et restitution", "Reports and presentation")}</h2><p>{tr(lang, "Rédaction et relecture de rapports, présentations et visualisation de données. En complément d’une offre ou seul.", "Writing and editing reports, presentations and data visualisation. As an add-on or on its own.")}</p><div class="service-output"><span>{tr(lang, "Pour qui", "For")}</span>{tr(lang, "Équipes qui doivent présenter leurs résultats", "Teams that need to present their results")}</div>{link(route(lang, "contact") + "?profile=project&service=rapports", tr(lang, "En discuter", "Discuss"))}</article>'
    formats = [(tr(lang, 'Mission ponctuelle', 'One-off assignment'), tr(lang, 'Une étude, une enquête ou une analyse, avec un livrable et une échéance fixés au départ.', 'A study, survey or analysis with an output and a deadline agreed at the start.')),
               (tr(lang, 'Appui à un cabinet', 'Support for a consultancy'), tr(lang, 'Je renforce votre équipe sur la collecte, l’analyse ou la rédaction, sous votre coordination.', 'I strengthen your team on data collection, analysis or writing, under your coordination.')),
               (tr(lang, 'Accompagnement de projet', 'Project support'), tr(lang, 'Un appui régulier au suivi-évaluation ou à l’analyse sur la durée d’un projet.', 'Regular support with monitoring, evaluation or analysis over the life of a project.'))]
    formats_html = f'<section class="wrap process-section"><h2>{tr(lang, "Formats d’intervention", "Ways of working together")}</h2><div class="process-grid">' + ''.join(f'<div><span>0{i + 1}</span><h3>{t}</h3><p>{d}</p></div>' for i, (t, d) in enumerate(formats)) + f'</div><p class="quote-note">{tr(lang, "Chaque mission fait l’objet d’un devis, établi à partir de votre besoin.", "Every assignment is quoted individually, based on your needs.")}</p></section>'
    return pagehead(tr(lang, 'Services', 'Services'), tr(lang, 'Des offres claires,<br><em>des livrables définis.</em>', 'Clear services,<br><em>defined outputs.</em>'), tr(lang, 'J’accompagne les institutions, les projets de développement, les cabinets et les entreprises sur cinq types de missions. Chaque offre précise ce que je livre et comment nous travaillons.', 'I support institutions, development projects, consultancies and businesses on five types of assignment. Each service sets out what I deliver and how we work.')) + f'<section class="wrap service-grid">{cards}</section>' + formats_html + process(lang) + cta(lang)


def service_page(lang, s):
    faq = [(tr(lang, 'Quels sont les délais ?', 'How long does it take?'), tr(lang, 'Ils dépendent du volume de travail. Nous les fixons ensemble au moment du devis.', 'It depends on the volume of work. We agree on it when preparing the quote.')),
           (tr(lang, 'Mes données restent-elles confidentielles ?', 'Will my data stay confidential?'), tr(lang, 'Oui. Les données et documents que vous me confiez ne sont ni diffusés ni publiés sans votre accord écrit.', 'Yes. The data and documents you share are never circulated or published without your written consent.')),
           (tr(lang, 'Travaillez-vous à distance ?', 'Do you work remotely?'), tr(lang, 'Oui pour l’analyse, la rédaction et le suivi. La collecte de terrain s’organise selon la zone d’intervention.', 'Yes for analysis, writing and follow-up. Fieldwork is organised according to the area concerned.'))]
    sections = [
        ('besoin', tr(lang, 'Le besoin', 'The need'), f'<p>{escape(txt(lang, s, "problem"))}</p>'),
        ('livrables', tr(lang, 'Ce que je livre', 'What I deliver'), '<ul class="check-list">' + ''.join(f'<li>{escape(d)}</li>' for d in txt(lang, s, 'deliverables')) + '</ul>'),
        ('deroule', tr(lang, 'Le déroulé', 'How it works'), '<ol class="step-list">' + ''.join(f'<li>{escape(d)}</li>' for d in txt(lang, s, 'steps')) + '</ol>'),
        ('experience', tr(lang, 'Mon expérience', 'My experience'), f'<p>{escape(txt(lang, s, "proof"))}</p>'),
        ('questions', tr(lang, 'Questions fréquentes', 'Frequently asked questions'), ''.join(f'<details><summary>{q}</summary><p>{a}</p></details>' for q, a in faq)),
    ]
    prose = ''.join(f'<section id="{i}"><span class="section-num">{n + 1:02d}</span><h2>{h}</h2>{b}</section>' for n, (i, h, b) in enumerate(sections))
    quote_href = route(lang, 'contact') + '?profile=project&service=' + quote(s['slug'])
    aside = f'''<aside class="detail-aside"><span class="aside-label">{tr(lang, 'Cette offre', 'This service')}</span><dl><div><dt>{tr(lang, 'Pour qui', 'For')}</dt><dd>{escape(txt(lang, s, 'audience'))}</dd></div><div><dt>{tr(lang, 'Outils', 'Tools')}</dt><dd>{' · '.join(escape(t) for t in s['tools'])}</dd></div><div><dt>{tr(lang, 'Tarif', 'Price')}</dt><dd>{tr(lang, 'Sur devis', 'On quotation')}</dd></div></dl>{link(quote_href, tr(lang, 'Demander un devis', 'Request a quote'), 'btn btn-dark')}</aside>'''
    related = [WORKS[c] for c in s['cases']]
    rel = f'<section class="section band"><div class="wrap"><h2 class="band-title">{tr(lang, "Réalisations liées", "Related work")}</h2><div class="cards-grid">' + ''.join(work_card(lang, w, i) for i, w in enumerate(related)) + '</div></div></section>'
    head = f'<div class="wrap detail-breadcrumb">{link(route(lang, "services"), tr(lang, "Toutes les offres", "All services"))}</div>' + pagehead(tr(lang, 'Offre', 'Service'), escape(txt(lang, s, 'title')), txt(lang, s, 'summary'))
    return head + f'<section class="wrap detail-layout"><article class="article-prose">{prose}</article>{aside}</section>' + rel + cta(lang)


def work_list(lang):
    order = sorted(WORK, key=lambda w: (w['type'] != 'case', -int(w['year'])))
    return pagehead(tr(lang, 'Réalisations', 'Work'), tr(lang, 'Études de cas<br><em>et travaux de recherche.</em>', 'Case studies<br><em>and research.</em>'), tr(lang, 'Chaque fiche présente le contexte, mon rôle, la démarche et les livrables. Les missions pour des clients sont anonymisées lorsque la confidentialité l’exige.', 'Each page sets out the context, my role, the approach and the outputs. Client assignments are anonymised where confidentiality requires it.')) + filters(lang, order, 'work') + cta(lang)


def work_page(lang, w):
    sections = [('contexte', tr(lang, 'Le contexte', 'Context'), f'<p>{escape(txt(lang, w, "context"))}</p>'),
                ('role', tr(lang, 'Mon rôle', 'My role'), f'<p>{escape(txt(lang, w, "role"))}</p>'),
                ('demarche', tr(lang, 'La démarche', 'Approach'), f'<p>{escape(txt(lang, w, "method"))}</p>'),
                ('livrables', tr(lang, 'Les livrables', 'Outputs'), '<ul class="check-list">' + ''.join(f'<li>{escape(d)}</li>' for d in txt(lang, w, 'deliverables')) + '</ul>')]
    if txt(lang, w, 'result'):
        sections.append(('resultat', tr(lang, 'Le résultat', 'Outcome'), f'<p>{escape(txt(lang, w, "result"))}</p>'))
    prose = ''.join(f'<section id="{i}"><span class="section-num">{n + 1:02d}</span><h2>{h}</h2>{b}</section>' for n, (i, h, b) in enumerate(sections))
    service = SERVICE[w['service']]
    aside = f'''<aside class="detail-aside"><span class="aside-label">{tr(lang, 'En bref', 'At a glance')}</span><nav aria-label="{tr(lang, 'Sommaire', 'Contents')}">{''.join(f'<a href="#{i}">{escape(h)}</a>' for i, h, b in sections)}</nav><dl><div><dt>{tr(lang, 'Type', 'Type')}</dt><dd>{escape(tr(lang, *TYPE_LABEL[w['type']]))}</dd></div><div><dt>{tr(lang, 'Cadre', 'Setting')}</dt><dd>{escape(txt(lang, w, 'frame'))}</dd></div><div><dt>{tr(lang, 'Année', 'Year')}</dt><dd>{w['year']}</dd></div><div><dt>{tr(lang, 'Offre liée', 'Related service')}</dt><dd><a href="{route(lang, 'services', item_slug(lang, service))}">{escape(txt(lang, service, 'title'))}</a></dd></div></dl>{tags(lang, w['tags'])}{link(route(lang, 'contact') + '?profile=project&project=' + quote(txt(lang, w, 'title')), tr(lang, 'Un besoin similaire ?', 'A similar need?'), 'btn btn-dark')}</aside>'''
    related = [r for r in WORK if r is not w and r['pole'] == w['pole']][:1] + [r for r in WORK if r is not w and r['pole'] != w['pole']][:1]
    head = f'<div class="wrap detail-breadcrumb">{link(route(lang, "work"), tr(lang, "Toutes les réalisations", "All work"))}</div>' + pagehead(txt(lang, w, 'kind'), escape(txt(lang, w, 'title')), txt(lang, w, 'summary'))
    body = f'<div class="wrap detail-visual" aria-hidden="true">{image_asset(POLES[w["pole"]]["image"], sizes="100vw")}</div><section class="wrap detail-layout"><article class="article-prose">{prose}<div class="article-note"><strong>{tr(lang, "Statut", "Status")}</strong><p>{escape(txt(lang, w, "status"))}</p></div></article>{aside}</section>'
    rel = f'<section class="section band"><div class="wrap"><h2 class="band-title">{tr(lang, "Autres réalisations", "More work")}</h2><div class="cards-grid">' + ''.join(work_card(lang, r, i) for i, r in enumerate(related)) + '</div></div></section>'
    return head + body + rel + cta(lang)


def cv_button(lang):
    pdf = BASE / 'assets' / 'cv' / f'hugues-emmanuel-akounna-cv-{lang}.pdf'
    if pdf.exists():
        return link(f'/assets/cv/{pdf.name}', tr(lang, 'Télécharger le CV (PDF)', 'Download the CV (PDF)'), 'btn btn-dark')
    return ''


def experience(lang):
    rows = ''
    for e in C['EXPERIENCES']:
        points = ''.join(f'<li>{escape(p)}</li>' for p in txt(lang, e, 'points'))
        cases = ''.join(f'<a href="{route(lang, "work", item_slug(lang, WORKS[c]))}">{escape(txt(lang, WORKS[c], "title"))} ↗</a>' for c in e['cases'])
        rows += f'<div><span>{escape(txt(lang, e, "period"))}</span><div><h3>{escape(txt(lang, e, "title"))}</h3><p class="exp-org">{escape(txt(lang, e, "org"))}{" · " + escape(e["place"]) if e["place"] else ""}</p>{f"<ul class=exp-points>{points}</ul>" if points else ""}{f"<p class=exp-cases>{cases}</p>" if cases else ""}</div></div>'
    surveys = ''.join(f'<li><span>{escape(txt(lang, s, "period"))}</span><strong>{escape(txt(lang, s, "role"))} · {escape(s["org"])}</strong><em>{escape(txt(lang, s, "what"))}</em></li>' for s in C['SURVEYS'])
    engagement = ''.join(f'<li><strong>{escape(txt(lang, g, "title"))} · {escape(g["org"])}</strong><em>{escape(txt(lang, g, "what"))}</em></li>' for g in C['ENGAGEMENT'])
    cv = cv_button(lang)
    body = f'''<section class="wrap split-content"><div class="prose"><h2>{tr(lang, 'Postes et missions', 'Roles and assignments')}</h2><div class="timeline exp-timeline">{rows}</div><h2>{tr(lang, 'Enquêtes de terrain', 'Field surveys')}</h2><ul class="compact-list">{surveys}</ul><h2>{tr(lang, 'Engagement associatif', 'Volunteering')}</h2><ul class="compact-list">{engagement}</ul></div><aside class="profile-card">{eyebrow(tr(lang, 'Pour les recruteurs', 'For recruiters'))}<h2>{tr(lang, 'En résumé', 'In short')}</h2><dl><div><dt>{tr(lang, 'Profil', 'Profile')}</dt><dd>{tr(lang, 'Économiste du développement · Analyste de données', 'Development economist · Data analyst')}</dd></div><div><dt>{tr(lang, 'Formation', 'Education')}</dt><dd>{tr(lang, 'Master 2, mention Très bien (2026)', 'Master’s, highest distinction (2026)')}</dd></div><div><dt>{tr(lang, 'Domaines', 'Areas')}</dt><dd>{tr(lang, 'Études économiques · données et économétrie · suivi-évaluation · finance', 'Economic studies · data and econometrics · M&E · finance')}</dd></div><div><dt>{tr(lang, 'Basé à', 'Based in')}</dt><dd>Cotonou, {tr(lang, 'Bénin', 'Benin')}</dd></div></dl>{cv}{link(route(lang, 'profile'), tr(lang, 'Formation et méthodes', 'Education and methods'))}</aside></section>'''
    return pagehead(tr(lang, 'Expériences', 'Experience'), tr(lang, 'Du terrain<br><em>à l’analyse.</em>', 'From fieldwork<br><em>to analysis.</em>'), tr(lang, 'Conseil, suivi-évaluation, administration publique et enquêtes de terrain : mon parcours professionnel depuis 2021.', 'Consulting, monitoring and evaluation, public administration and field surveys: my professional path since 2021.')) + body + cta(lang, 'recruiter')


def profile(lang):
    edu = ''.join(f'<div><span>{e["year"]}</span><div><h3>{escape(txt(lang, e, "title"))}</h3><p>{escape(txt(lang, e, "school"))}. {escape(txt(lang, e, "detail"))}</p><p class="exp-cases"><a href="{route(lang, "work", item_slug(lang, WORKS[e["work"]]))}">{tr(lang, "Voir la fiche du mémoire", "See the thesis page")} ↗</a></p></div></div>' for e in C['EDUCATION'])
    methods = tr(lang, ['Économétrie de panel et séries temporelles', 'Statistiques descriptives et inférentielles', 'Enquêtes par questionnaire et échantillonnage', 'Entretiens et groupes de discussion', 'Analyse de chaînes de valeur, coûts et rentabilité', 'Construction et suivi d’indicateurs'],
                 ['Panel and time-series econometrics', 'Descriptive and inferential statistics', 'Questionnaire surveys and sampling', 'Interviews and focus groups', 'Value chain, cost and profitability analysis', 'Indicator design and monitoring'])
    tools = ''.join(f'<div><h3>{escape(txt(lang, g, "group"))}</h3><div class="tool-tags">{"".join(f"<span>{escape(t)}</span>" for t in g["items"])}</div></div>' for g in C['TOOLS'])
    cv = cv_button(lang)
    body = f'''<section class="wrap split-content"><div class="prose"><h2>{tr(lang, 'En quelques lignes', 'In a few lines')}</h2><p>{tr(lang, 'Je suis économiste du développement et analyste de données, diplômé d’un Master 2 en économie appliquée et politiques de développement de l’Université d’Abomey-Calavi, obtenu avec la mention Très bien.', 'I am a development economist and data analyst, with a master’s degree in applied economics and development policy from the University of Abomey-Calavi, awarded the highest distinction.')}</p><p>{tr(lang, 'Depuis 2021, j’ai travaillé sur des enquêtes de terrain, des études économiques pour des programmes de développement, le suivi-évaluation de projets et l’analyse économétrique. Je m’intéresse en particulier à l’agriculture, à la transformation structurelle et au financement du développement en Afrique de l’Ouest.', 'Since 2021 I have worked on field surveys, economic studies for development programmes, project monitoring and evaluation, and econometric analysis. I focus in particular on agriculture, structural transformation and development finance in West Africa.')}</p><h2>{tr(lang, 'Formation', 'Education')}</h2><div class="timeline">{edu}</div><h2>{tr(lang, 'Méthodes', 'Methods')}</h2><ul class="skill-list">{''.join(f'<li>{escape(m)}</li>' for m in methods)}</ul><h2>{tr(lang, 'Outils', 'Tools')}</h2><div class="tool-columns three">{tools}</div></div><aside class="profile-card"><div class="profile-monogram" aria-hidden="true">{image_asset("desk", sizes="(max-width: 800px) 100vw, 30vw")}<span class="profile-initials">h<span>.</span>a</span></div><h2>Hugues Emmanuel<br>Akounna</h2><p>{tr(lang, 'Économiste du développement · Analyste de données', 'Development economist · Data analyst')}</p><dl><div><dt>{tr(lang, 'Basé à', 'Based in')}</dt><dd>Cotonou, {tr(lang, 'Bénin', 'Benin')}</dd></div><div><dt>{tr(lang, 'Langues', 'Languages')}</dt><dd>{tr(lang, 'Français courant<br>Anglais en progression (A2)', 'French (fluent)<br>English (developing, A2)')}</dd></div><div><dt>{tr(lang, 'Ouvert à', 'Open to')}</dt><dd>{tr(lang, 'Postes, missions de conseil et projets de recherche', 'Roles, consulting assignments and research projects')}</dd></div></dl>{cv}{link(route(lang, 'experience'), tr(lang, 'Voir mes expériences', 'See my experience'), 'btn btn-dark')}</aside></section>'''
    return pagehead(tr(lang, 'Profil', 'About'), tr(lang, 'Économie appliquée,<br><em>données et terrain.</em>', 'Applied economics,<br><em>data and fieldwork.</em>'), tr(lang, 'Ma formation, mes méthodes et mes outils.', 'My education, methods and tools.')) + body + cta(lang, 'recruiter')


def insights_list(lang):
    return pagehead(tr(lang, 'Analyses', 'Insights'), tr(lang, 'Notes d’analyse<br><em>et fiches méthode.</em>', 'Analysis<br><em>and methods notes.</em>'), tr(lang, 'Des résumés de mes recherches et des fiches tirées de ma pratique. Le statut de chaque texte est indiqué sur sa page.', 'Summaries of my research and notes drawn from my practice. Each page states the status of the text.')) + filters(lang, INSIGHTS, 'insights') + cta(lang)


def insight_page(lang, p):
    paras = txt(lang, p, 'paragraphs')
    read = max(1, round(len(' '.join(paras).split()) / 180))
    prose = ''.join(f'<p>{escape(t)}</p>' for t in paras)
    idx = INSIGHTS.index(p)
    return f'<div class="wrap detail-breadcrumb">{link(route(lang, "insights"), tr(lang, "Toutes les analyses", "All insights"))}<span>{read} min {tr(lang, "de lecture", "read")}</span></div>' + pagehead(txt(lang, p, 'kind'), escape(txt(lang, p, 'title')), txt(lang, p, 'summary')) + f'''<div class="wrap detail-visual note-visual" aria-hidden="true">{image_asset(["trade", "desk", "agriculture"][idx % 3], sizes="100vw")}</div><section class="wrap detail-layout"><article class="article-prose note-prose">{prose}<div class="article-note"><strong>{tr(lang, 'À propos de ce texte', 'About this text')}</strong><p>{escape(txt(lang, p, 'source'))}</p></div><div class="article-end"><span>{tr(lang, 'Vous souhaitez en discuter ?', 'Would you like to discuss this?')}</span>{link(route(lang, 'contact') + '?profile=research&project=' + quote(txt(lang, p, 'title')), tr(lang, 'En discuter', 'Discuss this'))}</div></article><aside class="detail-aside"><span class="aside-label">{NAME}</span><p>{tr(lang, 'Économiste du développement · Analyste de données', 'Development economist · Data analyst')}</p><dl><div><dt>{tr(lang, 'Année', 'Year')}</dt><dd>{p['year']}</dd></div><div><dt>{tr(lang, 'Lecture', 'Reading time')}</dt><dd>{read} min</dd></div></dl>{tags(lang, p['tags'])}<hr>{link(route(lang, 'services'), tr(lang, 'Voir mes services', 'See my services'))}</aside></section>''' + cta(lang)


def contact(lang):
    profiles = [('project', tr(lang, 'Un client avec un projet', 'A client with a project')), ('job', tr(lang, 'Une organisation qui recrute', 'An organisation hiring')),
                ('research', tr(lang, 'Un partenaire de recherche', 'A research partner')), ('other', tr(lang, 'Autre', 'Other'))]
    service_opts = [('', tr(lang, 'Je ne sais pas encore', 'Not sure yet'))] + [(s['slug'], txt(lang, s, 'title')) for s in SERVICES] + [('rapports', tr(lang, 'Rapports et restitution', 'Reports and presentation'))]
    p_opts = ''.join(f'<option value="{v}">{escape(l)}</option>' for v, l in profiles)
    s_opts = ''.join(f'<option value="{v}">{escape(l)}</option>' for v, l in service_opts)
    form = f'''<form id="contact-form" name="contact" method="POST" action="{route(lang, 'thanks')}" data-netlify="true" netlify-honeypot="bot-field"><input type="hidden" name="form-name" value="contact"><input type="hidden" name="language" value="{lang}"><p class="hidden-field"><label>{tr(lang, 'Ne pas remplir', 'Do not fill')}<input name="bot-field" tabindex="-1" autocomplete="off"></label></p><label>{tr(lang, 'Vous êtes', 'You are')}<select name="profile">{p_opts}</select></label><div class="form-row"><label>{tr(lang, 'Votre nom', 'Your name')}<input name="name" autocomplete="name" required maxlength="100"></label><label>{tr(lang, 'Votre email', 'Your email')}<input name="email" type="email" autocomplete="email" required maxlength="160"></label></div><label>{tr(lang, 'Organisation', 'Organisation')} <span class="optional">({tr(lang, 'facultatif', 'optional')})</span><input name="organisation" autocomplete="organization" maxlength="140"></label><div class="form-row" data-show-for="project"><label>{tr(lang, 'Type de mission', 'Type of assignment')}<select name="service">{s_opts}</select></label><label>{tr(lang, 'Échéance souhaitée', 'Desired deadline')} <span class="optional">({tr(lang, 'facultatif', 'optional')})</span><input name="deadline" maxlength="80"></label></div><label data-show-for="job">{tr(lang, 'Intitulé du poste', 'Job title')} <span class="optional">({tr(lang, 'facultatif', 'optional')})</span><input name="role" maxlength="140"></label><label>{tr(lang, 'Votre message', 'Your message')}<textarea name="message" required minlength="10" maxlength="5000" rows="6" placeholder="{tr(lang, 'Contexte, besoin, livrables attendus…', 'Context, needs, expected outputs…')}"></textarea></label><button type="submit" class="btn btn-dark">{tr(lang, 'Envoyer le message', 'Send the message')} <span aria-hidden="true">↗</span></button><p class="form-note">{tr(lang, 'Je vous réponds par email. Vos informations servent uniquement à vous répondre.', 'I will reply by email. Your details are only used to reply to you.')}</p></form>'''
    return pagehead(tr(lang, 'Contact', 'Contact'), tr(lang, 'Parlons de<br><em>votre projet.</em>', 'Let’s talk about<br><em>your project.</em>'), tr(lang, 'Une mission, un poste ou un projet de recherche : décrivez votre besoin, je vous réponds par email.', 'An assignment, a role or a research project: tell me what you need and I will reply by email.')) + f'''<section class="wrap contact-grid"><aside class="contact-primary"><span class="eyebrow">{tr(lang, 'Écrire directement', 'Write directly')}</span><h2>{tr(lang, 'Vous pouvez aussi<br>m’écrire directement.', 'You can also<br>email me directly.')}</h2><a class="email-large" href="mailto:{EMAIL}">{EMAIL} ↗</a><button class="copy-email" type="button" data-copy="{EMAIL}">{tr(lang, 'Copier l’adresse', 'Copy address')} <span aria-hidden="true">⧉</span></button><span class="copy-status" role="status" aria-live="polite"></span><div class="contact-details"><span>◎ Cotonou, {tr(lang, 'Bénin', 'Benin')}</span><span>{tr(lang, 'Missions sur place et à distance', 'On-site and remote assignments')}</span><a href="{LINKEDIN}" target="_blank" rel="noopener noreferrer">LinkedIn ↗</a></div></aside><div class="contact-composer"><h2>{tr(lang, 'Votre message', 'Your message')}</h2><p>{tr(lang, 'Les champs facultatifs sont indiqués.', 'Optional fields are marked.')}</p>{form}</div></section>'''


def thanks(lang):
    return pagehead(tr(lang, 'Message envoyé', 'Message sent'), tr(lang, 'Merci,<br><em>votre message est bien arrivé.</em>', 'Thank you,<br><em>your message has arrived.</em>'), tr(lang, 'Je vous réponds par email dès que possible.', 'I will reply by email as soon as possible.')) + f'<section class="wrap thanks-actions">{link(route(lang, "work"), tr(lang, "Voir mes réalisations", "See my work"), "btn btn-dark")}{link(route(lang, "home"), tr(lang, "Retour à l’accueil", "Back to home"))}</section>'


# ---------- Output ----------

def write(lang, paths, title, desc, body, active='', ld=None, listed=True):
    here = paths[1] if lang == 'en' else paths[0]
    dest = OUT / here.strip('/') / 'index.html'
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(layout(lang, paths, title, desc, body, active, ld), encoding='utf-8')
    if lang == 'fr' and listed:
        PAGES.append(paths)


def pair(key, item=None):
    if item is None:
        return (route('fr', key), route('en', key))
    return (route('fr', key, item['slug']), route('en', key, item['slug_en']))


def redirects():
    lines = ['# Former addresses, kept so that shared links still work']
    old = [('/apropos/', '/profil/'), ('/expertises/', '/services/'), ('/ressources/', '/analyses/'), ('/projets/', '/realisations/'),
           ('/publications/', '/analyses/'), ('/en/apropos/', '/en/about/'), ('/en/expertises/', '/en/services/'),
           ('/en/ressources/', '/en/insights/'), ('/en/projets/', '/en/work/'), ('/en/publications/', '/en/insights/')]
    for w in WORK:
        old.append((f'/projets/{w["slug"]}/', f'/realisations/{w["slug"]}/'))
        old.append((f'/en/projets/{w["slug"]}/', f'/en/work/{w["slug_en"]}/'))
    for p in INSIGHTS:
        old.append((f'/publications/{p["slug"]}/', f'/analyses/{p["slug"]}/'))
        old.append((f'/en/publications/{p["slug"]}/', f'/en/insights/{p["slug_en"]}/'))
    for src, dst in old:
        lines.append(f'{src} {dst} 301')
        lines.append(f'{src.rstrip("/")} {dst} 301')
    lines.append('/en/* /en/404.html 404')
    (OUT / '_redirects').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def not_found():
    for lang, dest in (('fr', OUT / '404.html'), ('en', OUT / 'en' / '404.html')):
        body = pagehead('404', tr(lang, 'Cette page<br><em>n’existe pas.</em>', 'This page<br><em>does not exist.</em>'), tr(lang, 'L’adresse a peut-être changé. Les pages principales sont accessibles ci-dessous.', 'The address may have changed. The main pages are listed below.')) + f'<section class="wrap thanks-actions">{link(route(lang, "home"), tr(lang, "Accueil", "Home"), "btn btn-dark")}{link(route(lang, "services"), "Services")}{link(route(lang, "work"), tr(lang, "Réalisations", "Work"))}{link(route(lang, "contact"), "Contact")}</section>'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(layout(lang, ('/', '/en/'), '404', tr(lang, 'Page introuvable', 'Page not found'), body), encoding='utf-8')


def sitemap():
    urls = ''
    for fr, en in PAGES:
        for loc in (fr, en):
            urls += f'<url><loc>{ORIGIN}{loc}</loc><xhtml:link rel="alternate" hreflang="fr" href="{ORIGIN}{fr}"/><xhtml:link rel="alternate" hreflang="en" href="{ORIGIN}{en}"/></url>'
    (OUT / 'sitemap.xml').write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">{urls}</urlset>\n', encoding='utf-8')
    robots = f'User-agent: *\nAllow: /\nSitemap: {ORIGIN}/sitemap.xml\n' if INDEXABLE else 'User-agent: *\nDisallow: /\n'
    (OUT / 'robots.txt').write_text(robots, encoding='utf-8')


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(BASE / 'assets', OUT / 'assets')
    for lang in ('fr', 'en'):
        write(lang, pair('home'), tr(lang, 'Économiste du développement et analyste de données', 'Development economist and data analyst'),
              tr(lang, 'Hugues Emmanuel Akounna, économiste du développement et analyste de données à Cotonou : enquêtes, économétrie, études économiques, suivi-évaluation.', 'Hugues Emmanuel Akounna, development economist and data analyst in Cotonou: surveys, econometrics, economic studies, monitoring and evaluation.'),
              home(lang), '', person_ld())
        write(lang, pair('services'), tr(lang, 'Services', 'Services'), tr(lang, 'Enquêtes, analyse économétrique, études économiques, suivi-évaluation et analyse budgétaire : cinq offres avec des livrables définis.', 'Surveys, econometric analysis, economic studies, M&E and budget analysis: five services with defined outputs.'), services(lang), 'services')
        for s in SERVICES:
            ld = {'@context': 'https://schema.org', '@type': 'Service', 'name': txt(lang, s, 'title'), 'description': txt(lang, s, 'summary'), 'provider': {'@type': 'Person', 'name': NAME}}
            write(lang, pair('services', s), txt(lang, s, 'title'), txt(lang, s, 'summary'), service_page(lang, s), 'services', ld)
        write(lang, pair('work'), tr(lang, 'Réalisations', 'Work'), tr(lang, 'Études de cas de missions de conseil et travaux de recherche en économie appliquée.', 'Consulting case studies and applied economics research.'), work_list(lang), 'work')
        for w in WORK:
            write(lang, pair('work', w), txt(lang, w, 'title'), txt(lang, w, 'summary'), work_page(lang, w), 'work')
        write(lang, pair('experience'), tr(lang, 'Expériences', 'Experience'), tr(lang, 'Parcours professionnel : conseil, suivi-évaluation, administration publique et enquêtes de terrain depuis 2021.', 'Professional experience: consulting, M&E, public administration and field surveys since 2021.'), experience(lang), 'experience')
        write(lang, pair('profile'), tr(lang, 'Profil', 'About'), tr(lang, 'Formation, méthodes et outils : Master 2 en économie appliquée, mention Très bien.', 'Education, methods and tools: master’s in applied economics, highest distinction.'), profile(lang), 'profile', person_ld())
        write(lang, pair('insights'), tr(lang, 'Analyses', 'Insights'), tr(lang, 'Résumés de recherche et fiches méthode en économie appliquée et analyse de données.', 'Research summaries and methods notes on applied economics and data analysis.'), insights_list(lang), 'insights')
        for p in INSIGHTS:
            write(lang, pair('insights', p), txt(lang, p, 'title'), txt(lang, p, 'summary'), insight_page(lang, p), 'insights')
        write(lang, pair('contact'), tr(lang, 'Contact', 'Contact'), tr(lang, 'Demander un devis, proposer un poste ou un projet de recherche.', 'Request a quote, discuss a role or a research project.'), contact(lang), 'contact')
        write(lang, pair('thanks'), tr(lang, 'Message envoyé', 'Message sent'), tr(lang, 'Votre message a bien été envoyé.', 'Your message has been sent.'), thanks(lang), 'contact', listed=False)
    not_found()
    redirects()
    sitemap()
    print(f'Built {len(list(OUT.rglob("index.html")))} pages ({len(PAGES)} bilingual pairs in the sitemap).')


if __name__ == '__main__':
    main()

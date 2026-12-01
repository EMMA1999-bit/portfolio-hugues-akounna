# Hugues Emmanuel Akounna — Portfolio

Bilingual (FR/EN) static portfolio, built by a small Python generator and published on Netlify (huguesp.netlify.app).

## Build and check

```sh
python3 build.py
python3 checks/check-site.py
node checks/check-interactions.cjs
node --check assets/site.js
```

## Where things live

- `content.json`: all substantive content in French and English (services, case studies and research, experience, surveys, education, insights, tools).
- `config/site.json`: name, contact email, LinkedIn, site origin and `indexable`. `SITE_EMAIL` and `SITE_ORIGIN` environment variables override it.
- `build.py`: page templates and interface wording. It generates 46 pages, `_redirects`, `404.html`, `sitemap.xml` and `robots.txt` into `dist/`.
- `assets/`: CSS (`style.css` base + `premium.css` theme), `site.js`, favicon, images (each illustration also exists in a smaller width for mobile).
- `assets/cv/hugues-emmanuel-akounna-cv-fr.pdf` and `-en.pdf`: when these files exist, a "Download CV" button appears on the Experience and Profile pages.

## Site structure

| Section | FR | EN |
| --- | --- | --- |
| Home | `/` | `/en/` |
| Services and 5 service pages | `/services/…` | `/en/services/…` |
| Work (case studies, research) | `/realisations/…` | `/en/work/…` |
| Experience | `/experiences/` | `/en/experience/` |
| Profile | `/profil/` | `/en/about/` |
| Insights | `/analyses/…` | `/en/insights/…` |
| Contact (Netlify Forms) | `/contact/` | `/en/contact/` |

Former addresses (`/apropos/`, `/projets/`, `/publications/`, `/expertises/`, `/ressources/` and their English versions) redirect permanently to the new pages.

## Rules

- Client assignments are anonymised unless the client has agreed in writing to be named.
- Every content change is made in both languages in the same commit.
- The site stays out of search engines (`indexable: false`, `noindex`, `robots.txt`) until the owner approves opening it. Setting `indexable` to `true` removes `noindex` and publishes the sitemap. These are not access controls: anyone with the link can open the site.
- Contact messages arrive through Netlify Forms (form name `contact`); email notifications are set in the Netlify dashboard.

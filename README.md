# Hugues Emmanuel Akounna — Portfolio et blog

Site personnel bilingue (français d'abord) : blog, projets, parcours, compétences et contact.
Généré par un petit script Python sans dépendance, publié sur Netlify (huguesp.netlify.app).

## Publier un article

1. Copier `posts/_modele.md` dans `posts/fr/`, sous un nom court : `posts/fr/inflation-benin-2026.md`.
   Ce nom devient l'adresse de l'article : `/blog/inflation-benin-2026/`.
2. Remplir l'en-tête : `title`, `date` (AAAA-MM-JJ), `rubrique`, `format`, `tags`, `summary`.
   - Rubriques : `econometrie`, `donnees`, `finance`, `developpement`, `agriculture`, `afrique`.
   - Formats : `note`, `tutoriel`, `exercice`, `analyse`, `lecture`.
3. Écrire le texte en Markdown : `## Intertitre`, `**gras**`, `*italique*`, `[lien](https://…)`, listes `- `,
   citations `> `, blocs de code entre trois accents graves avec la langue (```stata, ```r, ```eviews).
4. Les images vont dans `assets/blog/` et s'insèrent avec `![Description](/assets/blog/fichier.png)`.
5. Pour garder un article en brouillon, ajouter `draft: true` dans l'en-tête.
6. Traduction anglaise (facultative) : créer `posts/en/<slug-anglais>.md` avec `original: <slug-français>`,
   et ajouter `translation: <slug-anglais>` dans l'article français.

L'article apparaît automatiquement sur l'accueil, dans le blog, dans sa rubrique et dans le flux RSS.

## Construire et vérifier

```sh
python3 build.py
python3 checks/check-site.py
node checks/check-interactions.cjs
```

## Où se trouve quoi

- `posts/fr/`, `posts/en/` : articles du blog.
- `content.json` : parcours (formation, expériences, enquêtes, engagement), projets (académiques, professionnels, personnels), compétences, outils, rubriques et formats, texte « Ce sur quoi je travaille ».
- `config/site.json` : nom, email, LinkedIn, adresse du site, et `indexable` (visibilité dans les moteurs de recherche).
- `build.py` : gabarits des pages et textes d'interface.
- `assets/` : styles (`style.css` de base, `premium.css` pour le thème bleu marine, blanc et violet), `site.js`, images.
- `assets/cv/hugues-emmanuel-akounna-cv-fr.pdf` et `-en.pdf` : dès que ces fichiers existent, un bouton « Télécharger le CV » apparaît sur la page Parcours.

## Structure

| Rubrique | FR | EN |
| --- | --- | --- |
| Accueil | `/` | `/en/` |
| Blog | `/blog/` | `/en/blog/` (articles traduits seulement) |
| Projets | `/projets/` | `/en/projects/` |
| Parcours | `/parcours/` | `/en/about/` |
| Compétences | `/competences/` | `/en/skills/` |
| Contact | `/contact/` | `/en/contact/` |

Les anciennes adresses (`/apropos/`, `/publications/`, `/expertises/`, `/ressources/`, `/services/` et leurs versions anglaises) redirigent vers les nouvelles pages.

## Règles

- Ne rien publier qui ne soit pas vérifiable : expériences, chiffres, niveaux d'outils.
- Les missions pour des clients restent anonymes sans accord écrit, et leurs données ne sont pas publiées.
- Le site reste invisible pour les moteurs de recherche (`indexable: false`) tant que le propriétaire n'a pas décidé de l'ouvrir. Ce n'est pas une protection : toute personne ayant le lien peut le consulter.
- Les messages du formulaire arrivent par Netlify Forms (formulaire `contact`).

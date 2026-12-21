# STAR-IA — votre assistant IA universel et configurable

STAR-IA est une application locale Windows qui transforme une question en **article illustré, sourcé et animé**. Elle utilise les clés API Agnes pour une production réelle : il n'y a **aucun mode démo**.

Contrairement à sa version initiale centrée sur l'Algérie, STAR-IA est **entièrement configurable** : chaque utilisateur personnalise son assistant lors de l'installation (prénom, pays/contexte, but de l'IA) et peut modifier tous les prompts et phrases depuis l'admin.

## Installation Windows en un seul fichier

Télécharge et double-clique **[STARSHIP.bat](STARSHIP.bat)**.

Le script :

1. vérifie curl et tar, fournis avec Windows 10/11 ;
2. utilise Python 3 ou installe Python 3.12 avec Winget si nécessaire ;
3. télécharge le code de ce dépôt dans le dossier du `.bat` ;
4. crée `.venv` et installe FastAPI, Uvicorn, HTTPX et Pydantic **uniquement si absent** ;
5. installe ffmpeg pour l'export MP4 si possible ;
6. ouvre **http://127.0.0.1:7891** dans le navigateur.

Le serveur reste lié à `127.0.0.1`. Les clés, la configuration et la mémoire sont stockés dans `PROFILE\STARTRECK` et ne sont pas commités.

## Parcours de configuration

1. **Clés API Agnes** : colle une ou plusieurs clés, une par ligne, au format `sk-…` ou `label|rpm|sk-…`, puis valide.
2. **Configuration initiale** : l'utilisateur indique :
   - son **prénom** ;
   - son **pays/contexte** (Algérie, France, Monde) ;
   - le **but de son assistant IA** (ex. : produire des articles de blog sourcés).
3 . **Question** : le champ multi-lignes reçoit le projet. Pendant la saisie, l'IA propose **3 optimisations de prompt** cliquables sur le côté (sans commentaire vocal). Cliquer sur une suggestion la transforme en question.
4 . **Production** : l'article est généré avec les prompts adaptés à la configuration.

## Administration

Le bouton **Admin** dans la navigation permet de :

- modifier toutes les **phrases** du système (titres, boutons, messages) ;
- modifier tous les **prompts IA** (charte éditoriale, prompt maître, expert, comité, éditeur, réécriture, analyse de saisie, émission, données, classement) ;
- réinitialiser la configuration.

Le bouton **Configuration** permet de modifier le prénom, le pays et le but de l'assistant à tout moment.

## Article et mémoire

Le serveur réutilise la flotte Agnes, la recherche multi-sources, la relecture et l'archive. Les prompts sont générés dynamiquement depuis la configuration :

- la **charte éditoriale** s'adapte au pays et aux valeurs choisies ;
- les **références culturelles** sont celles du pays configuré ;
- les **styles d'images** sont adaptés au contexte ;
- le **plan de secours** est personnalisé.

La mémoire locale `configuration.json` conserve le profil, les observations et les personnalisation. Le bloc **Enrichir la mémoire** permet d'ajouter des observations injectées dans les prompts suivants.

Les graphiques ne reprennent pas les compteurs des moteurs de recherche. Ils sont construits uniquement à partir de valeurs numériques explicitement présentes dans un document source et rattachées à son URL.

## Médias RSS/Atom et base de connaissances

Les moteurs de recherche existants sont vérifiés **sans clé API** : DuckDuckGo, Wikipédia FR/EN, Google News RSS, OpenAlex et Archive.org. Ils sont complétés par `server/medias_seed.json`, qui contient 19 médias avec leurs flux publics RSS ou Atom.

`server/medias.py` utilise SQLite (`PROFILE\STARTRECK\medias.db`) pour :

- mesurer la disponibilité, le délai et les erreurs de chaque flux ;
- calculer une priorité globale à partir de la fiabilité éditoriale indicative, de la priorité du média et de la disponibilité ;
- lire les flux RSS/Atom, filtrer les articles par pertinence et dédupliquer les URL ;
- extraire le texte public des articles, avec repli sur le résumé du flux si la page est inaccessible ;
- enregistrer les articles dans une base de connaissances consultable depuis le bouton **Connaissances** ;
- classer les articles par catégories et tags avec l'IA, sans modifier les faits sources.

## Animation et export

Le bouton **ANIMER L'ÉMISSION** ouvre le lecteur, avec les palettes configurables. L'émission suit treize répliques générées selon la configuration :

1. résumé de la question par la voix femme ;
2. implications et genèse par la voix homme ;
3. première solution ;
4. mise en place concrète ;
5. influence du pays dans le monde ;
6. optimisation dans le pays ;
7. chanson liée au sujet, sourcée ;
8. paroles seulement si vérifiables, sinon explication ;
9. penseur lié au sujet, sourcé ;
10. femme de la résistance, sans citation inventée ;
11. conclusion adressée à l'utilisateur ;
12. invitation à approfondir ;
13. question importante à poser à l'IA.

Le lecteur propose le **portrait TikTok 9:16** et le **paysage 16:9**. L'export MP4 utilise ffmpeg.

## Architecture

```
STARSHIP.bat                 installateur et lanceur Windows
server/
  main.py                    routes HTTP, SSE, configuration, missions, export
  config.py                  configuration universelle (pays, prompts, phrases)
  agents.py                  prompts générés dynamiquement
  maitre.py                  orchestration, 10 images, 13 répliques, archive
  memoire.py                 compatibilité avec l'ancien système
  medias.py                  SQLite, flux RSS/Atom, extraction et connaissances
  medias_seed.json           registre des médias et de leurs flux publics
  fleet.py                   clés Agnes, quotas, quarantaine, images
  leecher.py                 recherche multi-sources
  scenes.py                  décors SVG animés, palettes
  rendu.py                   export MP4 portrait/paysage
web/
  index.html                 cadres : clés, config, question, mission, admin…
  hud.css                    interface responsive
  hud.js                     voix, suggestions de prompt, SSE, article, export
  assets/                    drapeau, GIF et motif avec licences
  vendor/chart.umd.min.js    Chart.js vendu localement
```

## API principales

| Route | Rôle |
|---|---|
| `GET /api/config` | lire la configuration publique |
| `GET /api/admin/config` | lire la configuration admin complète |
| `POST /api/config/profil` | mettre à jour le profil (prénom, pays, but) |
| `POST /api/config/phrase` | modifier une phrase |
| `POST /api/config/prompt` | modifier un prompt |
| `POST /api/config/reset` | réinitialiser la configuration |
| `POST /api/cles` | enregistrer les clés Agnes |
| `POST /api/brouillon/analyser` | obtenir 3 suggestions de prompt |
| `POST /api/memoire` | ajouter une observation à la mémoire |
| `GET /api/medias` | registre, scores et disponibilité des médias |
| `POST /api/medias/tester` | revalider les flux RSS/Atom |
| `GET /api/connaissances` | rechercher/filtrer la base de connaissances |
| `POST /api/connaissances/classer` | classer les articles avec l'IA |
| `POST /api/mission` | `{ "question": "…", "prenom": "…" }` |
| `GET /api/events` | flux SSE de production et de voix |
| `GET /api/mission/{id}` | état, article, images, données et manifest |
| `POST /api/mission/{id}/export` | `{ "format": "portrait\|paysage" }` |
| `GET /api/mission/{id}/film` | télécharger le MP4 rendu |
| `GET /api/historique` | archive locale des missions |

## Vérifications

```bash
python -m unittest discover -s tests -v
python -m py_compile server/*.py
node --check web/hud.js
```

Le thème **nuit** propose un habillage futuriste à grille et liserés ; le thème clair conserve l'écran d'accueil blanc.

## Visuels et licences

Les licences sont détaillées dans [web/assets/LICENCES.md](web/assets/LICENCES.md). Aucune ressource visuelle n'est obligatoirement chargée depuis un CDN : l'interface fonctionne hors ligne après installation.

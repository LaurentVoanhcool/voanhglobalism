# DZ-STAR-IA — la mémoire algérienne

DZ-STAR-IA est une application locale Windows qui transforme une question en **article algérien illustré, sourcé et animé**. Elle utilise les clés API Agnes pour une production réelle : il n’y a **aucun mode démo**.

## Installation Windows en un seul fichier

Télécharge et double-clique **[STARSHIP.bat](STARSHIP.bat)**.

Le script :

1. vérifie curl et tar, fournis avec Windows 10/11 ;
2. utilise Python 3 ou installe Python 3.12 avec Winget si nécessaire ;
3. télécharge le code de ce dépôt dans le dossier du `.bat` ;
4. crée `.venv` et installe FastAPI, Uvicorn, HTTPX et Pydantic ;
5. installe ffmpeg pour l’export MP4 si possible ;
6. ouvre **http://127.0.0.1:7891** dans le navigateur.

Le serveur reste lié à `127.0.0.1`. Les clés, l’archive et la mémoire sont stockés dans `PROFILE\STARTRECK` et ne sont pas commités.

## Le parcours en quatre cadres

1. **Clés API Agnes** : colle une ou plusieurs clés, une par ligne, au format `sk-…` ou `label|rpm|sk-…`, puis valide. Un tutoriel intégré explique comment utiliser un compte Gmail et créer une clé si l’offre gratuite Agnes le permet. Les clés sont enregistrées localement ; les appels réels commencent avec la mission.
2. **Prénom** : l’utilisateur indique le prénom qui sera utilisé par les deux voix.
3. **Rencontre** : les voix femme et homme jouent la courte mise en scène d’accueil, avec le bouton pour couper ou réactiver le son.
4. **Question** : le champ multi-lignes reçoit le projet. Pendant la saisie, une analyse temporisée reformule la demande, propose des questions parallèles et commente le prénom sans stéréotype. Le bouton principal lance la production réelle.

Au démarrage, si les clés sont déjà sauvegardées, l’écran des clés et l’accueil complet sont ignorés : l’application ouvre directement le cadre du prénom. Le prénom sauvegardé n’est pas réutilisé automatiquement pour la voix de la session. Tant qu’un nouveau prénom n’est pas validé, chaque bouton dit uniquement **« Vive l’Algérie ! »**. Après validation, la personnalisation utilise le nouveau prénom.

Les voix utilisent les voix françaises disponibles dans le navigateur via `speechSynthesis`. Elles ne sont pas exportées dans le MP4.

## Article et mémoire algérienne

Le serveur réutilise la flotte Agnes, la recherche multi-sources, la relecture et l’archive. Les prompts imposent :

- une vision algérienne de paix, d’humanisme, de liberté, de dignité, de solidarité, d’antiracisme, d’anticolonialisme et de refus de l’islamophobie ;
- des références à la littérature, à la chanson, au cinéma, à la pensée et à la résistance algériennes ;
- des experts algériens identifiables ou des figures culturelles clairement présentées comme telles ;
- aucune citation, parole de chanson, donnée chiffrée ou qualification d’expert inventée : une limite doit être signalée si la source n’est pas vérifiable ;
- une prose longue, claire et agréable, structurée autour de la demande exacte ;
- **10 illustrations** demandées au modèle d’images, avec interdiction de nudité et de texte dans les images.

La mémoire locale `memoire_algerienne.json` conserve le prénom et les observations ajoutées par l’utilisateur. Le bloc **Enrichir la mémoire** permet d’enrichir progressivement la définition collective de « qu’est-ce qu’un vrai Algérien ? » ; ces observations sont injectées dans les prompts suivants.

Les graphiques ne reprennent pas les compteurs des moteurs de recherche. Ils sont construits uniquement à partir de valeurs numériques explicitement présentes dans un document source et rattachées à son URL. Si aucune donnée n’est suffisamment traçable, l’interface le dit et ne fabrique pas de graphique.

## Médias RSS/Atom et base de connaissances

Les moteurs de recherche existants sont vérifiés **sans clé API** : DuckDuckGo, Wikipédia FR/EN, Google News RSS, OpenAlex et Archive.org. Ils sont complétés par `server/medias_seed.json`, qui contient 19 médias français, européens et algériens avec leur flux public RSS ou Atom.

Les flux retenus au test initial comprennent notamment TSA Algérie, Liberté Algérie, El Watan via Feedburner, Le Monde, Figaro, franceinfo, Libération, RFI, Euronews France, The Guardian et Courrier international — rubrique Algérie. Les candidats indisponibles restent dans la base avec leur statut mesuré pour permettre une revalidation ultérieure.

`server/medias.py` utilise SQLite (`PROFILE\STARTRECK\medias.db`) pour :

- mesurer la disponibilité, le délai et les erreurs de chaque flux ;
- calculer une priorité globale à partir de la fiabilité éditoriale indicative, de la priorité du média et de la disponibilité ;
- lire les flux RSS/Atom, filtrer les articles par pertinence et dédupliquer les URL ;
- extraire le texte public des articles, avec repli sur le résumé du flux si la page est inaccessible ;
- enregistrer les articles dans une base de connaissances consultable depuis le bouton **Connaissances** ;
- classer les articles par catégories et tags avec l’IA, sans modifier les faits sources.

Le bouton **Médias** permet de tester manuellement tous les flux. Les flux indisponibles ne sont pas utilisés. Les notes de fiabilité sont des indications éditoriales, pas une garantie de véracité : croiser les sources reste nécessaire.

## Animation et export

Le bouton **ANIMER L’ÉMISSION** ouvre le lecteur existant, retravaillé avec les palettes algériennes. L’émission suit treize répliques :

1. résumé de la question par la voix femme ;
2. implications et genèse algérienne par la voix homme ;
3. première solution ;
4. mise en place concrète ;
5. influence de l’Algérie dans le monde ;
6. optimisation en Algérie ;
7. chanson algérienne sourcée ;
8. paroles seulement si elles sont vérifiables, sinon explication ;
9. penseur algérien sourcé ;
10. femme de la résistance algérienne, sans citation inventée ;
11. conclusion adressée à l’utilisateur ;
12. invitation à approfondir ;
13. question importante à poser à l’IA.

Le lecteur propose le **portrait TikTok 9:16** et le **paysage 16:9**. L’export MP4 utilise ffmpeg ; le texte est pré-enroulé et la police réduite pour limiter les débordements. La mise en page de l’article est également responsive : images, tableaux, code et longues URLs restent dans le cadre.

## Architecture

```
STARSHIP.bat                 installateur et lanceur Windows
server/
  main.py                    routes HTTP, SSE, profil, mémoire, missions, export
  maitre.py                  orchestration, 10 images, 13 répliques, archive
  agents.py                  charte algérienne et prompts sourcés
  memoire.py                 profil local et observations persistantes
  medias.py                  SQLite, flux RSS/Atom, extraction et connaissances
  medias_seed.json           registre des médias et de leurs flux publics
  fleet.py                   clés Agnes, quotas, quarantaine, images
  leecher.py                 recherche multi-sources
  scenes.py                  décors SVG animés, palettes algériennes
  rendu.py                   export MP4 portrait/paysage
web/
  index.html                 quatre cadres et lecteur
  hud.css                    interface responsive vert/blanc/rouge
  hud.js                     voix, analyse du brouillon, SSE, article, export
  assets/                    drapeau, GIF et motif avec licences
  vendor/chart.umd.min.js    Chart.js vendu localement
```

## API principales

| Route | Rôle |
|---|---|
| `POST /api/cles` | enregistrer les clés Agnes et retourner leur état |
| `GET/POST /api/profil` | lire ou enregistrer le prénom local |
| `POST /api/memoire` | ajouter une observation à la mémoire |
| `POST /api/brouillon/analyser` | analyser le texte en cours de saisie |
| `GET /api/medias` | registre, scores et disponibilité des médias |
| `POST /api/medias/tester` | revalider les flux RSS/Atom |
| `GET /api/connaissances` | rechercher/filtrer la base de connaissances |
| `POST /api/connaissances/classer` | classer les articles avec l’IA |
| `POST /api/mission` | `{ "question": "…", "prenom": "…" }` |
| `GET /api/events` | flux SSE de production et de voix |
| `GET /api/mission/{id}` | état, article, images, données et manifest |
| `POST /api/mission/{id}/export` | `{ "format": "portrait|paysage" }` |
| `GET /api/mission/{id}/film` | télécharger le MP4 rendu |
| `GET /api/historique` | archive locale des missions |

## Vérifications

```bash
python -m unittest discover -s tests -v
python -m py_compile server/*.py
node --check web/hud.js
```

Le thème **nuit** propose un habillage futuriste à grille et liserés algériens ; le thème clair conserve l’écran d’accueil blanc. Chaque bouton active aussi l’annonce vocale « [prénom], vive l’Algérie ! », sauf lorsque le son est coupé.

## Visuels et licences

Les licences sont détaillées dans [web/assets/LICENCES.md](web/assets/LICENCES.md). Le drapeau SVG provient de Wikimedia Commons en domaine public ; le GIF animé et le motif géométrique sont originaux au projet. Aucune ressource visuelle n’est obligatoirement chargée depuis un CDN : l’interface fonctionne hors ligne après installation.

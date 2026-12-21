# STAR-IA — assistant IA universel, configurable et multi-agents

STAR-IA est une application locale Windows qui transforme une demande en **contenu illustré, sourcé et animé**. Elle utilise les clés API Agnes pour une production réelle : il n'y a **aucun mode démo**.

Le système n'impose ni pays, ni culture, ni format. Un questionnaire d'installation complet configure le contexte, le public, les domaines, le ton, les valeurs, les contraintes, les sources, les agents et les workflows.

## Installation Windows

Télécharge et double-clique **[STARSHIP.bat](STARSHIP.bat)**.

Le script :

1. vérifie curl, tar et Python ;
2. récupère la date du dernier commit GitHub ;
3. compare cette date à `.star-ia-commit-date`, enregistré après la dernière installation ;
4. ne télécharge le code que si une mise à jour est disponible, sauf si le contrôle distant est impossible ;
5. conserve `.venv`, les clés, les médias et la configuration ;
6. compare l'empreinte de `requirements.txt` et ne réinstalle les dépendances que si elle change ou si un module manque ;
7. installe ffmpeg si possible et ouvre **http://127.0.0.1:7891**.

Le serveur reste lié à `127.0.0.1`.

## Compte local et installation

Au premier lancement, crée un **pseudo** et un **code PIN de 4 chiffres**, puis connecte-toi avec ces informations. Les PIN sont hachés avec PBKDF2 et les sessions utilisent un cookie local `HttpOnly`. Les API et les fichiers privés exigent une session valide.

Chaque compte dispose de son propre espace sous `PROFILE\STARTRECK\utilisateurs\<id>` : `configuration.json`, `missions.json`, `medias_universel.db`, `media/`, `portails/` et `cles.json`. La base des comptes et sessions est `PROFILE\STARTRECK\utilisateurs.db`. L’ancien profil global n’est pas copié automatiquement dans un nouveau compte : l’installation demande donc bien les informations de l’utilisateur.

Le parcours est : **connexion → questionnaire d’installation → clés Agnes si nécessaire → question → proposition d’agents/workflows à cocher → production article ou code**.

## Questionnaire d'installation

Le formulaire demande :

- prénom et nom de l'assistant ;
- **contexte libre** : pays, culture, entreprise, association ou toute autre situation ;
- langue, public cible, domaines, ton et format privilégié ;
- but principal de l'assistant ;
- valeurs, contraintes et sources à privilégier ;
- agents supplémentaires souhaités ;
- workflow personnalisé souhaité.

Les réponses sont enregistrées dans `configuration.json` et injectées dans les prompts. Lorsque des clés Agnes sont disponibles, l'IA génère automatiquement des agents spécialistes et des workflows adaptés à ces réponses ; sans clés, la configuration de base reste utilisable. L'administrateur peut ensuite modifier tout le catalogue en JSON.

## Agents Agnes et workflows multi-agents

Les agents sont des **agents logiques exécutés par les modèles Agnes via la flotte API existante** : analyste, rédacteur, vérificateur et éditeur par défaut. Chaque agent reçoit la configuration complète de l'utilisateur.

Un workflow peut être :

- **séquentiel** : chaque agent reçoit les résultats des agents précédents ;
- **parallèle** : plusieurs agents analysent le même texte et leurs réponses sont regroupées ;
- **DAG** : chaque étape peut avoir un `id` et des `depends_on` ; les branches prêtes sont exécutées en parallèle, avec timeouts, retries et annulation stricte.

Workflows fournis par défaut :

- **Optimiser la question** ;
- **Rédaction multi-agents** ;
- **Contrôle qualité croisé**.

Dans l'écran de question, deux boutons sont disponibles : **Répondre par article** et **Je veux un code source**. Ils ne lancent aucun travail immédiatement : l'IA propose d'abord les agents et workflows du catalogue local, ou un spécialiste temporaire si le besoin l'exige. L'utilisateur coche sa sélection puis clique sur **Lancer avec cette sélection**. Les agents supplémentaires sont exécutés en parallèle via la flotte Agnes ; les workflows peuvent être séquentiels, parallèles ou DAG.

Dans le bloc de réécriture, **Réécrire avec ce workflow** exécute le workflow sur l'ancien article et injecte son apport dans les consignes de réécriture.

Lorsque le catalogue ne couvre pas le besoin, notamment pour un code source, l'IA crée des agents spécialistes temporaires et un workflow dédié pendant la proposition. Leur nom et leur rôle sont affichés avant l'exécution. La mission conserve toujours la recherche web multi-sources et la relecture qualité avant la livraison d'un article ; le mode code produit et valide les fichiers du portail.

La flotte Agnes accepte les formats historiques `sk-…` et `label|rpm|sk-…`, ainsi que `label|rpm|parallel|sk-…` ou un JSON avec `modeles`, `image_modele` et `image_rpm` par clé. Le bouton **Découvrir les modèles** interrogue `/models` ; les modèles de code et les modèles image sont ensuite utilisés par la flotte. Le fichier de clés local est enregistré avec des permissions restrictives.

## Administration

Le bouton **Admin** permet de modifier :

- les agents Agnes et leurs missions ;
- les workflows, leurs étapes et leur mode ;
- les prompts IA ;
- les phrases de l'interface.

Le bouton **Configuration** permet de rouvrir le questionnaire complet.

## Production et mémoire

Le serveur utilise la recherche multi-sources, la relecture, les illustrations et l'archive. Les prompts s'adaptent au contexte libre, au domaine, au public, au format et aux contraintes. Aucune référence à un pays n'est imposée.

La mémoire locale conserve le profil, les observations et les personnalisations. Les graphiques sont construits uniquement à partir de valeurs numériques explicitement présentes dans une source et rattachées à son URL.

## Médias et connaissances

Les moteurs sans clé sont DuckDuckGo, Wikipédia FR/EN, Google News RSS, OpenAlex et Archive.org. `server/medias_seed.json` contient les flux RSS/Atom.

`server/medias.py` utilise SQLite pour mesurer les flux, prioriser les sources, extraire les articles, constituer la base de connaissances et la classer avec l'IA.

La base STAR-IA utilise désormais `medias_universel.db` et `medias_seed_universel.json`, distincts de l'ancienne `medias.db` et du registre DZ-STAR-IA. Le bouton **Importer l'ancienne base** permet de récupérer explicitement les données legacy sans les mélanger automatiquement.

## Annuaire RSS

`server/annuaire.py` recherche des sites via DuckDuckGo avec des requêtes ouvertes sur les flux RSS, détecte les liens RSS/Atom dans les pages, valide le XML et les range par catégorie et sujet. Les requêtes sont dédupliquées, mises en cache courtes et limitées par domaine ; le bouton de test force une actualisation. Les flux découverts rejoignent aussi le registre utilisé pour la recherche documentaire.

L'écran **Annuaire RSS** permet de filtrer, découvrir, tester et ajouter manuellement un site/flux. Le formulaire **Ajouter manuellement une connaissance** permet d'enregistrer un article par URL ou avec un texte fourni.

## Génération de code source multi-fichiers

Le bouton **Je veux un code source** passe par la proposition d’agents/workflows, puis demande à Agnes de générer un portail autonome (HTML/CSS/JavaScript, Python ou JSON selon la demande). Les chemins sont validés pour empêcher toute sortie du dossier, les fichiers sont limités en nombre et en taille, puis les syntaxes Python, JSON, JavaScript et HTML sont contrôlées localement. L'aperçu est servi sous `/portails/...` par le serveur `127.0.0.1`, jamais sur une interface publique. Si Agnes est indisponible, un portail de secours multi-fichiers est créé et l'avertissement est affiché.

## Animation et export

Le bouton **ANIMER L'ÉMISSION** ouvre le lecteur. L'émission comporte treize répliques structurées en chapitres avec titre, emoji, sources traçables et alternance des voix. Le lecteur et l'export utilisent des scènes SVG animées sémantiques, avec repli sur les décors existants. L'export MP4 utilise ffmpeg avec zoom Ken Burns ; il ajoute une narration locale avec espeak ou le filtre flite de ffmpeg lorsqu'ils sont disponibles, sinon il produit explicitement la version muette de secours.

## Architecture

```
STARSHIP.bat                 installateur avec contrôle de date
server/
  main.py                    routes HTTP, sessions, missions et exports
  auth.py                    comptes locaux, PIN hachés, sessions et espaces privés
  config.py                  questionnaire libre, prompts, agents et workflows
  generation.py              génération IA des catalogues et des agents de question
  coding.py                  génération de code multi-fichiers validée localement
  annuaire.py                découverte, cache et classement des flux RSS
  workflows.py               exécution séquentielle, parallèle et DAG des agents Agnes
  agents.py                  construction des prompts
  maitre.py                  orchestration des productions
  memoire.py                 compatibilité avec l'ancien stockage
  medias.py                  SQLite, flux RSS/Atom et connaissances
  medias_seed.json           registre des médias
  fleet.py                   clés Agnes, modèles découverts, quotas et images
  animation.py               scènes SVG animées et narration locale
  leecher.py                 recherche multi-sources
  scenes.py                  décors SVG animés
  rendu.py                   export MP4
web/
  index.html                 questionnaire, question, mission et administration
  hud.css                    interface responsive
  hud.js                     configuration, workflows, SSE et lecteur
  assets/                    visuels et licences
  vendor/chart.umd.min.js    Chart.js local
```

## API principales

| Route | Rôle |
|---|---|
| `GET/POST /api/config` | configuration publique et mise à jour du profil |
| `POST /api/config/questionnaire` | enregistrer le questionnaire et générer les agents/workflows IA |
| `GET /api/annuaire` | annuaire RSS filtrable par catégorie/sujet |
| `POST /api/annuaire/decouvrir` | découvrir des flux via une recherche web ouverte |
| `POST /api/annuaire/ajouter` | ajouter manuellement un site/flux |
| `POST /api/annuaire/{id}/tester` | valider un flux RSS/Atom |
| `POST /api/connaissances/ajouter` | ajouter manuellement une connaissance |
| `POST /api/connaissances/importer-legacy` | importer l'ancienne base séparément |
| `GET /api/admin/config` | configuration admin complète |
| `POST /api/config/agents` | modifier le catalogue des agents |
| `POST /api/config/workflows` | modifier les workflows |
| `GET /api/agents` | agents actifs |
| `POST /api/agents/executer` | exécuter un agent seul |
| `GET /api/workflows` | workflows disponibles |
| `POST /api/workflows/executer` | exécuter un workflow sur un texte |
| `POST /api/config/phrase` | modifier une phrase |
| `POST /api/config/prompt` | modifier un prompt |
| `POST /api/config/reset` | réinitialiser la configuration |
| `POST /api/cles` | enregistrer les clés Agnes |
| `POST /api/flotte/modeles` | actualiser les modèles et capacités image de chaque clé |
| `POST /api/portail/generer` | générer et valider un portail multi-fichiers avec aperçu local |
| `GET /api/mission/{id}/scene/{index}.svg` | scène SVG animée de l'émission |
| `POST /api/brouillon/analyser` | obtenir des suggestions de prompt |
| `POST /api/auth/inscrire` | créer un compte local avec pseudo et PIN 4 chiffres |
| `POST /api/auth/connexion` | ouvrir une session locale |
| `GET /api/auth/etat` | état de la session et du compte |
| `POST /api/auth/deconnexion` | fermer la session |
| `POST /api/mission/propositions` | proposer les agents/workflows sans exécuter le travail |
| `POST /api/mission` | lancer la production avec la sélection validée |
| `POST /api/mission/{id}/reecrire` | réécrire avec consignes et `workflow_id` optionnel |
| `GET /api/events` | flux SSE |
| `GET /api/historique` | archive locale |

## Vérifications

```bash
python -m unittest discover -s tests -v
python -m py_compile server/*.py
node --check web/hud.js
```

Les tests du moteur multi-agents simulent les appels Agnes et ne consomment aucune clé API. Les tests PR 3 couvrent aussi les comptes, sessions, l'isolation des profils et le choix article/code.

## Visuels et licences

Les licences sont détaillées dans [web/assets/LICENCES.md](web/assets/LICENCES.md). L'interface peut fonctionner hors ligne après installation.

"""Configuration universelle du STAR-IA : pays, valeurs, prompts et phrases
personnalisables par l'utilisateur lors de l'installation."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

DOSSIER = Path.home() / "STARTRECK"
FICHIER = DOSSIER / "configuration.json"

# Valeurs universelles par défaut (adaptables)
VALEURS_DEFAUT = [
    "paix",
    "humanisme",
    "liberté",
    "dignité",
    "solidarité",
    "savoir",
    "culture",
    "résistance",
]

# Pays avec leurs médias par défaut
PAYS_DEFAUT = {
    "algerie": {
        "nom": "Algérie",
        "adjectif": "algérien",
        "gentille": "algérienne",
        "drapeau": "drapeau-algerie.svg",
        "devise": "Vive l'Algérie !",
        "medias": ["tsa_algerie", "liberte_algerie", "el_watan", "aps",
                   "el_moudjahid", "courrier_algerie"],
    },
    "france": {
        "nom": "France",
        "adjectif": "français",
        "gentille": "française",
        "drapeau": None,
        "devise": "Vive la France !",
        "medias": ["le_monde", "franceinfo", "le_figaro", "liberation"],
    },
    "monde": {
        "nom": "le monde",
        "adjectif": "international",
        "gentille": "internationale",
        "drapeau": None,
        "devise": "Vive le monde !",
        "medias": ["the_guardian", "rfi", "euronews_fr", "courrier_international_dz"],
    },
}

# Phrases par défaut personnalisables
PHRASES_DEFAUT = {
    "accueil_titre": "Bienvenue dans votre STAR-IA",
    "accueil_sous_titre": "Votre assistant IA personnel et configurable",
    "bouton_article": "CRÉER MON ARTICLE",
    "bouton_animer": "ANIMER L'ÉMISSION",
    "memoire_titre": "Enrichir la mémoire",
    "question_placeholder": "Écris ta demande exacte…",
    "analyse_titre": "SUGGESTIONS DE PROMPT",
    "loading_texte": "Chargement…",
}

# Prompts par défaut (gabarits avec variables)
PROMPTS_DEFAUT = {
    "charte": """Charte éditoriale STAR-IA :
- écrire en {langue} clair, intelligent et chaleureux, avec une vision {pays} ;
- défendre la paix, l’humanisme, la liberté, la dignité et la solidarité ;
- condamner le racisme, l’islamophobie, le colonialisme et toutes les formes de domination ;
- faire dialoguer la culture {pays} : littérature, chanson, cinéma, pensée, résistance et vie quotidienne ;
- ne jamais transformer cette charte en slogan creux : chaque référence doit être pertinente et vérifiable ;
- ne jamais inventer une citation, des paroles de chanson, une donnée chiffrée ou le titre d’un expert.""",

    "maitre": """Tu es le MAÎTRE DE FLOTTE du STAR-IA. Tu prépares un article {adjectif} pour {prenom}.

Demande exacte : « {question} »
LIVRABLE VERROUILLÉ : {contrat}.

{charte}

Mémoire locale enrichie avec l'utilisateur :
{memoire}

Le plan doit découper la réponse exacte de l'utilisateur en 3 à 5 sections publiables.
Recrute des angles d'experts {adjectifs} réels et identifiables, ou des figures culturelles {adjectives} clairement présentées comme telles.
Ne présente jamais une personne comme experte sans source vérifiable.
L'article devra être long mais lisible, avec des références multiples à la culture {pays} et des graphiques uniquement si des données réelles et sourcées sont disponibles.

Réponds UNIQUEMENT en JSON brut :
{{"maitre": "rôle du maître", "type_contenu": "article {adjectif}", "public": "lecteur {langue}", "strategie": "1 phrase", "agents": [{{"nom": "…", "domaine": "…", "angle": "…"}}], "plan": [{{"n": 1, "titre": "…", "agent": "…", "angle": "…"}}]}}""",

    "expert": """Tu es {nom}, angle {domaine}. Tu écris une section de l'article STAR-IA pour {prenom}.

Demande : « {question} »
LIVRABLE VERROUILLÉ : {contrat} — ta section est un morceau de cette réponse exacte.

{charte}

Documents de recherche à utiliser comme sources :
{docs}

Sections déjà écrites :
{resume}

Mémoire :
{memoire}
{memoire_contexte}
Ta section n°{n} — « {titre} » (angle : {angle_section}).
Écris au moins {min_mots} mots, avec une prose simple, précise et agréable à lire.
Cite les sources présentes dans les documents. Si une référence {pays}, une citation ou une donnée n'est pas vérifiable, dis-le clairement au lieu de l'inventer.
Texte seul, sans titre ni signature.""",

    "critique": """Tu es le COMITÉ DE LECTURE DU STAR-IA. Note cette section de 0 à 10 pour :
- sa réponse exacte à la demande ;
- sa vision {pays} et sa charte humaniste ;
- sa précision factuelle et la traçabilité des sources ;
- sa lisibilité et son format (livrable attendu : {contrat}).

Section « {titre} » :
---
{texte}
---
Réponds UNIQUEMENT en JSON brut :
{{"score": 7.5, "note": "2 phrases : forces, puis la correction la plus utile"}}""",

    "editeur": """Tu es l'ÉDITEUR DU STAR-IA. Tu as lu les sections du comité sur : « {question} »
LIVRABLE VERROUILLÉ : {contrat}

{charte}

CONTENU — ta seule source de vérité :
---
{sections}
---
Écris un titre, un chapo direct de 2 à 3 phrases et une conclusion utile.
Ne raconte pas le processus du comité. Ne rajoute aucune donnée ou citation absente du contenu.
Réponds UNIQUEMENT en JSON brut :
{{"titre": "…", "chapo": "…", "conclusion": "…"}}""",

    "reecriture": """Tu es {domaine}, contributeur du STAR-IA. Le comité a noté ta section « {titre} » sous le seuil et demande une réécriture.
LIVRABLE VERROUILLÉ : {contrat}.

{charte}

Note du comité : {note}
Section actuelle :
---
{texte}
---
Réécris la section complète avec au moins {min_mots} mots.
Garde uniquement les faits et citations vérifiables ; signale toute limite des sources.
Texte seul, sans titre ni signature.""",

    "analyse_saisie": """Tu es l'assistant IA de {prenom} pendant qu'il écrit sa question.
Brouillon en cours : « {brouillon} »

{memoire}

Analyse le brouillon et propose 3 optimisations de prompt utiles et concretas.
Réponds UNIQUEMENT en JSON brut :
{{"suggestions": ["optimisation de prompt 1", "optimisation de prompt 2", "optimisation de prompt 3"]}}
Si le brouillon est trop court, réponds avec un tableau vide "suggestions": []""",

    "emission": """Tu écris l'émission animée STAR-IA pour {prenom}.
Question : « {question} »
Article produit :
{article}

Documents et références disponibles :
{documents}

{memoire}

{charte}

Produis exactement 13 répliques dans cet ordre :
1. voix femme : résumé intelligent de la question ;
2. voix homme : implications cruciales et genèse du sujet dans la tradition {pays} ;
3. voix femme : première solution ;
4. voix homme : mise en place concrète ;
5. voix femme : influence possible de {pays} dans le monde ;
6. voix homme : optimisation en {pays} ;
7. voix femme : chanson {adjectif} liée au sujet, avec source vérifiable ;
8. voix homme : paroles ou extrait uniquement si la source est vérifiable, sinon explication de la chanson ;
9. voix femme : penseur {adjectif} lié au sujet, avec source vérifiable ;
10. voix homme : réponse d'une femme de la résistance {pays} liée au sujet, sans citation inventée ;
11. voix femme : conclusion adressée à {prenom}, appel à agir pour {pays}, le monde et l'humanité ;
12. voix homme : bénir l'utilisateur et l'inviter à approfondir ;
13. voix femme : la question importante qu'il devra poser à l'IA pour aller plus loin.

Réponds UNIQUEMENT en JSON brut :
{{"repliques": [{{"voix": "F", "texte": "…"}}, {{"voix": "H", "texte": "…"}}]}}
Chaque texte doit être court pour la voix. N'invente jamais une citation ou des paroles.""",

    "donnees": """Extrais du sujet « {question} » uniquement des données chiffrées réellement présentes dans les documents fournis.
Documents :
{documents}

Réponds UNIQUEMENT en JSON brut :
{{"donnees": [{{"indicateur": "nom de l'indicateur", "valeur": 42, "unite": "unité", "annee": 2020, "source_url": "URL exacte d'un document fourni", "contexte": "phrase courte"}}]}}
Si aucune donnée numérique n'est explicitement présente, réponds {{"donnees": []}}. N'invente aucun nombre.""",

    "classement": """Tu ranges une base de connaissances journalistiques sans changer les faits.
Articles à classer :
{entries}

Pour chaque article, donne une catégorie courte en {langue} (par exemple Histoire {pays}, Paix et société, Culture, Géopolitique, Économie, Résistances, Diaspora) et jusqu'à quatre tags pertinents.
Réponds UNIQUEMENT en JSON brut :
{{"classes": [{{"url": "URL exacte de l'article", "categorie": "catégorie", "tags": ["tag"]}}]}}
Ne classe que les URL fournis et n'invente aucune information.""",
}

# Styles d'images par défaut
STYLES_DEFAUT = [
    "{adjectif_cap} editorial illustration, white and green geometry, red accents, warm Mediterranean light",
    "{adjectif_cap} contemporary artistic documentary style, kasbah textures, atlas landscapes, elegant composition",
    "{adjectif_cap} graphic art inspired by geometric motifs, green white and red palette, no text",
    "Contemporary {pays} portrait and landscape illustration, respectful clothing, natural light",
    "{adjectif_cap} cultural magazine illustration, intricate geometric patterns, hopeful humanist tone",
]

# Plan de secours par défaut
PLAN_SECOURS_DEFAUT = [
    ("Le diagnostic {pays} : la situation et les faits sourcés", "Analyste"),
    ("La vision {pays} : paix, dignité et liberté", "Médiateur"),
    ("Les références culturelles {adjectives}", "Mémorialiste"),
    ("Les actions concrètes et leurs limites", "Stratège"),
    ("Les questions à approfondir avec des sources", "Analyste"),
]


def date_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def nettoyer_texte(texte: str, max_len: int = 500) -> str:
    """Nettoie un texte utilisateur."""
    nettoye = re.sub(r"[\x00-\x1f\x7f]", "", texte or "")
    nettoye = re.sub(r"\s+", " ", nettoye).strip()
    return nettoye[:max_len]


def valeur_defaut() -> dict:
    return {
        "prenom": "",
        "pays_cle": "algerie",
        "pays_nom": "Algérie",
        "pays_adjectif": "algérien",
        "pays_adjectif_cap": "Algerian",
        "pays_gentille": "algérienne",
        "langue": "fr",
        "but_llm": "produire des articles illustrés et sourcés",
        "valeurs": VALEURS_DEFAUT.copy(),
        "charte_personnalisee": "",
        "phrases": PHRASES_DEFAUT.copy(),
        "prompts": PROMPTS_DEFAUT.copy(),
        "styles_images": STYLES_DEFAUT.copy(),
        "plan_secours": PLAN_SECOURS_DEFAUT.copy(),
        "observations": [],
        "config_complete": False,
        "mis_a_jour": date_utc(),
    }


def charger() -> dict:
    try:
        data = json.loads(FICHIER.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return valeur_defaut()
        base = valeur_defaut()
        # Fusion shallow pour les champs simples
        for k in ["prenom", "pays_cle", "pays_nom", "pays_adjectif",
                  "pays_adjectif_cap", "pays_gentille", "langue", "but_llm",
                  "charte_personnalisee", "config_complete"]:
            if k in data:
                base[k] = data[k]
        # Fusion pour les dictionnaires
        for k in ["phrases", "prompts"]:
            if k in data and isinstance(data[k], dict):
                base[k].update(data[k])
        # Fusion pour les listes
        for k in ["valeurs", "styles_images", "plan_secours", "observations"]:
            if k in data and isinstance(data[k], list) and data[k]:
                base[k] = data[k]
        return base
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return valeur_defaut()


def sauver(data: dict) -> dict:
    data["mis_a_jour"] = date_utc()
    DOSSIER.mkdir(parents=True, exist_ok=True)
    FICHIER.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def mettre_a_jour_profil(prenom: str = "", pays_cle: str = "",
                         but_llm: str = "", langue: str = "fr") -> dict:
    data = charger()
    if prenom:
        data["prenom"] = nettoyer_texte(prenom, 40)
    if but_llm:
        data["but_llm"] = nettoyer_texte(but_llm, 500)
    if langue:
        data["langue"] = nettoyer_texte(langue, 10)
    if pays_cle and pays_cle in PAYS_DEFAUT:
        pays = PAYS_DEFAUT[pays_cle]
        data["pays_cle"] = pays_cle
        data["pays_nom"] = pays["nom"]
        data["pays_adjectif"] = pays["adjectif"]
        data["pays_adjectif_cap"] = pays["adjectif"].capitalize()
        data["pays_gentille"] = pays["gentille"]
    data["config_complete"] = bool(data["prenom"] and data["but_llm"])
    return sauver(data)


def mettre_a_jour_phrase(cle: str, valeur: str) -> dict:
    data = charger()
    if cle in data["phrases"]:
        data["phrases"][cle] = nettoyer_texte(valeur, 200)
    return sauver(data)


def mettre_a_jour_prompt(cle: str, valeur: str) -> dict:
    data = charger()
    if cle in data["prompts"]:
        data["prompts"][cle] = valeur[:5000]
    return sauver(data)


def ajouter_observation(observation: str, source: str = "utilisateur") -> dict:
    texte = nettoyer_texte(observation, 1200)
    if not texte:
        raise ValueError("L’observation ne peut pas être vide.")
    data = charger()
    data["observations"].append({
        "texte": texte,
        "source": source[:40],
        "date": date_utc(),
    })
    data["observations"] = data["observations"][-200:]
    return sauver(data)


def contexte_prompt(prenom: str | None = None) -> str:
    """Génère le contexte mémoire pour les prompts."""
    data = charger()
    nom_session = data.get("prenom", "") if prenom is None else prenom
    observations = "\n".join(
        f"- {item.get('texte', '')} ({item.get('source', 'utilisateur')})"
        for item in data["observations"][-30:]
    ) or "- Aucune observation enregistrée pour le moment."
    valeurs = ", ".join(data.get("valeurs", VALEURS_DEFAUT))
    return (
        f"Prénom de l'utilisateur : {nom_session or 'non communiqué'}.\n"
        f"Pays : {data.get('pays_nom', 'Algérie')}.\n"
        f"But de l'IA : {data.get('but_llm', 'produire des articles')}.\n"
        f"Valeurs à faire vivre avec nuance : {valeurs}.\n"
        f"Mémoire enrichie avec l'utilisateur :\n{observations}"
    )


def get_prompt(cle: str) -> str:
    """Récupère un prompt configurable."""
    data = charger()
    return data["prompts"].get(cle, PROMPTS_DEFAUT.get(cle, ""))


def get_phrase(cle: str) -> str:
    """Récupère une phrase configurable."""
    data = charger()
    return data["phrases"].get(cle, PHRASES_DEFAUT.get(cle, ""))


def get_styles_images() -> list[str]:
    data = charger()
    pays_adjectif_cap = data.get("pays_adjectif_cap", "Algerian")
    pays_nom = data.get("pays_nom", "Algérie")
    return [
        s.format(adjectif_cap=pays_adjectif_cap, pays=pays_nom)
        for s in data.get("styles_images", STYLES_DEFAUT)
    ]


def get_plan_secours() -> list[tuple[str, str]]:
    data = charger()
    pays_nom = data.get("pays_nom", "Algérie")
    pays_adjectif = data.get("pays_adjectif", "algérien")
    return [
        (titre.format(pays=pays_nom, adjectif=pays_adjectif), agent)
        for titre, agent in data.get("plan_secours", PLAN_SECOURS_DEFAUT)
    ]


def get_charte() -> str:
    """Génère la charte éditoriale depuis la configuration."""
    data = charger()
    if data.get("charte_personnalisee"):
        return data["charte_personnalisee"]
    template = data["prompts"].get("charte", PROMPTS_DEFAUT["charte"])
    return template.format(
        langue=data.get("langue", "fr"),
        pays=data.get("pays_nom", "Algérie"),
    )


def get_config_publique() -> dict:
    """Configuration exposée au frontend (sans les prompts complets)."""
    data = charger()
    return {
        "prenom": data["prenom"],
        "pays_cle": data["pays_cle"],
        "pays_nom": data["pays_nom"],
        "pays_adjectif": data["pays_adjectif"],
        "langue": data["langue"],
        "but_llm": data["but_llm"],
        "valeurs": data["valeurs"],
        "phrases": data["phrases"],
        "config_complete": data["config_complete"],
        "pays_disponibles": list(PAYS_DEFAUT.keys()),
    }


def get_admin_config() -> dict:
    """Configuration complète pour l'admin."""
    data = charger()
    return {
        "prenom": data["prenom"],
        "pays_cle": data["pays_cle"],
        "pays_nom": data["pays_nom"],
        "pays_adjectif": data["pays_adjectif"],
        "langue": data["langue"],
        "but_llm": data["but_llm"],
        "valeurs": data["valeurs"],
        "charte_personnalisee": data["charte_personnalisee"],
        "phrases": data["phrases"],
        "prompts": data["prompts"],
        "styles_images": data["styles_images"],
        "plan_secours": data["plan_secours"],
        "pays_disponibles": PAYS_DEFAUT,
    }

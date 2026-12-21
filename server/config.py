"""Configuration libre du STAR-IA et catalogue d'agents/workflows Agnes."""
from __future__ import annotations

import copy
import json
import re
from datetime import datetime, timezone
from pathlib import Path

DOSSIER = Path.home() / "STARTRECK"
FICHIER = DOSSIER / "configuration.json"


def _dossier_courant() -> Path:
    from . import auth
    return auth.dossier_utilisateur_courant() or DOSSIER


def _fichier_courant() -> Path:
    from . import auth
    if auth.dossier_utilisateur_courant():
        return _dossier_courant() / "configuration.json"
    return FICHIER


VALEURS_DEFAUT = ["clarté", "rigueur", "utilité", "respect", "indépendance"]

PAYS_DEFAUT = {
    "algerie": {
        "nom": "Algérie", "adjectif": "algérien", "gentille": "algérienne",
        "drapeau": "drapeau-algerie.svg", "devise": "Vive l'Algérie !",
        "medias": ["tsa_algerie", "liberte_algerie", "el_watan", "aps", "el_moudjahid", "courrier_algerie"],
    },
    "france": {
        "nom": "France", "adjectif": "français", "gentille": "française",
        "drapeau": None, "devise": "Vive la France !",
        "medias": ["le_monde", "franceinfo", "le_figaro", "liberation"],
    },
    "monde": {
        "nom": "le monde", "adjectif": "international", "gentille": "internationale",
        "drapeau": None, "devise": "Vive le monde !",
        "medias": ["the_guardian", "rfi", "euronews_fr", "courrier_international_dz"],
    },
}

PHRASES_DEFAUT = {
    "accueil_titre": "Bienvenue dans votre STAR-IA",
    "accueil_sous_titre": "Votre assistant IA personnel et configurable",
    "bouton_article": "CRÉER MON CONTENU",
    "bouton_animer": "ANIMER L'ÉMISSION",
    "memoire_titre": "Enrichir la mémoire",
    "question_placeholder": "Écris ta demande exacte…",
    "analyse_titre": "SUGGESTIONS DE PROMPT",
    "loading_texte": "Chargement…",
    "agents_titre": "AGENTS & WORKFLOWS AGNES",
}

PROMPTS_DEFAUT = {
    "charte": """Charte STAR-IA :
- répondre en {langue}, avec un ton {ton} ;
- adapter le contenu à {public} et au domaine {domaine} ;
- tenir compte du contexte libre : {contexte} ;
-but de la demande : {but_llm} ;
- format privilégié : {format_prefere} ;
- valeurs : {valeurs} ;
- contraintes : {contraintes} ;
- sources privilégiées : {sources_privilegiees} ;
- ne jamais inventer une citation, une donnée chiffrée, une source ou le titre d'un expert ;
- signaler clairement toute information non vérifiable.""",

    "maitre": """Tu es le MAÎTRE DE FLOTTE du STAR-IA. Tu prépares {format_prefere} pour {prenom}.

Demande exacte : « {question} »
LIVRABLE VERROUILLÉ : {contrat}.

{charte}

Contexte et mémoire :
{memoire}

Décompose la demande en 3 à 5 sections utiles, sans imposer de sujet, de pays ou de culture.
Réponds UNIQUEMENT en JSON brut :
{{"maitre": "rôle du maître", "type_contenu": "{format_prefere}", "public": "{public}", "strategie": "1 phrase", "agents": [{{"nom": "…", "domaine": "…", "angle": "…"}}], "plan": [{{"n": 1, "titre": "…", "agent": "…", "angle": "…"}}]}}""",

    "expert": """Tu es {nom}, angle {domaine}. Tu écris une section de {format_prefere} pour {prenom}.

Demande : « {question} »
LIVRABLE VERROUILLÉ : {contrat} — ta section est un morceau de cette réponse exacte.

{charte}

Documents de recherche :
{docs}

Sections déjà écrites :
{resume}

Mémoire :
{memoire}
{memoire_contexte}
Ta section n°{n} — « {titre} » (angle : {angle_section}).
Écris au moins {min_mots} mots, avec une prose simple, précise et agréable.
Cite uniquement les sources présentes dans les documents et signale toute limite.
Texte seul, sans titre ni signature.""",

    "critique": """Tu es le COMITÉ DE LECTURE DU STAR-IA. Note cette section de 0 à 10 pour :
- sa réponse exacte à la demande ;
- son adéquation avec le contexte, le public et le format ;
- sa précision factuelle et la traçabilité des sources ;
- sa lisibilité (livrable attendu : {contrat}).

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
Ne rajoute aucune donnée ou citation absente du contenu.
Réponds UNIQUEMENT en JSON brut :
{{"titre": "…", "chapo": "…", "conclusion": "…"}}""",

    "reecriture": """Tu es {domaine}, contributeur du STAR-IA. Le comité demande une réécriture de « {titre} ».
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

    "analyse_saisie": """Tu es l'assistant IA de {prenom} pendant qu'il écrit sa demande.
Brouillon : « {brouillon} »

{memoire}

Propose 3 optimisations concrètes du brouillon, sans inventer de fait.
Réponds UNIQUEMENT en JSON brut :
{{"suggestions": ["optimisation 1", "optimisation 2", "optimisation 3"]}}
Si le brouillon est trop court, réponds {{"suggestions": []}}.""",

    "emission": """Tu écris une émission animée STAR-IA pour {prenom}.
Question : « {question} »
Article produit :
{article}

Documents :
{documents}

{memoire}

{charte}

Produis exactement 13 répliques courtes et alternées, structurées comme une émission de type NotebookLM :
chaque réplique doit avoir un titre de chapitre court, un emoji dédié, le texte à dire et les sources utilisée(s).
1. voix femme : résumé de la question ;
2. voix homme : implications et genèse du sujet ;
3. voix femme : première solution ;
4. voix homme : mise en place concrète ;
5. voix femme : portée dans le monde ;
6. voix homme : optimisation dans le contexte de l'utilisateur ;
7. voix femme : référence culturelle ou artistique pertinente, si vérifiable ;
8. voix homme : citation ou explication, sans invention ;
9. voix femme : penseur ou expert pertinent, si vérifiable ;
10. voix homme : point de vigilance ou contrepoint ;
11. voix femme : conclusion adressée à {prenom} ;
12. voix homme : invitation à approfondir ;
13. voix femme : question importante à poser à l'IA.

Réponds UNIQUEMENT en JSON brut :
{{"repliques": [{{"titre": "Ouverture", "emoji": "🎙️", "sources": ["URL source"], "voix": "F", "texte": "…"}}, {{"titre": "Contexte", "emoji": "🧭", "sources": [], "voix": "H", "texte": "…"}}]}}""",

    "donnees": """Extrais du sujet « {question} » uniquement des données chiffrées réellement présentes dans les documents.
Documents :
{documents}

Réponds UNIQUEMENT en JSON brut :
{{"donnees": [{{"indicateur": "nom", "valeur": 42, "unite": "unité", "annee": 2020, "source_url": "URL exacte", "contexte": "phrase courte"}}]}}
Si aucune donnée numérique n'est explicitement présente, réponds {{"donnees": []}}. N'invente aucun nombre.""",

    "classement": """Tu ranges une base de connaissances sans changer les faits.
Articles :
{entries}

Pour chaque article, donne une catégorie courte en {langue} et jusqu'à quatre tags.
Réponds UNIQUEMENT en JSON brut :
{{"classes": [{{"url": "URL exacte", "categorie": "catégorie", "tags": ["tag"]}}]}}
Ne classe que les URL fournis.""",

    "agent": """Tu es {nom}, agent Agnes du STAR-IA. Role : {role}. Mission : {mission}.

Configuration de l'utilisateur :
{contexte_configuration}

Mode d'utilisation : {mode}.
Demande ou texte à traiter :
---
{texte}
---
Consignes complémentaires :
{consignes}

Résultats des agents précédents :
{historique}

Applique ta mission avec le ton {ton}, en {langue}, pour {public}.
Ne invente aucune source, citation ou donnée. Réponds directement avec ton apport exploitable.""",
}

STYLES_DEFAUT = [
    "editorial illustration, clean geometry, warm natural light, no text",
    "contemporary documentary illustration, textured background, elegant composition, no text",
    "minimal graphic art, geometric motifs, respectful people, no text",
    "contemporary portrait and landscape illustration, natural light, no text",
    "cultural magazine illustration, intricate patterns, hopeful tone, no text",
]

PLAN_SECOURS_DEFAUT = [
    ("Le diagnostic : la situation et les faits sourcés", "Analyste"),
    ("La vision : besoins, contraintes et possibilités", "Médiateur"),
    ("Les références et experts vérifiables", "Mémorialiste"),
    ("Les actions concrètes et leurs limites", "Stratège"),
    ("Les questions à approfondir avec des sources", "Analyste"),
]

AGENTS_DEFAUT = [
    {
        "id": "analyste", "nom": "Analyste", "role": "analyse et structuration",
        "mission": "Clarifier la demande, identifier les besoins, les risques et les questions manquantes.",
        "prompt": PROMPTS_DEFAUT["agent"], "actif": True,
    },
    {
        "id": "redacteur", "nom": "Rédacteur", "role": "rédaction",
        "mission": "Produire une réponse claire, complète et adaptée au format demandé.",
        "prompt": PROMPTS_DEFAUT["agent"], "actif": True,
    },
    {
        "id": "verificateur", "nom": "Vérificateur", "role": "vérification",
        "mission": "Repérer les affirmations non sourcées, les contradictions et les informations manquantes.",
        "prompt": PROMPTS_DEFAUT["agent"], "actif": True,
    },
    {
        "id": "editeur", "nom": "Éditeur", "role": "synthèse",
        "mission": "Synthetiser les apports des agents en une réponse finale concise et actionnable.",
        "prompt": PROMPTS_DEFAUT["agent"], "actif": True,
    },
]

WORKFLOWS_DEFAUT = [
    {
        "id": "optimiser_question", "nom": "Optimiser la question",
        "description": "Analyse, reformulation et vérification avant de lancer la production.",
        "mode": "sequential", "usage": ["question"],
        "etapes": [{"agent": "analyste"}, {"agent": "verificateur"}, {"agent": "redacteur"}],
    },
    {
        "id": "redaction_multi_agents", "nom": "Rédaction multi-agents",
        "description": "Production, contrôle qualité et contraste en parallèle, puis synthèse finale.",
        "mode": "dag", "usage": ["article", "reecriture"],
        "etapes": [
            {"id": "analyse", "agent": "analyste"},
            {"id": "redaction", "agent": "redacteur", "depends_on": ["analyse"]},
            {"id": "verification", "agent": "verificateur", "depends_on": ["redaction"]},
            {"id": "contraste", "agent": "analyste", "depends_on": ["redaction"]},
            {"id": "synthese", "agent": "editeur", "depends_on": ["verification", "contraste"]},
        ],
    },
    {
        "id": "controle_qualite", "nom": "Contrôle qualité croisé",
        "description": "Deux regards complémentaires sur la demande ou l'article.",
        "mode": "parallel", "usage": ["question", "reecriture"],
        "etapes": [{"agent": "verificateur"}, {"agent": "analyste"}],
    },
]

CHAMPS_LIBRES = (
    "prenom", "nom_assistant", "contexte", "langue", "but_llm", "public_cible",
    "domaine", "ton", "format_prefere", "contraintes", "sources_privilegiees",
    "agents_souhaites", "workflows_souhaites", "valeurs",
)


def date_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def nettoyer_texte(texte: str, max_len: int = 500) -> str:
    nettoye = re.sub(r"[\x00-\x1f\x7f]", "", str(texte or ""))
    nettoye = re.sub(r"\s+", " ", nettoye).strip()
    return nettoye[:max_len]


def normaliser_liste(valeur) -> list[str]:
    if isinstance(valeur, str):
        valeur = re.split(r"[,;\n]", valeur)
    if not isinstance(valeur, (list, tuple)):
        return []
    return [nettoyer_texte(str(item), 120) for item in valeur if nettoyer_texte(str(item), 120)]


def slug(texte: str) -> str:
    valeur = re.sub(r"[^a-z0-9]+", "-", str(texte or "").lower()).strip("-")
    return valeur or "agent-personnalise"


def agent_personnalise(nom: str, index: int = 0) -> dict:
    nom_propre = nettoyer_texte(nom, 80) or f"Agent {index + 1}"
    return {
        "id": f"{slug(nom_propre)}-{index}", "nom": nom_propre,
        "role": "spécialiste personnalisé",
        "mission": f"Apporter une expertise {nom_propre} à la demande de l'utilisateur.",
        "prompt": PROMPTS_DEFAUT["agent"], "actif": True, "personnalise": True,
    }


def valider_agents(items) -> list[dict]:
    if not isinstance(items, list):
        raise ValueError("Les agents doivent être une liste.")
    resultat = []
    ids = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        nom = nettoyer_texte(item.get("nom") or item.get("id") or f"Agent {index + 1}", 80)
        identifiant = slug(item.get("id") or nom)
        if identifiant in ids:
            identifiant = f"{identifiant}-{index}"
        ids.add(identifiant)
        resultat.append({
            "id": identifiant, "nom": nom,
            "role": nettoyer_texte(item.get("role") or "assistant", 160),
            "mission": nettoyer_texte(item.get("mission") or item.get("description") or nom, 1000),
            "prompt": str(item.get("prompt") or PROMPTS_DEFAUT["agent"])[:5000],
            "actif": bool(item.get("actif", True)),
            "personnalise": bool(item.get("personnalise", False)),
            "timeout": max(1, min(600, int(item.get("timeout", 90)))),
            "retries": max(0, min(5, int(item.get("retries", 1)))),
        })
    return resultat


def valider_workflows(items) -> list[dict]:
    if not isinstance(items, list):
        raise ValueError("Les workflows doivent être une liste.")
    resultat = []
    ids = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        nom = nettoyer_texte(item.get("nom") or item.get("id") or f"Workflow {index + 1}", 100)
        identifiant = slug(item.get("id") or nom)
        if identifiant in ids:
            identifiant = f"{identifiant}-{index}"
        ids.add(identifiant)
        etapes = item.get("etapes") or []
        if not isinstance(etapes, list):
            etapes = []
        nettoyes = []
        for etape_index, etape in enumerate(etapes):
            if isinstance(etape, str):
                nettoyes.append({"agent": slug(etape)})
            elif isinstance(etape, dict) and etape.get("agent"):
                nettoye = {"agent": slug(str(etape["agent"]))}
                if etape.get("id"):
                    nettoye["id"] = slug(str(etape["id"]))
                elif item.get("mode") == "dag":
                    nettoye["id"] = f"etape-{etape_index + 1}"
                if etape.get("depends_on"):
                    nettoye["depends_on"] = [slug(str(dep)) for dep in etape["depends_on"]]
                nettoyes.append(nettoye)
        mode = item.get("mode") if item.get("mode") in {"sequential", "parallel", "dag"} else "sequential"
        resultat.append({
            "id": identifiant, "nom": nom,
            "description": nettoyer_texte(item.get("description") or nom, 500),
            "mode": mode,
            "timeout": max(1, min(3600, int(item.get("timeout", 300)))),
            "usage": normaliser_liste(item.get("usage") or ["question", "reecriture"]),
            "etapes": nettoyes, "personnalise": bool(item.get("personnalise", False)),
        })
    return resultat


def valeur_defaut() -> dict:
    return {
        "prenom": "", "nom_assistant": "STAR-IA", "contexte": "",
        "pays_cle": "personnalise", "pays_nom": "", "pays_adjectif": "personnalisé",
        "pays_adjectif_cap": "Personnalized", "pays_gentille": "personnalisée",
        "langue": "fr", "but_llm": "", "public_cible": "", "domaine": "",
        "ton": "clair, précis et bienveillant", "format_prefere": "article structuré",
        "valeurs": VALEURS_DEFAUT.copy(), "contraintes": "", "sources_privilegiees": "",
        "agents_souhaites": "", "workflows_souhaites": "",
        "charte_personnalisee": "", "phrases": PHRASES_DEFAUT.copy(),
        "prompts": PROMPTS_DEFAUT.copy(), "styles_images": STYLES_DEFAUT.copy(),
        "plan_secours": PLAN_SECOURS_DEFAUT.copy(),
        "agents": copy.deepcopy(AGENTS_DEFAUT), "workflows": copy.deepcopy(WORKFLOWS_DEFAUT),
        "observations": [], "config_complete": False, "questionnaire_complete": False,
        "mis_a_jour": date_utc(),
    }


def charger() -> dict:
    try:
        data = json.loads(_fichier_courant().read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return valeur_defaut()
        base = valeur_defaut()
        for key in (*CHAMPS_LIBRES, "pays_cle", "pays_nom", "pays_adjectif",
                    "pays_adjectif_cap", "pays_gentille", "charte_personnalisee",
                    "config_complete", "questionnaire_complete"):
            if key in data:
                base[key] = data[key]
        for key in ("phrases", "prompts"):
            if isinstance(data.get(key), dict):
                base[key].update(data[key])
        for key in ("valeurs", "styles_images", "plan_secours", "observations"):
            if isinstance(data.get(key), list) and data[key]:
                base[key] = data[key]
        for key in ("agents", "workflows"):
            if isinstance(data.get(key), list):
                base[key] = data[key]
        return base
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return valeur_defaut()


def sauver(data: dict) -> dict:
    data["mis_a_jour"] = date_utc()
    dossier = _dossier_courant()
    dossier.mkdir(parents=True, exist_ok=True)
    _fichier_courant().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def appliquer_preset_legacy(data: dict, pays_cle: str) -> None:
    if pays_cle not in PAYS_DEFAUT:
        return
    preset = PAYS_DEFAUT[pays_cle]
    data["pays_cle"] = pays_cle
    data["pays_nom"] = preset["nom"]
    data["pays_adjectif"] = preset["adjectif"]
    data["pays_adjectif_cap"] = preset["adjectif"].capitalize()
    data["pays_gentille"] = preset["gentille"]
    if not data.get("contexte"):
        data["contexte"] = preset["nom"]


def mettre_a_jour_profil(prenom: str | None = None, pays_cle: str | None = None,
                         but_llm: str | None = None, langue: str | None = None,
                         **champs) -> dict:
    data = charger()
    contexte_explicite = champs.get("contexte") is not None
    if prenom is not None:
        data["prenom"] = nettoyer_texte(prenom, 40)
    if but_llm is not None:
        data["but_llm"] = nettoyer_texte(but_llm, 1000)
    if langue is not None:
        data["langue"] = nettoyer_texte(langue, 30) or "fr"
    if pays_cle:
        appliquer_preset_legacy(data, pays_cle)
    for key, value in champs.items():
        if key not in CHAMPS_LIBRES or value is None:
            continue
        if key == "valeurs":
            data[key] = normaliser_liste(value) or data[key]
        else:
            data[key] = nettoyer_texte(str(value), 2000 if key in {"but_llm", "contraintes"} else 500)
    if contexte_explicite and data.get("contexte"):
        data["pays_cle"] = "personnalise"
        data["pays_nom"] = data["contexte"]
    data["config_complete"] = bool(data.get("prenom") and data.get("but_llm"))
    return sauver(data)


def appliquer_questionnaire(reponses: dict) -> dict:
    if not isinstance(reponses, dict):
        raise ValueError("Le questionnaire doit être un objet.")
    data = charger()
    contexte_fourni = "contexte" in reponses
    for key in CHAMPS_LIBRES:
        if key not in reponses:
            continue
        value = reponses[key]
        data[key] = normaliser_liste(value) if key == "valeurs" else nettoyer_texte(str(value), 2000 if key in {"but_llm", "contraintes"} else 500)
    if data.get("valeurs") is None:
        data["valeurs"] = VALEURS_DEFAUT.copy()
    if reponses.get("pays_cle"):
        appliquer_preset_legacy(data, str(reponses["pays_cle"]))
    if contexte_fourni and data.get("contexte"):
        data["pays_cle"] = "personnalise"
        data["pays_nom"] = data["contexte"]
    if isinstance(reponses.get("agents"), list):
        data["agents"] = valider_agents(reponses["agents"])
    else:
        data["agents"] = [agent for agent in data.get("agents", []) if not agent.get("personnalise", False)]
        if data.get("agents_souhaites"):
            data["agents"].extend(
                agent_personnalise(nom, i)
                for i, nom in enumerate(normaliser_liste(data["agents_souhaites"]))
            )
    if isinstance(reponses.get("workflows"), list):
        data["workflows"] = valider_workflows(reponses["workflows"])
    else:
        data["workflows"] = [workflow for workflow in data.get("workflows", []) if not workflow.get("personnalise", False)]
        if data.get("workflows_souhaites"):
            ids = [agent["id"] for agent in data.get("agents", []) if agent.get("actif", True)]
            data["workflows"].append({
                "id": "workflow-personnalise", "nom": nettoyer_texte(data["workflows_souhaites"], 100) or "Workflow personnel",
                "description": "Workflow créé depuis le questionnaire de l'utilisateur.",
                "mode": "sequential", "usage": ["question", "article", "reecriture"],
                "etapes": [{"agent": identifiant} for identifiant in ids], "personnalise": True,
            })
    data["questionnaire_complete"] = True
    data["config_complete"] = bool(data.get("prenom") and data.get("but_llm"))
    return sauver(data)


def mettre_a_jour_liste(cle: str, items) -> dict:
    data = charger()
    if cle == "agents":
        data["agents"] = valider_agents(items)
    elif cle == "workflows":
        data["workflows"] = valider_workflows(items)
    else:
        raise ValueError("Liste inconnue.")
    return sauver(data)


def mettre_a_jour_phrase(cle: str, valeur: str) -> dict:
    data = charger()
    if cle in data["phrases"]:
        data["phrases"][cle] = nettoyer_texte(valeur, 200)
    return sauver(data)


def mettre_a_jour_prompt(cle: str, valeur: str) -> dict:
    data = charger()
    if cle in data["prompts"]:
        data["prompts"][cle] = str(valeur)[:5000]
    return sauver(data)


def ajouter_observation(observation: str, source: str = "utilisateur") -> dict:
    texte = nettoyer_texte(observation, 1200)
    if not texte:
        raise ValueError("L’observation ne peut pas être vide.")
    data = charger()
    data["observations"].append({"texte": texte, "source": source[:40], "date": date_utc()})
    data["observations"] = data["observations"][-200:]
    return sauver(data)


def variables_prompt() -> dict:
    data = charger()
    contexte = data.get("contexte") or data.get("pays_nom") or "non précisé"
    return {
        "prenom": data.get("prenom") or "ami", "nom_assistant": data.get("nom_assistant") or "STAR-IA",
        "contexte": contexte, "pays": contexte, "pays_nom": contexte,
        "adjectif": data.get("pays_adjectif") or "personnalisé",
        "adjectif_cap": data.get("pays_adjectif_cap") or "Personnalized",
        "adjectives": data.get("pays_adjectif") or "personnalisés",
        "gentille": data.get("pays_gentille") or "personnalisée",
        "langue": data.get("langue") or "fr", "but_llm": data.get("but_llm") or "répondre précisément",
        "public": data.get("public_cible") or "utilisateur francophone",
        "public_cible": data.get("public_cible") or "utilisateur francophone",
        "domaine": data.get("domaine") or "tous domaines",
        "ton": data.get("ton") or "clair et précis",
        "format_prefere": data.get("format_prefere") or "article structuré",
        "valeurs": ", ".join(data.get("valeurs") or VALEURS_DEFAUT),
        "contraintes": data.get("contraintes") or "aucune contrainte particulière",
        "sources_privilegiees": data.get("sources_privilegiees") or "sources vérifiables et diverses",
    }


def contexte_prompt(prenom: str | None = None) -> str:
    data = charger()
    variables = variables_prompt()
    if prenom is not None:
        variables["prenom"] = prenom or "ami"
    observations = "\n".join(
        f"- {item.get('texte', '')} ({item.get('source', 'utilisateur')})"
        for item in data.get("observations", [])[-30:]
    ) or "- Aucune observation enregistrée."
    agents = ", ".join(agent.get("nom", "") for agent in data.get("agents", []) if agent.get("actif", True)) or "aucun"
    workflows = ", ".join(workflow.get("nom", "") for workflow in data.get("workflows", [])) or "aucun"
    return (
        f"Assistant : {variables['nom_assistant']}.\n"
        f"Prénom de l'utilisateur : {variables['prenom']}.\n"
        f"Contexte libre : {variables['contexte']}.\n"
        f"Domaine : {variables['domaine']}.\n"
        f"Public : {variables['public']}.\n"
        f"But : {variables['but_llm']}.\n"
        f"Format : {variables['format_prefere']}.\n"
        f"Ton : {variables['ton']}.\n"
        f"Langue : {variables['langue']}.\n"
        f"Valeurs : {variables['valeurs']}.\n"
        f"Contraintes : {variables['contraintes']}.\n"
        f"Sources : {variables['sources_privilegiees']}.\n"
        f"Agents disponibles : {agents}.\n"
        f"Workflows disponibles : {workflows}.\n"
        f"Mémoire enrichie :\n{observations}"
    )


def formater(template: str, **kwargs) -> str:
    variables = variables_prompt()
    variables.update(kwargs)
    try:
        return str(template).format(**variables)
    except (KeyError, ValueError):
        return str(template)


def get_prompt(cle: str) -> str:
    data = charger()
    return data["prompts"].get(cle, PROMPTS_DEFAUT.get(cle, ""))


def get_phrase(cle: str) -> str:
    data = charger()
    return data["phrases"].get(cle, PHRASES_DEFAUT.get(cle, ""))


def get_styles_images() -> list[str]:
    data = charger()
    return [formater(style) for style in data.get("styles_images", STYLES_DEFAUT)]


def get_plan_secours() -> list[tuple[str, str]]:
    data = charger()
    return [(formater(titre), agent) for titre, agent in data.get("plan_secours", PLAN_SECOURS_DEFAUT)]


def get_charte() -> str:
    data = charger()
    if data.get("charte_personnalisee"):
        return data["charte_personnalisee"]
    return formater(data["prompts"].get("charte", PROMPTS_DEFAUT["charte"]))


def resume_agents() -> list[dict]:
    return [
        {"id": agent.get("id"), "nom": agent.get("nom"), "role": agent.get("role"),
         "mission": agent.get("mission"), "actif": agent.get("actif", True)}
        for agent in charger().get("agents", [])
    ]


def resume_workflows() -> list[dict]:
    return [
        {"id": workflow.get("id"), "nom": workflow.get("nom"),
         "description": workflow.get("description"), "mode": workflow.get("mode"),
         "usage": workflow.get("usage", []), "etapes": workflow.get("etapes", [])}
        for workflow in charger().get("workflows", [])
    ]


def get_config_publique() -> dict:
    data = charger()
    resultat = {key: data.get(key, "") for key in CHAMPS_LIBRES}
    resultat.update({
        "pays_cle": data.get("pays_cle"), "pays_nom": data.get("pays_nom"),
        "pays_adjectif": data.get("pays_adjectif"), "valeurs": data.get("valeurs", []),
        "phrases": data.get("phrases", {}), "config_complete": data.get("config_complete", False),
        "questionnaire_complete": data.get("questionnaire_complete", False),
        "agents": resume_agents(), "workflows": resume_workflows(),
        "contexte_libre": True,
    })
    return resultat


def get_admin_config() -> dict:
    data = charger()
    resultat = get_config_publique()
    resultat.update({
        "charte_personnalisee": data.get("charte_personnalisee", ""),
        "prompts": data.get("prompts", {}), "styles_images": data.get("styles_images", []),
        "plan_secours": data.get("plan_secours", []), "agents": data.get("agents", []),
        "workflows": data.get("workflows", []),
    })
    return resultat

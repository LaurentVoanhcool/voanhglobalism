"""Génération IA des catalogues d'agents et de workflows."""
from __future__ import annotations

import hashlib
import json

from . import config, fleet


async def _appeler(prompt: str, max_tokens: int = 1800) -> dict:
    if not fleet.FLOTTE.cles:
        raise RuntimeError("Des clés API Agnes sont nécessaires pour générer les agents.")
    brut = await fleet.FLOTTE.call([{"role": "user", "content": prompt}], max_tokens, 0.4)
    data = fleet.extraire_json(brut)
    if not isinstance(data, dict):
        raise ValueError("Agnes n'a pas renvoyé une configuration JSON lisible.")
    return data


def _agents(items) -> list[dict]:
    agents = config.valider_agents(items)
    if not agents:
        raise ValueError("La génération doit contenir au moins un agent.")
    for agent in agents:
        agent["personnalise"] = True
    return agents


def _workflows(items, agents: list[dict]) -> list[dict]:
    if not isinstance(items, list) or not items:
        items = [{
            "nom": "Workflow personnalisé", "mode": "sequential",
            "etapes": [{"agent": agent["id"]} for agent in agents],
        }]
    correspondances = {}
    for agent in agents:
        correspondances[agent["id"]] = agent["id"]
        correspondances[config.slug(agent["nom"])] = agent["id"]
    normalises = []
    for item in items:
        if not isinstance(item, dict):
            continue
        item = dict(item)
        etapes = []
        for etape_index, etape in enumerate(item.get("etapes") or []):
            reference = etape if isinstance(etape, str) else etape.get("agent", "") if isinstance(etape, dict) else ""
            cle = config.slug(str(reference))
            if cle not in correspondances:
                raise ValueError(f"Le workflow référence un agent inconnu : {reference}")
            nettoye = dict(etape) if isinstance(etape, dict) else {}
            nettoye["agent"] = correspondances[cle]
            if nettoye.get("id"):
                nettoye["id"] = config.slug(str(nettoye["id"]))
            elif item.get("mode") == "dag":
                nettoye["id"] = f"etape-{etape_index + 1}"
            if nettoye.get("depends_on"):
                dependencies = []
                for dependency in nettoye["depends_on"]:
                    dep = config.slug(str(dependency))
                    if dep not in correspondances and dep not in {
                        config.slug(str(e.get("id", ""))) for e in item.get("etapes") or [] if isinstance(e, dict)
                    }:
                        raise ValueError(f"Le workflow référence une dépendance inconnue : {dependency}")
                    dependencies.append(correspondances.get(dep, dep))
                nettoye["depends_on"] = dependencies
            etapes.append(nettoye)
        item["etapes"] = etapes or [{"agent": agents[0]["id"]}]
        item["personnalise"] = True
        normalises.append(item)
    workflows = config.valider_workflows(normalises)
    if not workflows:
        raise ValueError("La génération doit contenir au moins un workflow.")
    for workflow in workflows:
        workflow["personnalise"] = True
    return workflows


async def generer_configuration(reponses: dict) -> dict:
    prompt = f"""Tu es l'architecte des assistants IA. À partir des besoins de l'utilisateur, crée des agents spécialistes et des workflows multi-agents réellement adaptés.

Besoins de l'utilisateur :
{json.dumps(reponses, ensure_ascii=False, indent=2)}

Configuration actuelle :
{config.contexte_prompt()}

Règles :
- crée 3 à 5 agents avec des rôles spécialisés complémentaires ;
- crée 2 workflows courts : un pour optimiser une question et un pour produire/réécrire ;
- chaque workflow doit référencer les identifiants des agents créés ;
- pour un workflow en mode dag, ajoute un id à chaque étape et des depends_on valides ;
- les agents doivent améliorer la qualité, vérifier les sources et ne jamais inventer ;
- la recherche web et la relecture qualité restent obligatoire dans la mission principale.

Réponds UNIQUEMENT en JSON brut :
{{"charte": "charte courte adaptée", "agents": [{{"id": "analyste-code", "nom": "…", "role": "…", "mission": "…"}}], "workflows": [{{"nom": "…", "description": "…", "mode": "sequential", "etapes": [{{"agent": "analyste-code"}}]}}]}}"""
    data = await _appeler(prompt)
    agents = _agents(data.get("agents"))
    workflows = _workflows(data.get("workflows"), agents)
    config.mettre_a_jour_liste("agents", agents)
    config.mettre_a_jour_liste("workflows", workflows)
    if data.get("charte"):
        courant = config.charger()
        courant["charte_personnalisee"] = str(data["charte"])[:5000]
        config.sauver(courant)
    return {"agents": agents, "workflows": workflows, "charte": data.get("charte", "")}


async def generer_pour_question(question: str, type_demande: str = "auto") -> dict:
    livrable = ("un code source complet, multi-fichiers si nécessaire, avec validation locale"
                if type_demande == "code" else "une réponse sous forme d'article structuré, sourcée et utile")
    prompt = f"""Tu es le chef de projet d'un système multi-agents. Pour la question suivante, crée des agents spécialistes temporaires et un workflow dédié très efficace.

Question : « {question} »
Livrable demandé : {livrable}

Contexte de l'utilisateur :
{config.contexte_prompt()}

Contraintes :
- crée 2 à 4 agents spécialisés directement utiles à cette question ;
- crée un workflow séquentiel court qui analyse, vérifie puis améliore ;
- ne remplace pas la recherche web et la relecture qualité de la mission ;
- n'invente aucune source, citation ou donnée.

Réponds UNIQUEMENT en JSON brut :
{{"explication": "pourquoi ces agents", "agents": [{{"id": "expert-sujet", "nom": "…", "role": "…", "mission": "…"}}], "workflow": {{"nom": "…", "description": "…", "mode": "sequential", "etapes": [{{"agent": "expert-sujet"}}]}}}}"""
    data = await _appeler(prompt, 1400)
    agents = _agents(data.get("agents"))
    workflows = _workflows([data.get("workflow") or {}], agents)
    workflow = workflows[0]
    workflow["id"] = "question_" + hashlib.sha1(question.encode()).hexdigest()[:10]
    return {
        "explication": str(data.get("explication", ""))[:500],
        "agents": agents, "workflow": workflow,
        "recherche_web": True, "verification_qualite": True,
    }


async def proposer_agents_workflows(question: str, type_demande: str = "auto") -> dict:
    """Propose le catalogue existant et, si nécessaire, un spécialiste IA dédié.

    Aucun agent n'est exécuté à cette étape : la réponse alimente uniquement les
    cases à cocher de l'interface. Les objets temporaires sont renvoyés avec leur
    workflow pour permettre leur exécution sans les persister implicitement.
    """
    question = (question or "").strip()
    if type_demande not in {"auto", "article", "code"}:
        raise ValueError("type_demande doit être auto, article ou code.")
    if not question:
        raise ValueError("Décris ta demande avant de proposer les agents.")
    courant = config.charger()
    agents_existants = [dict(a) for a in courant.get("agents", []) if a.get("actif", True)]
    workflows_existants = [dict(w) for w in courant.get("workflows", []) if w.get("etapes")]
    mot_code = any(mot in question.lower() for mot in ("code", "programme", "script", "application", "site web", "python", "javascript"))
    code = type_demande == "code" or (type_demande == "auto" and mot_code)
    agents_code = [a for a in agents_existants if any(
        mot in " ".join(str(a.get(k, "")) for k in ("role", "mission", "prompt")).lower()
        for mot in ("code", "développement", "programmation", "python", "javascript")
    )]
    doit_generer = not agents_existants or not workflows_existants or (code and not agents_code)
    genere = {"agents": [], "workflow": None, "explication": ""}
    if doit_generer:
        genere = await generer_pour_question(question, "code" if code else "auto")

    agents = agents_existants[:6]
    workflows = workflows_existants[:4]
    ids_agents = {a.get("id") for a in agents}
    correspondances: dict[str, str] = {}
    for agent in genere.get("agents") or []:
        if not isinstance(agent, dict) or not agent.get("id"):
            continue
        agent = dict(agent)
        ancien_id = str(agent["id"])
        nouvel_id = ancien_id
        if nouvel_id in ids_agents:
            nouvel_id = f"{ancien_id}-question"
        correspondances[ancien_id] = nouvel_id
        agent["id"] = nouvel_id
        agent["personnalise"] = True
        agents.append(agent)
        ids_agents.add(nouvel_id)
    if genere.get("workflow"):
        workflow = dict(genere["workflow"])
        if workflow.get("id") in {w.get("id") for w in workflows}:
            workflow["id"] = f"{workflow.get('id')}-question"
        etapes = []
        for etape in workflow.get("etapes") or []:
            etape = dict(etape) if isinstance(etape, dict) else {"agent": str(etape)}
            reference = str(etape.get("agent", ""))
            etape["agent"] = correspondances.get(reference, reference)
            etapes.append(etape)
        workflow["etapes"] = etapes
        workflows.append(workflow)

    for index, agent in enumerate(agents):
        agent["selectionne"] = index < 2
    for index, workflow in enumerate(workflows):
        workflow["selectionne"] = index == 0
    references_initiales = {
        config.slug(str(etape.get("agent", "")))
        for workflow in workflows if workflow.get("selectionne")
        for etape in workflow.get("etapes") or [] if isinstance(etape, dict)
    }
    for agent in agents:
        if (config.slug(str(agent.get("id", ""))) in references_initiales
                or config.slug(str(agent.get("nom", ""))) in references_initiales):
            agent["selectionne"] = True
    return {
        "question": question, "type_demande": "code" if code else "article",
        "agents": agents[:8], "workflows": workflows[:5],
        "source": "ia" if doit_generer else "bdd",
        "explication": genere.get("explication") or (
            "Agents et workflows déjà présents dans ta base locale."
        ),
    }

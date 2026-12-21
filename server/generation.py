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


async def generer_pour_question(question: str) -> dict:
    prompt = f"""Tu es le chef de projet d'un système multi-agents. Pour la question suivante, crée des agents spécialistes temporaires et un workflow dédié très efficace.

Question : « {question} »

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

"""Exécution fiable des agents Agnes et des workflows séquentiels, parallèles ou DAG."""
from __future__ import annotations

import asyncio

from . import agents, config, fleet


def liste_agents() -> list[dict]:
    return [agent for agent in config.charger().get("agents", []) if agent.get("actif", True)]


def liste_workflows() -> list[dict]:
    return config.charger().get("workflows", [])


def trouver_agent(identifiant: str) -> dict | None:
    return next((agent for agent in liste_agents() if agent.get("id") == identifiant), None)


def trouver_workflow(identifiant: str) -> dict | None:
    return next((workflow for workflow in liste_workflows() if workflow.get("id") == identifiant), None)


async def _publier(bus, evenement: dict) -> None:
    if bus is not None:
        await bus.publier(evenement)


def _agent_par_id(identifiant: str, supplementaires: list[dict] | None) -> dict | None:
    for agent in supplementaires or []:
        if agent.get("id") == identifiant or config.slug(agent.get("nom", "")) == identifiant:
            return agent
    return trouver_agent(identifiant)


async def executer_agent(agent: dict, texte: str, mode: str = "question",
                         consignes: str = "", historique: str = "") -> str:
    prompt = agents.formater_prompt(
        agent.get("prompt") or config.PROMPTS_DEFAUT["agent"],
        nom=agent.get("nom", "Agent"), role=agent.get("role", "assistant"),
        mission=agent.get("mission", agent.get("nom", "Aider l'utilisateur")),
        contexte_configuration=config.contexte_prompt(), mode=mode,
        texte=(texte or "")[:12000], consignes=(consignes or "")[:4000],
        historique=historique[-6000:] or "(aucun résultat précédent)",
    )
    tentatives = max(0, int(agent.get("retries", 1)))
    timeout = max(1.0, float(agent.get("timeout", 90)))
    for attempt in range(tentatives + 1):
        try:
            reponse = await asyncio.wait_for(
                fleet.FLOTTE.call([{"role": "user", "content": prompt}], 1400, 0.5),
                timeout=timeout,
            )
            return (reponse or "").strip()
        except asyncio.TimeoutError as exc:
            if attempt >= tentatives:
                raise RuntimeError(f"Timeout de l'agent {agent.get('nom', 'Agent')}") from exc
        except Exception:
            if attempt >= tentatives:
                raise
        if attempt < tentatives:
            await asyncio.sleep(0.25 * (2 ** attempt))
    raise RuntimeError(f"Agent {agent.get('nom', 'Agent')} indisponible")


def _historique(steps: list[dict]) -> str:
    return "\n".join(f"{step['agent']} :\n{step.get('resultat', '')}" for step in steps)


async def _sequential(workflow: dict, texte: str, mode: str, consignes: str,
                      supplementaires: list[dict] | None, bus) -> tuple[list[dict], str]:
    steps: list[dict] = []
    for etape in workflow.get("etapes") or []:
        identifiant = str(etape.get("agent", ""))
        agent = _agent_par_id(identifiant, supplementaires)
        if agent is None:
            raise ValueError(f"Agent inactif ou inconnu : {identifiant}")
        await _publier(bus, {"type": "workflow_agent_debut", "workflow": workflow.get("id"),
                             "agent": agent.get("nom")})
        try:
            resultat = await executer_agent(agent, texte, mode, consignes, _historique(steps))
        except Exception as exc:
            await _publier(bus, {"type": "workflow_erreur", "workflow": workflow.get("id"),
                                 "agent": agent.get("nom"), "texte": str(exc)[:300]})
            raise
        steps.append({"agent": agent.get("nom"), "resultat": resultat})
        await _publier(bus, {"type": "workflow_agent_fin", "workflow": workflow.get("id"),
                             "agent": agent.get("nom")})
    if not steps:
        raise ValueError("Ce workflow ne contient aucune étape exécutable.")
    return steps, steps[-1]["resultat"]


async def _parallel(workflow: dict, texte: str, mode: str, consignes: str,
                    supplementaires: list[dict] | None, bus) -> tuple[list[dict], str]:
    taches = []
    for etape in workflow.get("etapes") or []:
        identifiant = str(etape.get("agent", ""))
        agent = _agent_par_id(identifiant, supplementaires)
        if agent is None:
            raise ValueError(f"Agent inactif ou inconnu : {identifiant}")
        taches.append((agent, executer_agent(agent, texte, mode, consignes)))
    if not taches:
        raise ValueError("Aucun agent actif dans ce workflow.")
    await _publier(bus, {"type": "workflow_agent_debut", "workflow": workflow.get("id"),
                         "agents": [agent.get("nom") for agent, _ in taches]})
    resultats = await asyncio.gather(*(tache for _, tache in taches), return_exceptions=True)
    steps = []
    for (agent, _), resultat in zip(taches, resultats):
        if isinstance(resultat, Exception):
            await _publier(bus, {"type": "workflow_erreur", "workflow": workflow.get("id"),
                                 "agent": agent.get("nom"), "texte": str(resultat)[:300]})
            raise resultat
        steps.append({"agent": agent.get("nom"), "resultat": resultat})
        await _publier(bus, {"type": "workflow_agent_fin", "workflow": workflow.get("id"),
                             "agent": agent.get("nom")})
    return steps, "\n\n".join(step["resultat"] for step in steps)


async def _dag(workflow: dict, texte: str, mode: str, consignes: str,
               supplementaires: list[dict] | None, bus) -> tuple[list[dict], str]:
    prepares = []
    ids = set()
    for index, etape in enumerate(workflow.get("etapes") or []):
        if not isinstance(etape, dict) or not etape.get("agent"):
            raise ValueError("Chaque étape DAG doit avoir un agent.")
        identifiant = config.slug(str(etape.get("id") or f"etape-{index + 1}"))
        if identifiant in ids:
            raise ValueError(f"Identifiant d'étape dupliqué : {identifiant}")
        ids.add(identifiant)
        depends = [config.slug(str(dep)) for dep in etape.get("depends_on") or []]
        agent = _agent_par_id(config.slug(str(etape["agent"])), supplementaires)
        if agent is None:
            raise ValueError(f"Agent inactif ou inconnu : {etape['agent']}")
        prepares.append({"id": identifiant, "agent": agent, "depends_on": depends})
    if not prepares:
        raise ValueError("Ce workflow DAG ne contient aucune étape.")
    if any(dep not in ids for step in prepares for dep in step["depends_on"]):
        raise ValueError("Une dépendance DAG référence une étape inexistante.")
    pending = list(prepares)
    resultats: dict[str, str] = {}
    steps: list[dict] = []
    while pending:
        pretes = [step for step in pending if all(dep in resultats for dep in step["depends_on"])]
        if not pretes:
            raise ValueError("Dépendance circulaire ou impossibles à résoudre dans le DAG.")
        historique = "\n".join(f"{step['id']} :\n{resultats[step['id']]}" for step in steps)
        batch = await asyncio.gather(
            *(executer_agent(step["agent"], texte, mode, consignes, historique) for step in pretes),
            return_exceptions=True,
        )
        for step, resultat in zip(pretes, batch):
            if isinstance(resultat, Exception):
                await _publier(bus, {"type": "workflow_erreur", "workflow": workflow.get("id"),
                                     "agent": step["agent"].get("nom"), "texte": str(resultat)[:300]})
                raise resultat
            resultats[step["id"]] = resultat
            steps.append({"id": step["id"], "agent": step["agent"].get("nom"),
                          "depends_on": step["depends_on"], "resultat": resultat})
            pending.remove(step)
            await _publier(bus, {"type": "workflow_agent_fin", "workflow": workflow.get("id"),
                                 "agent": step["agent"].get("nom")})
    terminales = [step for step in steps if step["id"] not in {
        dep for autre in prepares for dep in autre["depends_on"]
    }]
    return steps, "\n\n".join(step["resultat"] for step in terminales)


async def _executer_workflow(identifiant: str, texte: str, mode: str, consignes: str,
                             bus, supplementaires: list[dict] | None,
                             supplementaire: dict | None) -> dict:
    workflow = supplementaire or trouver_workflow(identifiant)
    if workflow is None:
        raise ValueError(f"Workflow inconnu : {identifiant}")
    await _publier(bus, {"type": "workflow_debut", "workflow": identifiant,
                         "nom": workflow.get("nom", identifiant), "mode": workflow.get("mode", "sequential")})
    if workflow.get("mode") == "parallel":
        steps, resultat_final = await _parallel(workflow, texte, mode, consignes, supplementaires, bus)
    elif workflow.get("mode") == "dag":
        steps, resultat_final = await _dag(workflow, texte, mode, consignes, supplementaires, bus)
    else:
        steps, resultat_final = await _sequential(workflow, texte, mode, consignes, supplementaires, bus)
    await _publier(bus, {"type": "workflow_fin", "workflow": identifiant,
                         "nom": workflow.get("nom", identifiant), "etapes": len(steps)})
    return {"workflow_id": identifiant, "nom": workflow.get("nom", identifiant),
            "mode": workflow.get("mode", "sequential"), "steps": steps,
            "resultat": resultat_final, "historique": steps}


async def executer_workflow(identifiant: str, texte: str, mode: str = "question",
                            consignes: str = "", bus=None,
                            agents_supplementaires: list[dict] | None = None,
                            workflow_supplementaire: dict | None = None) -> dict:
    workflow = workflow_supplementaire or trouver_workflow(identifiant)
    timeout = max(1.0, float((workflow or {}).get("timeout", 300)))
    return await asyncio.wait_for(
        _executer_workflow(identifiant, texte, mode, consignes, bus,
                           agents_supplementaires, workflow_supplementaire),
        timeout=timeout,
    )

"""Exécution des agents logiques Agnes et de leurs workflows multi-agents."""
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
    reponse = await fleet.FLOTTE.call([{"role": "user", "content": prompt}], 1400, 0.5)
    return (reponse or "").strip()


async def executer_workflow(identifiant: str, texte: str, mode: str = "question",
                            consignes: str = "", bus=None,
                            agents_supplementaires: list[dict] | None = None,
                            workflow_supplementaire: dict | None = None) -> dict:
    workflow = workflow_supplementaire or trouver_workflow(identifiant)
    if workflow is None:
        raise ValueError(f"Workflow inconnu : {identifiant}")

    def agent_par_id(identifiant_agent: str) -> dict | None:
        for agent in agents_supplementaires or []:
            if agent.get("id") == identifiant_agent or config.slug(agent.get("nom", "")) == identifiant_agent:
                return agent
        return trouver_agent(identifiant_agent)
    etapes = workflow.get("etapes") or []
    if not etapes:
        raise ValueError("Ce workflow ne contient aucune étape.")
    await _publier(bus, {
        "type": "workflow_debut", "workflow": identifiant,
        "nom": workflow.get("nom", identifiant), "mode": workflow.get("mode", "sequential"),
    })
    steps: list[dict] = []
    historique = ""
    if workflow.get("mode") == "parallel":
        taches = []
        for etape in etapes:
            agent = agent_par_id(str(etape.get("agent", "")))
            if agent is None:
                steps.append({"agent": str(etape.get("agent", "")), "erreur": "agent inactif ou inconnu"})
                continue
            taches.append((agent, executer_agent(agent, texte, mode, consignes)))
        if not taches:
            raise ValueError("Aucun agent actif dans ce workflow.")
        await _publier(bus, {"type": "workflow_agent_debut", "workflow": identifiant,
                             "agents": [agent.get("nom") for agent, _ in taches]})
        resultats = await asyncio.gather(*(tache for _, tache in taches), return_exceptions=True)
        for (agent, _), resultat in zip(taches, resultats):
            if isinstance(resultat, Exception):
                steps.append({"agent": agent.get("nom"), "erreur": str(resultat)[:300]})
                continue
            steps.append({"agent": agent.get("nom"), "resultat": resultat})
            await _publier(bus, {"type": "workflow_agent_fin", "workflow": identifiant,
                                 "agent": agent.get("nom")})
        reussis = [step["resultat"] for step in steps if step.get("resultat")]
        if not reussis:
            raise RuntimeError("Tous les agents du workflow ont échoué.")
        resultat_final = "\n\n".join(reussis)
    else:
        for etape in etapes:
            identifiant_agent = str(etape.get("agent", ""))
            agent = agent_par_id(identifiant_agent)
            if agent is None:
                steps.append({"agent": identifiant_agent, "erreur": "agent inactif ou inconnu"})
                continue
            await _publier(bus, {"type": "workflow_agent_debut", "workflow": identifiant,
                                 "agent": agent.get("nom")})
            try:
                resultat = await executer_agent(agent, texte, mode, consignes, historique)
            except Exception as exc:
                steps.append({"agent": agent.get("nom"), "erreur": str(exc)[:300]})
                await _publier(bus, {"type": "workflow_erreur", "workflow": identifiant,
                                     "agent": agent.get("nom"), "texte": str(exc)[:300]})
                continue
            steps.append({"agent": agent.get("nom"), "resultat": resultat})
            historique += f"\n{agent.get('nom')} :\n{resultat}\n"
            await _publier(bus, {"type": "workflow_agent_fin", "workflow": identifiant,
                                 "agent": agent.get("nom")})
        reussis = [step["resultat"] for step in steps if step.get("resultat")]
        if not reussis:
            raise RuntimeError("Tous les agents du workflow ont échoué.")
        resultat_final = reussis[-1]
    await _publier(bus, {"type": "workflow_fin", "workflow": identifiant,
                         "nom": workflow.get("nom", identifiant), "etapes": len(steps)})
    return {
        "workflow_id": identifiant, "nom": workflow.get("nom", identifiant),
        "mode": workflow.get("mode", "sequential"), "steps": steps,
        "resultat": resultat_final, "historique": steps,
    }

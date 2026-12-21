"""Serveur local STAR-IA : configuration, profil, missions Agnes, SSE et export."""
from __future__ import annotations

import asyncio
import contextlib
import json
import time
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import (FileResponse, HTMLResponse, JSONResponse,
                               StreamingResponse)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agents, annuaire, animation, auth, coding, config, fleet, generation, leecher, maitre, medias, rendu, scenes, workflows

WEB = Path(__file__).resolve().parent.parent / "web"
app = FastAPI(title="STAR-IA")

MISSIONS: dict[int, maitre.Mission] = {}
TACHES: dict[int, asyncio.Task] = {}
_COMPTEUR = 0
SESSION_COOKIE = "star_session"
AUTH_PUBLIC = {
    "/api/auth/etat", "/api/auth/inscrire", "/api/auth/connexion",
    "/api/auth/deconnexion",
}
_PREPARES: set[tuple[int, str]] = set()
_CONTEXTE_ACTIF: tuple[int, str] | None = None


def _jeton_requete(request: Request) -> str | None:
    authorization = request.headers.get("authorization", "")
    if authorization.startswith("Bearer "):
        return authorization[7:].strip()
    return request.cookies.get(SESSION_COOKIE)


def _preparer_contexte(utilisateur: dict) -> None:
    global _CONTEXTE_ACTIF
    cle_contexte = (utilisateur["id"], str(auth.RACINE))
    if _CONTEXTE_ACTIF != cle_contexte:
        for tache in list(TACHES.values()):
            tache.cancel()
        TACHES.clear()
        MISSIONS.clear()
        BUS.journal.clear()
        BUS.abonnes.clear()
        _CONTEXTE_ACTIF = cle_contexte
    cle_preparation = cle_contexte
    if cle_preparation not in _PREPARES:
        medias.initialiser()
        annuaire.initialiser()
        _PREPARES.add(cle_preparation)
    if (fleet.FLOTTE.utilisateur_id != utilisateur["id"]
            or fleet.FLOTTE.utilisateur_racine != str(auth.RACINE)):
        fleet.FLOTTE.cles = []
        fleet.FLOTTE.charger()


@app.middleware("http")
async def protection_comptes(request: Request, call_next):
    chemin = request.url.path
    protege = chemin.startswith(("/api/", "/media/", "/portails/"))
    if not protege or chemin in AUTH_PUBLIC:
        return await call_next(request)
    utilisateur = auth.session_de_token(_jeton_requete(request))
    if utilisateur is None:
        return JSONResponse({"erreur": "Connexion requise."}, status_code=401)
    with auth.contexte_utilisateur(utilisateur):
        _preparer_contexte(utilisateur)
        return await call_next(request)


class Bus:
    """Bus d'événements : un flux SSE par client, un journal partagé."""

    def __init__(self) -> None:
        self.abonnes: set[asyncio.Queue] = set()
        self.journal: list[dict] = []

    async def publier(self, ev: dict) -> None:
        self.journal.append(ev)
        self.journal = self.journal[-800:]
        for q in list(self.abonnes):
            await q.put(ev)

    async def flux(self):
        q: asyncio.Queue = asyncio.Queue()
        self.abonnes.add(q)
        try:
            for ev in self.journal[-120:]:
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
            while True:
                ev = await q.get()
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        finally:
            self.abonnes.discard(q)


BUS = Bus()
MAITRE = maitre.Maitre(BUS)


class DemandeAuth(BaseModel):
    pseudo: str
    pin: str


class DemandeProposition(BaseModel):
    question: str
    type_demande: str = "auto"


class DemandeMission(BaseModel):
    question: str
    prenom: str = ""
    workflow_id: str = ""
    type_demande: str = "auto"
    agents_selectionnees: list[dict] = Field(default_factory=list)
    workflows_selectionnes: list[dict] = Field(default_factory=list)


class DemandeProfil(BaseModel):
    prenom: str = ""
    pays_cle: str = ""
    but_llm: str = ""
    langue: str = "fr"
    nom_assistant: str | None = None
    contexte: str | None = None
    public_cible: str | None = None
    domaine: str | None = None
    ton: str | None = None
    format_prefere: str | None = None
    contraintes: str | None = None
    sources_privilegiees: str | None = None
    agents_souhaites: str | None = None
    workflows_souhaites: str | None = None
    valeurs: object = None


class DemandeObservation(BaseModel):
    observation: str


class DemandeAnalyse(BaseModel):
    prenom: str = ""
    brouillon: str


class DemandeClassification(BaseModel):
    limite: int = 30


class ColleCles(BaseModel):
    texte: str


class ModifieQuestion(BaseModel):
    question: str


class DemandeExport(BaseModel):
    format: str = "portrait"


class DemandeReecriture(BaseModel):
    consignes: str
    workflow_id: str = ""


class DemandeQuestionnaire(BaseModel):
    reponses: dict
    generer: bool = True


class DemandeDecouverte(BaseModel):
    sujet: str = ""
    categorie: str = ""
    langue: str = "fr"
    limite: int = 8


class DemandeAnnuaireManuel(BaseModel):
    nom: str
    site: str
    flux: str
    categorie: str = ""
    sujet: str = ""
    langue: str = "fr"
    description: str = ""


class DemandePortail(BaseModel):
    question: str


class DemandeConnaissanceManuelle(BaseModel):
    url: str
    titre: str = ""
    texte: str = ""
    categorie: str = ""
    media: str = "Manuel"
    pays: str = "Divers"
    sujet: str = ""


class DemandeWorkflowExecution(BaseModel):
    workflow_id: str
    texte: str
    mode: str = "question"
    consignes: str = ""


class DemandeAgentExecution(BaseModel):
    agent_id: str
    texte: str
    mode: str = "question"
    consignes: str = ""


class DemandeAgents(BaseModel):
    agents: list[dict]


class DemandeWorkflows(BaseModel):
    workflows: list[dict]


class DemandePhrase(BaseModel):
    cle: str
    valeur: str


class DemandePrompt(BaseModel):
    cle: str
    valeur: str


@app.on_event("startup")
async def demarrage() -> None:
    auth.initialiser()
    medias.initialiser()
    annuaire.initialiser()
    n = fleet.FLOTTE.charger()
    cfg = config.charger()
    if n:
        origine = fleet.FLOTTE.origine or "cles.json ou environnement"
        await BUS.publier({"type": "systeme",
                           "texte": f"STAR-IA armé — {n} clé(s) API "
                           f"détectée(s) ({origine}). Production réelle.",
                           "cles": n})
        asyncio.create_task(fleet.FLOTTE.decouvrir_modeles())
    else:
        await BUS.publier({"type": "alerte",
                           "texte": "Aucune clé API : colle tes clés dans le cadre "
                           "« Clés API Agnes », ou remplis cles.json."})
    if not cfg.get("config_complete"):
        await BUS.publier({"type": "config_requise",
                           "texte": "Configuration initiale requise."})


@app.get("/", response_class=HTMLResponse)
async def hud() -> HTMLResponse:
    return (WEB / "index.html").read_text(encoding="utf-8")


@app.get("/hud.js")
async def hud_js() -> HTMLResponse:
    return HTMLResponse((WEB / "hud.js").read_text(encoding="utf-8"),
                        media_type="application/javascript")


@app.get("/hud.css")
async def hud_css() -> HTMLResponse:
    return HTMLResponse((WEB / "hud.css").read_text(encoding="utf-8"),
                        media_type="text/css")


app.mount("/vendor", StaticFiles(directory=str(WEB / "vendor"),
                                 check_dir=False), name="vendor")
app.mount("/assets", StaticFiles(directory=str(WEB / "assets"),
                                 check_dir=False), name="assets")


def _fichier_prive(racine: Path, chemin: str):
    base = racine.resolve()
    destination = (base / chemin).resolve()
    try:
        destination.relative_to(base)
    except ValueError:
        return JSONResponse({"erreur": "Fichier introuvable."}, status_code=404)
    if not destination.is_file():
        return JSONResponse({"erreur": "Fichier introuvable."}, status_code=404)
    return FileResponse(destination)


@app.get("/media/{chemin:path}")
async def media_prive(chemin: str):
    return _fichier_prive(fleet.media_courant(), chemin)


@app.get("/portails/{chemin:path}")
async def portail_prive(chemin: str):
    return _fichier_prive(coding._dossier_racine(), chemin)


def _reponse_session(utilisateur: dict, token: str) -> JSONResponse:
    with auth.contexte_utilisateur(utilisateur):
        configuration_complete = bool(config.charger().get("config_complete"))
    response = JSONResponse({
        "ok": True, "connecte": True, "utilisateur": utilisateur,
        "pseudo": utilisateur["pseudo"], "config_complete": configuration_complete,
    })
    response.set_cookie(SESSION_COOKIE, token, max_age=604800, httponly=True,
                        samesite="lax", secure=False, path="/")
    return response


@app.post("/api/auth/inscrire")
async def inscrire_compte(d: DemandeAuth) -> JSONResponse:
    try:
        utilisateur = auth.inscrire(d.pseudo, d.pin)
        utilisateur, token = auth.connecter(d.pseudo, d.pin)
    except ValueError as exc:
        return JSONResponse({"erreur": str(exc)}, status_code=400)
    return _reponse_session(utilisateur, token)


@app.post("/api/auth/connexion")
async def connecter_compte(d: DemandeAuth) -> JSONResponse:
    try:
        utilisateur, token = auth.connecter(d.pseudo, d.pin)
    except ValueError as exc:
        return JSONResponse({"erreur": str(exc)}, status_code=401)
    return _reponse_session(utilisateur, token)


@app.get("/api/auth/etat")
async def etat_authentification(request: Request) -> JSONResponse:
    utilisateur = auth.session_de_token(_jeton_requete(request))
    if utilisateur is None:
        return JSONResponse({"connecte": False, "besoin_compte": auth.nombre_utilisateurs() == 0})
    with auth.contexte_utilisateur(utilisateur):
        configuration_complete = bool(config.charger().get("config_complete"))
    return JSONResponse({"connecte": True, "utilisateur": utilisateur,
                         "pseudo": utilisateur["pseudo"],
                         "config_complete": configuration_complete})


@app.post("/api/auth/deconnexion")
async def deconnecter_compte(request: Request) -> JSONResponse:
    global _CONTEXTE_ACTIF
    auth.deconnecter(_jeton_requete(request))
    for tache in list(TACHES.values()):
        tache.cancel()
    TACHES.clear()
    MISSIONS.clear()
    BUS.journal.clear()
    BUS.abonnes.clear()
    _CONTEXTE_ACTIF = None
    fleet.FLOTTE.cles = []
    fleet.FLOTTE.utilisateur_id = None
    fleet.FLOTTE.utilisateur_racine = None
    response = JSONResponse({"ok": True, "connecte": False})
    response.delete_cookie(SESSION_COOKIE)
    return response


# ————— configuration —————
@app.get("/api/config")
async def get_config() -> JSONResponse:
    return JSONResponse(config.get_config_publique())


@app.get("/api/admin/config")
async def get_admin_config() -> JSONResponse:
    return JSONResponse(config.get_admin_config())


@app.post("/api/config/profil")
async def mettre_a_jour_profil(d: DemandeProfil) -> JSONResponse:
    data = config.mettre_a_jour_profil(
        prenom=d.prenom, pays_cle=d.pays_cle,
        but_llm=d.but_llm, langue=d.langue,
        nom_assistant=d.nom_assistant, contexte=d.contexte,
        public_cible=d.public_cible, domaine=d.domaine, ton=d.ton,
        format_prefere=d.format_prefere, contraintes=d.contraintes,
        sources_privilegiees=d.sources_privilegiees,
        agents_souhaites=d.agents_souhaites,
        workflows_souhaites=d.workflows_souhaites, valeurs=d.valeurs,
    )
    await BUS.publier({"type": "config", "config": config.get_config_publique()})
    return JSONResponse({"ok": True, "config": config.get_config_publique()})


@app.post("/api/config/questionnaire")
async def enregistrer_questionnaire(d: DemandeQuestionnaire) -> JSONResponse:
    try:
        config.appliquer_questionnaire(d.reponses)
    except ValueError as exc:
        return JSONResponse({"erreur": str(exc)}, status_code=400)
    generation_ia = {"statut": "ignore"}
    if d.generer:
        if not fleet.FLOTTE.cles:
            generation_ia = {"statut": "cles_requises"}
        else:
            try:
                resultat = await generation.generer_configuration(d.reponses)
                generation_ia = {
                    "statut": "ok",
                    "agents": [agent["nom"] for agent in resultat["agents"]],
                    "workflows": [workflow["nom"] for workflow in resultat["workflows"]],
                }
            except Exception as exc:
                generation_ia = {"statut": "erreur", "erreur": str(exc)[:300]}
    await BUS.publier({"type": "config", "config": config.get_config_publique()})
    return JSONResponse({
        "ok": True, "config": config.get_config_publique(),
        "agents": config.resume_agents(), "workflows": config.resume_workflows(),
        "generation_ia": generation_ia,
    })


@app.post("/api/config/agents")
async def modifier_agents(d: DemandeAgents) -> JSONResponse:
    try:
        data = config.mettre_a_jour_liste("agents", d.agents)
    except ValueError as exc:
        return JSONResponse({"erreur": str(exc)}, status_code=400)
    await BUS.publier({"type": "config", "config": config.get_config_publique()})
    return JSONResponse({"ok": True, "agents": data["agents"]})


@app.post("/api/config/workflows")
async def modifier_workflows(d: DemandeWorkflows) -> JSONResponse:
    try:
        data = config.mettre_a_jour_liste("workflows", d.workflows)
    except ValueError as exc:
        return JSONResponse({"erreur": str(exc)}, status_code=400)
    await BUS.publier({"type": "config", "config": config.get_config_publique()})
    return JSONResponse({"ok": True, "workflows": data["workflows"]})


@app.post("/api/config/phrase")
async def mettre_a_jour_phrase(d: DemandePhrase) -> JSONResponse:
    data = config.mettre_a_jour_phrase(d.cle, d.valeur)
    return JSONResponse({"ok": True, "phrases": data["phrases"]})


@app.post("/api/config/prompt")
async def mettre_a_jour_prompt(d: DemandePrompt) -> JSONResponse:
    data = config.mettre_a_jour_prompt(d.cle, d.valeur)
    return JSONResponse({"ok": True, "prompts": data["prompts"]})


@app.post("/api/config/reset")
async def reset_config() -> JSONResponse:
    data = config.valeur_defaut()
    config.sauver(data)
    await BUS.publier({"type": "config", "config": config.get_config_publique()})
    return JSONResponse({"ok": True, "config": config.get_config_publique()})


# ————— agents et workflows Agnes —————
@app.get("/api/agents")
async def liste_agents_api() -> JSONResponse:
    return JSONResponse({"agents": workflows.liste_agents()})


@app.get("/api/workflows")
async def liste_workflows_api() -> JSONResponse:
    return JSONResponse({"workflows": workflows.liste_workflows()})


@app.post("/api/agents/executer")
async def executer_agent_api(d: DemandeAgentExecution) -> JSONResponse:
    if not fleet.FLOTTE.cles:
        return JSONResponse({"erreur": "Arme d’abord tes clés API Agnes."}, status_code=503)
    texte = (d.texte or "").strip()
    if not texte:
        return JSONResponse({"erreur": "Le texte à traiter est vide."}, status_code=400)
    agent = workflows.trouver_agent(d.agent_id)
    if agent is None:
        return JSONResponse({"erreur": "Agent inactif ou inconnu."}, status_code=404)
    try:
        resultat = await workflows.executer_agent(agent, texte, mode=d.mode, consignes=d.consignes)
    except Exception as exc:
        return JSONResponse({"erreur": f"Agent indisponible : {str(exc)[:300]}"}, status_code=502)
    await BUS.publier({"type": "workflow_agent_fin", "agent": agent.get("nom")})
    return JSONResponse({"agent_id": agent.get("id"), "nom": agent.get("nom"), "resultat": resultat})


@app.post("/api/workflows/executer")
async def executer_workflow_api(d: DemandeWorkflowExecution) -> JSONResponse:
    if not fleet.FLOTTE.cles:
        return JSONResponse({"erreur": "Arme d’abord tes clés API Agnes."}, status_code=503)
    texte = (d.texte or "").strip()
    if not texte:
        return JSONResponse({"erreur": "Le texte à traiter est vide."}, status_code=400)
    try:
        resultat = await workflows.executer_workflow(
            d.workflow_id, texte, mode=d.mode, consignes=d.consignes, bus=BUS,
        )
    except ValueError as exc:
        return JSONResponse({"erreur": str(exc)}, status_code=404)
    except Exception as exc:
        return JSONResponse({"erreur": f"Workflow indisponible : {str(exc)[:300]}"}, status_code=502)
    return JSONResponse(resultat)


# ————— annuaire RSS et connaissances manuelles —————
@app.get("/api/annuaire")
async def liste_annuaire_api(categorie: str = "", sujet: str = "") -> JSONResponse:
    return JSONResponse({"entrees": annuaire.liste(categorie, sujet)})


@app.post("/api/annuaire/decouvrir")
async def decouvrir_annuaire_api(d: DemandeDecouverte) -> JSONResponse:
    try:
        entrees = await annuaire.decouvrir(
            sujet=d.sujet, categorie=d.categorie, langue=d.langue,
            limite=max(1, min(d.limite, 20)),
        )
    except ValueError as exc:
        return JSONResponse({"erreur": str(exc)}, status_code=400)
    except Exception as exc:
        return JSONResponse({"erreur": f"Découverte indisponible : {str(exc)[:300]}"}, status_code=502)
    return JSONResponse({"ok": True, "entrees": entrees, "total": len(entrees)})


@app.post("/api/annuaire/ajouter")
async def ajouter_annuaire_api(d: DemandeAnnuaireManuel) -> JSONResponse:
    try:
        entree = annuaire.ajouter(
            nom=d.nom, site=d.site, flux=d.flux, categorie=d.categorie,
            sujet=d.sujet, langue=d.langue, description=d.description,
        )
    except ValueError as exc:
        return JSONResponse({"erreur": str(exc)}, status_code=400)
    return JSONResponse({"ok": True, "entree": entree})


@app.post("/api/annuaire/{identifiant}/tester")
async def tester_annuaire_api(identifiant: str) -> JSONResponse:
    entree = await annuaire.tester_entree(identifiant)
    if entree is None:
        return JSONResponse({"erreur": "Entrée introuvable."}, status_code=404)
    return JSONResponse({"ok": True, "entree": entree})


@app.post("/api/connaissances/ajouter")
async def ajouter_connaissance_api(d: DemandeConnaissanceManuelle) -> JSONResponse:
    try:
        doc = await medias.ajouter_connaissance_manuelle(
            url=d.url, titre=d.titre, texte=d.texte, categorie=d.categorie,
            media=d.media, pays=d.pays, sujet=d.sujet,
        )
    except ValueError as exc:
        return JSONResponse({"erreur": str(exc)}, status_code=400)
    except Exception as exc:
        return JSONResponse({"erreur": f"Ajout impossible : {str(exc)[:300]}"}, status_code=502)
    await BUS.publier({"type": "connaissance_ajoutee", "url": doc["url"], "titre": doc["titre"]})
    return JSONResponse({"ok": True, "connaissance": doc, "stats": medias.stats()})


@app.post("/api/connaissances/importer-legacy")
async def importer_legacy_api() -> JSONResponse:
    resultat = medias.importer_legacy()
    await BUS.publier({"type": "legacy_importe", **resultat})
    return JSONResponse({"ok": True, **resultat, "stats": medias.stats(),
                         "legacy_disponible": medias.legacy_disponible()})


# ————— événements —————
@app.get("/api/events")
async def events() -> StreamingResponse:
    return StreamingResponse(BUS.flux(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})


@app.get("/api/journal")
async def journal() -> JSONResponse:
    return JSONResponse(BUS.journal[-200:])


@app.get("/api/flotte")
async def flotte() -> JSONResponse:
    return JSONResponse({"cles": fleet.FLOTTE.stats(),
                         "armee": bool(fleet.FLOTTE.cles),
                         "origine": fleet.FLOTTE.origine,
                         "chemins": [str(p) for p in
                                     fleet.FLOTTE.chemins_cles()[:3]]})


@app.post("/api/flotte/modeles")
async def decouvrir_modeles_api() -> JSONResponse:
    if not fleet.FLOTTE.cles:
        return JSONResponse({"erreur": "Aucune clé API armée."}, status_code=503)
    try:
        stats = await asyncio.wait_for(fleet.FLOTTE.decouvrir_modeles(), timeout=45)
    except Exception as exc:
        return JSONResponse({"erreur": f"Découverte des modèles impossible : {str(exc)[:240]}"},
                            status_code=502)
    return JSONResponse({"ok": True, "cles": stats})


@app.post("/api/portail/generer")
async def generer_portail_api(d: DemandePortail) -> JSONResponse:
    try:
        resultat = await asyncio.wait_for(coding.generer(d.question), timeout=240)
    except ValueError as exc:
        return JSONResponse({"erreur": str(exc)}, status_code=400)
    except Exception as exc:
        return JSONResponse({"erreur": f"Portail indisponible : {str(exc)[:240]}"}, status_code=502)
    await BUS.publier({"type": "portail_genere", "id": resultat["id"],
                       "preview": resultat["preview"], "fichiers": len(resultat["files"])})
    return JSONResponse({"ok": True, **resultat})


# ————— medias —————
@app.get("/api/medias")
async def liste_medias_api() -> JSONResponse:
    return JSONResponse({
        "medias": medias.liste_medias(),
        "stats": medias.stats(),
        "moteurs_sans_cle": list(leecher.MOTEURS),
    })


@app.post("/api/medias/tester")
async def tester_medias_api() -> JSONResponse:
    await medias.tester_disponibilite(tous=True)
    return JSONResponse({"medias": medias.liste_medias(), "stats": medias.stats()})


@app.get("/api/connaissances")
async def liste_connaissances_api(q: str = "", categorie: str = "") -> JSONResponse:
    return JSONResponse({
        "items": medias.connaissances(q, categorie),
        "categories": medias.categories(),
        "stats": medias.stats(),
    })


@app.post("/api/connaissances/classer")
async def classer_connaissances_api(d: DemandeClassification) -> JSONResponse:
    if not fleet.FLOTTE.cles:
        return JSONResponse({"erreur": "Arme d’abord tes clés API Agnes."}, status_code=503)
    entries = [entry for entry in medias.connaissances(limite=max(1, min(d.limite, 100)))
               if not entry.get("categorie")]
    if not entries:
        entries = medias.connaissances(limite=max(1, min(d.limite, 100)))
    classes = await maitre.classer_avec_ia(entries)
    total = medias.mettre_a_jour_classes(classes)
    await BUS.publier({"type": "classification", "total": total})
    return JSONResponse({"ok": True, "classes": total,
                         "stats": medias.stats()})


# ————— clés API —————
@app.post("/api/cles")
async def coller_cles(d: ColleCles) -> JSONResponse:
    n = fleet.FLOTTE.armer_texte(d.texte)
    if not n:
        return JSONResponse({"erreur": "aucune clé valide trouvée (il faut "
                             "au moins une clé sk-…)"}, status_code=400)
    await BUS.publier({"type": "systeme",
                       "texte": f"Flotte armée à chaud — {n} clé(s) collée(s) "
                       "dans le HUD et sauvegardée(s).",
                       "cles": n})
    return JSONResponse({"cles": n, "stats": fleet.FLOTTE.stats(),
                         "armee": True})


# ————— profil (compatibilité) —————
@app.get("/api/profil")
async def profil() -> JSONResponse:
    return JSONResponse(config.charger())


@app.post("/api/profil")
async def enregistrer_profil(d: DemandeProfil) -> JSONResponse:
    data = config.mettre_a_jour_profil(prenom=d.prenom)
    await BUS.publier({"type": "profil", "prenom": data["prenom"]})
    return JSONResponse({"prenom": data["prenom"], "profil": data})


@app.post("/api/memoire")
async def enrichir_memoire(d: DemandeObservation) -> JSONResponse:
    try:
        data = config.ajouter_observation(d.observation)
    except ValueError as exc:
        return JSONResponse({"erreur": str(exc)}, status_code=400)
    await BUS.publier({"type": "memoire", "total": len(data["observations"])})
    return JSONResponse({"ok": True, "total": len(data["observations"])})


# ————— analyse de saisie (suggestions de prompts) —————
@app.post("/api/brouillon/analyser")
async def analyser_brouillon(d: DemandeAnalyse) -> JSONResponse:
    if not fleet.FLOTTE.cles:
        return JSONResponse({"erreur": "Arme d’abord tes clés API Agnes."},
                            status_code=503)
    brouillon = (d.brouillon or "")[:4000].strip()
    if len(brouillon) < 12:
        return JSONResponse({"suggestions": []})
    try:
        prenom = config.nettoyer_texte(d.prenom, 40) or "ami"
    except ValueError:
        prenom = "ami"
    prompt = agents.get_analyse_saisie(
        prenom=prenom, brouillon=brouillon,
        memoire=config.contexte_prompt(prenom))
    try:
        brut = await fleet.FLOTTE.call(
            [{"role": "user", "content": prompt}], 700, 0.4)
    except Exception as exc:
        return JSONResponse({"erreur": f"Analyse indisponible : {str(exc)[:160]}"},
                            status_code=502)
    data = fleet.extraire_json(brut)
    if not isinstance(data, dict):
        return JSONResponse({"erreur": "L’IA n’a pas renvoyé une analyse lisible."},
                            status_code=502)
    suggestions = data.get("suggestions", [])
    if not isinstance(suggestions, list):
        suggestions = []
    return JSONResponse({"suggestions": [str(s)[:300] for s in suggestions[:3]]})


# ————— archive des missions —————
@app.get("/api/historique")
async def historique() -> JSONResponse:
    entrees = maitre.charger_archive()
    return JSONResponse([{"id": e["id"], "question": e["question"],
                          "date": e.get("date"), "statut": e.get("statut"),
                          "titre": e.get("titre", "")}
                         for e in sorted(entrees,
                                         key=lambda x: x["id"],
                                         reverse=True)])


@app.get("/api/historique/{mid}")
async def historique_detail(mid: int) -> JSONResponse:
    for e in maitre.charger_archive():
        if e.get("id") == mid:
            return JSONResponse(e)
    return JSONResponse({"erreur": "mission inconnue dans l'archive"},
                        status_code=404)


@app.put("/api/historique/{mid}")
async def historique_modifier(mid: int, d: ModifieQuestion) -> JSONResponse:
    entrees = maitre.charger_archive()
    for e in entrees:
        if e.get("id") == mid:
            if d.question.strip():
                e["question"] = d.question.strip()
            maitre.sauver_archive(entrees)
            return JSONResponse({"ok": True, "question": e["question"]})
    return JSONResponse({"erreur": "mission inconnue"}, status_code=404)


@app.delete("/api/historique/{mid}")
async def historique_supprimer(mid: int) -> JSONResponse:
    entrees = maitre.charger_archive()
    reste = [e for e in entrees if e.get("id") != mid]
    if len(reste) == len(entrees):
        return JSONResponse({"erreur": "mission inconnue"}, status_code=404)
    maitre.sauver_archive(reste)
    MISSIONS.pop(mid, None)
    return JSONResponse({"ok": True, "restantes": len(reste)})


@app.post("/api/historique/{mid}/relancer")
async def historique_relancer(mid: int) -> JSONResponse:
    question = ""
    prenom = ""
    for e in maitre.charger_archive():
        if e.get("id") == mid:
            question = e.get("question", "")
            prenom = e.get("prenom", "")
    if not question.strip():
        return JSONResponse({"erreur": "mission inconnue ou question vide"},
                            status_code=404)
    return await creer_mission(DemandeMission(question=question, prenom=prenom))


# ————— missions —————
@app.get("/api/decor/{type_}/{palette}")
async def decor(type_: str, palette: str) -> HTMLResponse:
    """Le décor SVG cinématique animé d'une scène (mis en cache)."""
    return HTMLResponse(scenes.decor_svg(type_, palette), media_type="image/svg+xml")


@app.get("/api/mission/{mid}/scene/{index}.svg")
async def scene_emission_svg(mid: int, index: int) -> HTMLResponse:
    mission = MISSIONS.get(mid)
    manifest = mission.manifest if mission else next(
        (e.get("manifest") or [] for e in maitre.charger_archive() if e.get("id") == mid), [],
    )
    if index < 0 or index >= len(manifest):
        return HTMLResponse("Scène introuvable", status_code=404)
    return HTMLResponse(animation.scene_svg(manifest[index]), media_type="image/svg+xml")


def _generation_depuis_selection(agents: list[dict], workflows_selectionnes: list[dict]) -> dict:
    if not agents and not workflows_selectionnes:
        return {}
    return {
        "agents": agents, "workflows": workflows_selectionnes,
        "workflow": workflows_selectionnes[0] if workflows_selectionnes else None,
        "explication": "Sélection validée par l'utilisateur avant le travail.",
    }


async def _executer_selection_code(mission: maitre.Mission) -> str:
    selection = mission.generation_question
    agents = selection.get("agents") or []
    workflows_selectionnes = selection.get("workflows") or []
    if selection.get("workflow") and not workflows_selectionnes:
        workflows_selectionnes = [selection["workflow"]]
    apports: list[str] = []
    documents = "\n".join(
        f"- {doc.get('titre', '')} ({doc.get('url', '')}) : {doc.get('texte', '')[:300]}"
        for doc in mission.docs[:8]
    ) or "(aucun document)"
    texte_sources = f"{mission.question}\n\nSources web réunies :\n{documents}"
    references = {
        config.slug(str(etape.get("agent", "")))
        for workflow in workflows_selectionnes for etape in workflow.get("etapes") or []
        if isinstance(etape, dict)
    }
    for workflow in workflows_selectionnes:
        resultat = await workflows.executer_workflow(
            workflow["id"], texte_sources, mode="code",
            agents_supplementaires=agents, workflow_supplementaire=workflow, bus=BUS,
        )
        apports.append(resultat.get("resultat", ""))
        await BUS.publier({"type": "agents_question_resultat", "mission": mission.id,
                           "workflow": workflow.get("nom"),
                           "texte": resultat.get("resultat", "")[:1200]})
    agents_additionnels = [
        agent for agent in agents
        if config.slug(str(agent.get("id", ""))) not in references
        and config.slug(str(agent.get("nom", ""))) not in references
    ]
    if agents_additionnels:
        resultats = await asyncio.gather(
            *(workflows.executer_agent(agent, texte_sources, mode="code")
              for agent in agents_additionnels), return_exceptions=True,
        )
        for agent, resultat in zip(agents_additionnels, resultats):
            if isinstance(resultat, Exception):
                raise resultat
            apports.append(resultat)
            await BUS.publier({"type": "agents_question_resultat", "mission": mission.id,
                               "workflow": agent.get("nom"), "texte": resultat[:1200]})
    return "\n\n".join(apports)


async def _lancer_code(mission: maitre.Mission) -> None:
    try:
        mission.phase = mission.statut = "agents"
        await MAITRE.rechercher(mission)
        apport = await _executer_selection_code(mission)
        documents = "\n".join(
            f"- {doc.get('titre', '')} ({doc.get('url', '')})"
            for doc in mission.docs[:8]
        )
        contexte_code = (apport + ("\n\nSources web :\n" + documents if documents else "")
                         + ("\n\nConsignes de réécriture :\n" + mission.memoire if mission.memoire else "")).strip()
        if apport:
            mission.apport_agents = (mission.apport_agents + "\n" + apport).strip()
        mission.phase = mission.statut = "code"
        await BUS.publier({"type": "code_en_cours", "mission": mission.id})
        portail = await coding.generer(mission.question, contexte_agents=contexte_code)
        mission.portail = portail
        mission.article = f"# {mission.question[:80]}\n\nPortail multi-fichiers généré avec les agents sélectionnés."
        mission.phase = mission.statut = "livrée"
        maitre.archiver(mission)
        await BUS.publier({"type": "code_livre", "mission": mission.id,
                           "portail": portail, "titre": mission.question[:80],
                           "duree": round(time.monotonic() - mission.t0, 1)})
    except Exception as exc:
        mission.phase = mission.statut = "erreur"
        await BUS.publier({"type": "erreur", "mission": mission.id,
                           "texte": f"Production du code impossible : {str(exc)[:300]}"})


async def _lancer_mission(question: str, consignes: str = "",
                          ancien_article: str = "", prenom: str = "",
                          workflow_id: str = "", type_demande: str = "auto",
                          agents_selectionnees: list[dict] | None = None,
                          workflows_selectionnes: list[dict] | None = None) -> JSONResponse:
    global _COMPTEUR
    if not question.strip():
        return JSONResponse({"erreur": "question vide"}, status_code=400)
    if type_demande not in {"auto", "article", "code"}:
        return JSONResponse({"erreur": "type_demande doit être auto, article ou code"}, status_code=400)
    if not fleet.FLOTTE.cles:
        return JSONResponse({"erreur": "aucune clé API armée : colle tes "
                             "clés dans le cadre « Clés API Agnes », ou "
                             "remplis cles.json"}, status_code=503)
    apport_agents = ""
    if workflow_id:
        try:
            resultat_workflow = await workflows.executer_workflow(
                workflow_id, question.strip(), mode="question", bus=BUS,
            )
            apport_agents = resultat_workflow.get("resultat", "")
        except Exception as exc:
            return JSONResponse({"erreur": f"Workflow refusé : {str(exc)[:300]}"}, status_code=502)
        agents_selectionnees = []
        workflows_selectionnes = []
    elif not agents_selectionnees and not workflows_selectionnes:
        agents_selectionnees = workflows.liste_agents()[:2]
        workflows_selectionnes = workflows.liste_workflows()[:1]
    generation_question = _generation_depuis_selection(
        agents_selectionnees or [], workflows_selectionnes or [],
    )
    _COMPTEUR += 1
    mid = _COMPTEUR
    mission = maitre.Mission(
        mid, question.strip(), consignes, ancien_article, prenom,
        apport_agents=apport_agents, generation_question=generation_question,
        type_demande=type_demande,
    )
    MISSIONS[mid] = mission
    await BUS.publier({"type": "mission", "mission": mid,
                       "question": mission.question, "contrat": mission.contrat,
                       "type_demande": mission.type_demande,
                       "reecriture": bool(mission.memoire)})
    if mission.contrat.get("kind") == "code":
        TACHES[mid] = asyncio.create_task(_lancer_code(mission))
    else:
        TACHES[mid] = asyncio.create_task(MAITRE.lancer(mission))
    return JSONResponse({"mission": mid, "contrat": mission.contrat,
                         "type_demande": mission.type_demande,
                         "reecriture": bool(mission.memoire)})


@app.post("/api/mission/propositions")
async def proposer_mission(d: DemandeProposition) -> JSONResponse:
    if not fleet.FLOTTE.cles:
        return JSONResponse({"erreur": "Arme d'abord tes clés API Agnes."}, status_code=503)
    try:
        proposition = await asyncio.wait_for(
            generation.proposer_agents_workflows(d.question, d.type_demande), timeout=120,
        )
    except ValueError as exc:
        return JSONResponse({"erreur": str(exc)}, status_code=400)
    except Exception as exc:
        return JSONResponse({"erreur": f"Proposition indisponible : {str(exc)[:300]}"}, status_code=502)
    return JSONResponse({"ok": True, "proposition": proposition})


@app.post("/api/mission")
async def creer_mission(d: DemandeMission) -> JSONResponse:
    if d.prenom.strip():
        try:
            config.mettre_a_jour_profil(prenom=d.prenom)
        except ValueError as exc:
            return JSONResponse({"erreur": str(exc)}, status_code=400)
    return await _lancer_mission(
        d.question, prenom=d.prenom, workflow_id=d.workflow_id,
        type_demande=d.type_demande, agents_selectionnees=d.agents_selectionnees,
        workflows_selectionnes=d.workflows_selectionnes,
    )


@app.post("/api/mission/{mid}/reecrire")
async def reecrire_mission(mid: int, d: DemandeReecriture) -> JSONResponse:
    """Réécrit le livrable : l'utilisateur donne ses consignes, la mission
    repart de zéro AVEC l'ancienne version en mémoire."""
    consignes = (d.consignes or "").strip()
    if not consignes and not d.workflow_id:
        return JSONResponse({"erreur": "consignes vides : dis ce que tu "
                             "veux changer dans la réécriture"},
                            status_code=400)
    question, ancien, prenom, type_demande = "", "", "", "auto"
    mission = MISSIONS.get(mid)
    if mission:
        question, ancien, prenom = mission.question, mission.article, mission.prenom
        type_demande = mission.type_demande
    else:
        for e in maitre.charger_archive():
            if e.get("id") == mid:
                question = e.get("question", "")
                ancien = e.get("article", "")
                prenom = e.get("prenom", "")
                type_demande = e.get("type_demande", "auto")
                break
    if not question:
        return JSONResponse({"erreur": "mission inconnue"}, status_code=404)
    if d.workflow_id:
        try:
            resultat_workflow = await workflows.executer_workflow(
                d.workflow_id, ancien or question, mode="reecriture",
                consignes=consignes, bus=BUS,
            )
            consignes = (
                f"{consignes or 'Améliorer le contenu selon la configuration.'}\n\nApport du workflow {resultat_workflow.get('nom', d.workflow_id)} :\n"
                f"{resultat_workflow.get('resultat', '')}"
            )
        except Exception as exc:
            return JSONResponse({"erreur": f"Workflow de réécriture refusé : {str(exc)[:300]}"}, status_code=502)
    return await _lancer_mission(question, consignes, ancien, prenom, type_demande=type_demande)


# ————— export MP4 du film —————
def _manifest_exportable(mid: int) -> list[dict]:
    mission = MISSIONS.get(mid)
    if mission and mission.manifest:
        return mission.manifest
    for e in maitre.charger_archive():
        if e.get("id") == mid:
            return e.get("manifest") or []
    return []


@app.post("/api/mission/{mid}/export")
async def exporter_film(mid: int, d: DemandeExport) -> JSONResponse:
    if d.format not in rendu.FORMATS:
        return JSONResponse({"erreur": "format inconnu (portrait ou "
                             "paysage)"}, status_code=400)
    manifest = _manifest_exportable(mid)
    if not manifest:
        return JSONResponse({"erreur": "aucune mission livrée à exporter"},
                            status_code=404)
    if not rendu.trouver_ffmpeg():
        return JSONResponse({"erreur": "ffmpeg introuvable : relance "
                             "STARSHIP.bat, il l'installe automatiquement"},
                            status_code=503)

    async def travail() -> None:
        try:
            film = await rendu.exporter(manifest, mid, d.format, BUS.publier)
            await BUS.publier({"type": "export", "mission": mid,
                               "format": d.format, "statut": "pret",
                               "film": f"/api/mission/{mid}/film"
                                       f"?format={d.format}"})
        except Exception as exc:  # noqa: BLE001 — l'échec ne crashe pas le HUD
            await BUS.publier({"type": "export", "mission": mid,
                               "format": d.format, "statut": "echec",
                               "erreur": str(exc)[:300]})

    TACHES[("export", mid, d.format)] = asyncio.create_task(travail())
    return JSONResponse({"ok": True, "format": d.format,
                         "scenes": len(manifest)})


@app.get("/api/mission/{mid}/film")
async def film(mid: int, format: str = "portrait") -> FileResponse:
    chemin = fleet.media_courant() / f"mission_{mid}" / f"film_{format}.mp4"
    if not chemin.exists():
        return JSONResponse({"erreur": "film non rendu : lance l'export "
                             "d'abord"}, status_code=404)
    return FileResponse(chemin, media_type="video/mp4",
                        filename=f"starship_{mid}_{format}.mp4")


def _etat(mission: maitre.Mission) -> dict:
    return {
        "id": mission.id, "question": mission.question,
        "prenom": mission.prenom, "type_demande": mission.type_demande,
        "portail": mission.portail,
        "statut": mission.statut, "phase": mission.phase,
        "contrat": mission.contrat, "plan": mission.plan,
        "images": mission.images, "manifest": mission.manifest,
        "sections": [
            {"n": s["n"], "titre": s["titre"], "agent": s["agent"],
             "mots": s["mots"], "score": s.get("score")}
            for s in mission.sections],
        "article": mission.article, "charts": mission.charts,
        "donnees": mission.donnees, "data_note": mission.data_note}


@app.get("/api/mission/{mid}")
async def etat_mission(mid: int) -> JSONResponse:
    mission = MISSIONS.get(mid)
    if mission:
        return JSONResponse(_etat(mission))
    for e in maitre.charger_archive():
        if e.get("id") == mid:
            return JSONResponse({**e, "phase": "", "plan": {},
                                 "sections": []})
    return JSONResponse({"erreur": "mission inconnue"}, status_code=404)


@app.on_event("shutdown")
async def arret() -> None:
    taches = list(TACHES.values())
    for mission in MISSIONS.values():
        tache = getattr(mission, "generation_task", None)
        if tache is not None:
            taches.append(tache)
    for tache in taches:
        tache.cancel()
    if taches:
        with contextlib.suppress(Exception):
            await asyncio.gather(*taches, return_exceptions=True)
    if fleet.FLOTTE.client and not fleet.FLOTTE.client.is_closed:
        with contextlib.suppress(Exception):
            await fleet.FLOTTE.client.aclose()

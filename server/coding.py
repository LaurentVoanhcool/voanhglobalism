"""Génération expérimentale de portails multi-fichiers, validés localement.

Le résultat est un dossier autonome. L'aperçu est une route privée de
l'application locale ; aucun serveur public n'est créé.
"""
from __future__ import annotations

import ast
import hashlib
import html
import json
import shutil
import subprocess
import time
from pathlib import Path, PurePosixPath

from . import fleet

EXTENSIONS = {".html", ".css", ".js", ".json", ".py", ".md", ".svg", ".txt"}
MAX_FICHIERS = 30
MAX_TAILLE = 120_000


def _dossier_racine() -> Path:
    from . import auth
    try:
        dossier = (auth.dossier_utilisateur_courant() or (Path.home() / "STARTRECK")) / "portails"
        dossier.mkdir(parents=True, exist_ok=True)
        return dossier
    except Exception:
        dossier = Path(__file__).resolve().parent.parent / "portails"
        dossier.mkdir(parents=True, exist_ok=True)
        return dossier


def _chemin_sur(racine: Path, relatif: str) -> Path:
    chemin = PurePosixPath(relatif.replace("\\", "/"))
    if chemin.is_absolute() or ".." in chemin.parts or not chemin.parts:
        raise ValueError(f"Chemin de fichier interdit : {relatif}")
    if chemin.suffix.lower() not in EXTENSIONS:
        raise ValueError(f"Extension non autorisée : {chemin.suffix}")
    destination = racine.joinpath(*chemin.parts)
    if racine.resolve() not in destination.resolve().parents:
        raise ValueError("Le fichier doit rester dans le portail.")
    return destination


def normaliser_fichiers(items) -> list[dict]:
    if not isinstance(items, list) or not items:
        raise ValueError("La génération doit contenir une liste de fichiers.")
    if len(items) > MAX_FICHIERS:
        raise ValueError(f"Maximum de {MAX_FICHIERS} fichiers par portail.")
    resultat = []
    vus = set()
    for item in items:
        if not isinstance(item, dict) or not item.get("path"):
            raise ValueError("Chaque fichier doit avoir un path et un content.")
        relatif = str(item["path"]).strip()
        _chemin_sur(_dossier_racine(), relatif)
        if relatif in vus:
            raise ValueError(f"Fichier dupliqué : {relatif}")
        vus.add(relatif)
        contenu = str(item.get("content") or "")
        if len(contenu) > MAX_TAILLE:
            raise ValueError(f"Fichier trop volumineux : {relatif}")
        resultat.append({"path": relatif, "content": contenu})
    if not any(f["path"].lower().endswith("index.html") for f in resultat):
        resultat.append({"path": "index.html", "content": _index_secours("Portail généré")})
    return resultat


def _index_secours(titre: str) -> str:
    titre = html.escape(titre)
    return f"""<!doctype html><html lang=\"fr\"><head><meta charset=\"utf-8\">
<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>{titre}</title>
<link rel=\"stylesheet\" href=\"styles.css\"></head><body><main><h1>{titre}</h1>
<p>Portail expérimental généré localement.</p></main><script src=\"app.js\"></script></body></html>"""


def _portail_secours(question: str) -> list[dict]:
    question_html = html.escape(question[:500])
    return [
        {"path": "index.html", "content": f"""<!doctype html>
<html lang=\"fr\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">
<title>Portail STAR-IA</title><link rel=\"stylesheet\" href=\"styles.css\"></head>
<body><main class=\"carte\"><p class=\"eyebrow\">MODE EXPÉRIMENTAL</p><h1>Votre portail intelligent</h1>
<p>{question_html}</p><div class=\"grille\"><section><h2>Agents</h2><p>Spécialistes générés pour cette demande.</p></section>
<section><h2>Workflows</h2><p>Analyse, vérification et synthèse automatiques.</p></section>
<section><h2>Sources</h2><p>Recherche web et contrôle qualité obligatoires.</p></section></div>
<button id=\"actualiser\">Actualiser le portail</button></main><script src=\"app.js\"></script></body></html>"""},
        {"path": "styles.css", "content": """:root{font-family:Inter,system-ui,sans-serif;color:#e8eefc;background:#07111f}
body{margin:0;min-height:100vh;display:grid;place-items:center;background:radial-gradient(circle at top,#173b63,#07111f 65%)}
.carte{max-width:900px;margin:24px;padding:36px;border:1px solid #35546f;border-radius:24px;background:#0c1b2de8;box-shadow:0 24px 80px #0008}
.eyebrow{color:#65e6c4;letter-spacing:.16em;font-size:.75rem}.grille{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin:24px 0}
section{padding:18px;border-radius:16px;background:#132a42}button{padding:12px 18px;border:0;border-radius:12px;background:#65e6c4;color:#07111f;font-weight:700;cursor:pointer}"""},
        {"path": "app.js", "content": """document.querySelector('#actualiser')?.addEventListener('click',()=>location.reload());
document.documentElement.dataset.portail='pret';"""},
        {"path": "README.md", "content": f"""# Portail expérimental

Demande : {question[:500]}

Ouvrir `index.html` via l'aperçu local STAR-IA. Les fichiers sont generés
par l'IA puis validés syntaxiquement. Aucune installation distante n'est lancée.
"""},
    ]


async def generer(question: str, contexte_agents: str = "") -> dict:
    question = (question or "").strip()
    if not question:
        raise ValueError("Décris le portail à créer.")
    fichiers = None
    avertissement = ""
    if fleet.FLOTTE.cles:
        prompt = f"""Tu es un architecte de portails web full stack. Crée un portail complet et autonome pour :
{question}

Contraintes :
- réponds UNIQUEMENT en JSON avec {{"files":[{{"path":"index.html","content":"..."}}]}} ;
- crée entre 3 et 12 fichiers, avec index.html, styles.css et app.js si c'est un frontend ;
- chemins relatifs sûrs, HTML/CSS/JavaScript/Python/JSON/Markdown/SVG uniquement ;
- interface française soignée, responsive, accessible, sans dépendance externe obligatoire ;
- ne mets aucun secret, aucune clé API et aucun appel vers un serveur public ;
- si tu ajoutes du Python, utilise uniquement la bibliothèque standard.

Apport des agents et workflows sélectionnés par l'utilisateur :
{contexte_agents[:6000] if contexte_agents else "(aucun apport supplémentaire)"}
"""
        try:
            brut = await fleet.FLOTTE.call([{"role": "user", "content": prompt}], 7000, 0.35,
                                           segments=1, type_tache="code")
            data = fleet.extraire_json(brut)
            if isinstance(data, dict):
                fichiers = normaliser_fichiers(data.get("files"))
        except Exception as exc:
            avertissement = f"Generation IA indisponible, portail de secours utilisé : {str(exc)[:180]}"
    if fichiers is None:
        fichiers = normaliser_fichiers(_portail_secours(question))
        if not avertissement:
            avertissement = "Portail de secours créé localement."
    identifiant = "portail_" + hashlib.sha1(f"{question}{time.time()}".encode()).hexdigest()[:10]
    racine = _dossier_racine() / identifiant
    racine.mkdir(parents=True, exist_ok=False)
    for fichier in fichiers:
        destination = _chemin_sur(racine, fichier["path"])
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(fichier["content"], encoding="utf-8")
    controls = controler_portail(racine)
    return {
        "id": identifiant, "files": [f["path"] for f in fichiers],
        "checks": controls, "preview": f"/portails/{identifiant}/index.html",
        "avertissement": avertissement,
    }


def controler_portail(racine: Path) -> list[dict]:
    controles = []
    node = shutil.which("node")
    for fichier in sorted(racine.rglob("*")):
        if not fichier.is_file():
            continue
        relatif = fichier.relative_to(racine).as_posix()
        suffixe = fichier.suffix.lower()
        try:
            if suffixe == ".py":
                ast.parse(fichier.read_text(encoding="utf-8"), filename=relatif)
            elif suffixe == ".json":
                json.loads(fichier.read_text(encoding="utf-8"))
            elif suffixe == ".js" and node:
                subprocess.run([node, "--check", str(fichier)], check=True,
                               capture_output=True, timeout=15)
            elif suffixe == ".html" and "<html" not in fichier.read_text(encoding="utf-8").lower():
                raise ValueError("Structure HTML incomplète")
            controles.append({"path": relatif, "ok": True, "message": "validation locale"})
        except Exception as exc:
            controles.append({"path": relatif, "ok": False, "message": str(exc)[:240]})
    return controles

"""Profil local et mémoire éditoriale algérienne du DZ-STAR-IA."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

DOSSIER = Path.home() / "STARTRECK"
FICHIER = DOSSIER / "memoire_algerienne.json"

VALEURS = [
    "paix",
    "humanisme",
    "liberté",
    "dignité",
    "antiracisme",
    "anticolonialisme",
    "contre_l_islamophobie",
    "solidarité",
    "savoir",
    "culture_algerienne",
]


def date_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def nettoyer_prenom(prenom: str) -> str:
    nettoye = re.sub(r"[\x00-\x1f\x7f]", "", prenom or "")
    nettoye = re.sub(r"\s+", " ", nettoye).strip()
    if len(nettoye) > 40:
        nettoye = nettoye[:40].rstrip()
    if nettoye and not re.fullmatch(r"[A-Za-zÀ-ÖØ-öø-ÿ' -]+", nettoye):
        raise ValueError("Le prénom doit contenir uniquement des lettres, espaces, apostrophes ou tirets.")
    return nettoye


def valeur_defaut() -> dict:
    return {
        "prenom": "",
        "valeurs": VALEURS.copy(),
        "observations": [],
        "mis_a_jour": date_utc(),
    }


def charger() -> dict:
    try:
        data = json.loads(FICHIER.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return valeur_defaut()
        base = valeur_defaut()
        base.update({k: v for k, v in data.items() if k in base})
        if not isinstance(base["observations"], list):
            base["observations"] = []
        if not isinstance(base["valeurs"], list) or not base["valeurs"]:
            base["valeurs"] = VALEURS.copy()
        return base
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return valeur_defaut()


def sauver(data: dict) -> dict:
    data["mis_a_jour"] = date_utc()
    DOSSIER.mkdir(parents=True, exist_ok=True)
    FICHIER.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data


def enregistrer_prenom(prenom: str) -> dict:
    data = charger()
    data["prenom"] = nettoyer_prenom(prenom)
    return sauver(data)


def ajouter_observation(observation: str, source: str = "utilisateur") -> dict:
    texte = re.sub(r"\s+", " ", observation or "").strip()
    if not texte:
        raise ValueError("L’observation ne peut pas être vide.")
    data = charger()
    data["observations"].append({
        "texte": texte[:1200],
        "source": source[:40],
        "date": date_utc(),
    })
    data["observations"] = data["observations"][-200:]
    return sauver(data)


def contexte(prenom: str | None = None) -> str:
    data = charger()
    nom_session = data.get("prenom", "") if prenom is None else prenom
    observations = "\n".join(
        f"- {item.get('texte', '')} ({item.get('source', 'utilisateur')})"
        for item in data["observations"][-30:]
    ) or "- Aucune observation enregistrée pour le moment."
    return (
        f"Prénom de l'utilisateur : {nom_session or 'non communiqué'}.\n"
        f"Valeurs à faire vivre avec nuance : {', '.join(data.get('valeurs', VALEURS))}.\n"
        f"Mémoire enrichie avec l'utilisateur :\n{observations}"
    )

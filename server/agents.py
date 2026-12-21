"""Prompts éditoriaux du STAR-IA — générés dynamiquement depuis la configuration."""
from __future__ import annotations

from . import config


def _fmt(template: str, **kwargs) -> str:
    """Formate un template de prompt avec les variables de configuration."""
    data = config.charger()
    vars_defaut = {
        "prenom": kwargs.get("prenom") or data.get("prenom") or "ami",
        "pays": data.get("pays_nom", "Algérie"),
        "adjectif": data.get("pays_adjectif", "algérien"),
        "adjectif_cap": data.get("pays_adjectif_cap", "Algerian"),
        "adjectives": data.get("pays_adjectif", "algériens"),
        "gentille": data.get("pays_gentille", "algérienne"),
        "langue": data.get("langue", "fr"),
        "but_llm": data.get("but_llm", "produire des articles"),
    }
    vars_defaut.update(kwargs)
    try:
        return template.format(**vars_defaut)
    except KeyError:
        return template


def get_charte() -> str:
    return config.get_charte()


def get_maitre(question: str, contrat: str, prenom: str = "", memoire: str = "") -> str:
    template = config.get_prompt("maitre")
    return _fmt(template, question=question, contrat=contrat,
                prenom=prenom, memoire=memoire,
                charte=get_charte())


def get_expert(nom: str, domaine: str, angle: str, question: str, prenom: str = "",
               contrat: str = "", docs: str = "", resume: str = "",
               memoire: str = "", memoire_contexte: str = "",
               n: int = 1, titre: str = "", angle_section: str = "",
               min_mots: int = 350) -> str:
    template = config.get_prompt("expert")
    return _fmt(template, nom=nom, domaine=domaine, angle=angle,
                question=question, prenom=prenom, contrat=contrat,
                docs=docs, resume=resume, memoire=memoire,
                memoire_contexte=memoire_contexte, n=n, titre=titre,
                angle_section=angle_section, min_mots=min_mots,
                charte=get_charte())


def get_critique(titre: str, texte: str, contrat: str = "") -> str:
    template = config.get_prompt("critique")
    return _fmt(template, titre=titre, texte=texte, contrat=contrat,
                charte=get_charte())


def get_editeur(question: str, contrat: str = "", sections: str = "") -> str:
    template = config.get_prompt("editeur")
    return _fmt(template, question=question, contrat=contrat,
                sections=sections, charte=get_charte())


def get_reecriture(domaine: str, titre: str, note: str, texte: str,
                   contrat: str = "", min_mots: int = 350) -> str:
    template = config.get_prompt("reecriture")
    return _fmt(template, domaine=domaine, titre=titre, note=note,
                texte=texte, contrat=contrat, min_mots=min_mots,
                charte=get_charte())


def get_memoire(consignes: str, ancien: str) -> str:
    return (
        f"MÉMOIRE DE LA MISSION PRÉCÉDENTE — l'utilisateur a demandé une réécriture.\n"
        f"Ses consignes : {consignes}\n"
        f"Ancienne version (extraits) :\n{ancien}\n"
        f"Garde ce qui était bon, applique exactement ses consignes et corrige les faiblesses sans inventer de sources."
    )


def get_analyse_saisie(prenom: str, brouillon: str, memoire: str = "") -> str:
    template = config.get_prompt("analyse_saisie")
    return _fmt(template, prenom=prenom, brouillon=brouillon, memoire=memoire)


def get_emission(question: str, prenom: str, article: str,
                 documents: str, memoire: str = "") -> str:
    template = config.get_prompt("emission")
    return _fmt(template, question=question, prenom=prenom,
                article=article, documents=documents, memoire=memoire,
                charte=get_charte())


def get_donnees(question: str, documents: str) -> str:
    template = config.get_prompt("donnees")
    return _fmt(template, question=question, documents=documents)


def get_classement(entries: str) -> str:
    template = config.get_prompt("classement")
    return _fmt(template, entries=entries)


def get_plan_secours() -> list[tuple[str, str]]:
    return config.get_plan_secours()

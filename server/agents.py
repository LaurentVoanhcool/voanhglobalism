"""Construction des prompts à partir de la configuration libre du STAR-IA."""
from __future__ import annotations

from . import config


def formater_prompt(template: str, **kwargs) -> str:
    return config.formater(template, **kwargs)


def _fmt(template: str, **kwargs) -> str:
    return formater_prompt(template, **kwargs)


def get_charte() -> str:
    return config.get_charte()


def get_maitre(question: str, contrat: str, prenom: str = "", memoire: str = "") -> str:
    return _fmt(config.get_prompt("maitre"), question=question, contrat=contrat,
                prenom=prenom, memoire=memoire, charte=get_charte())


def get_expert(nom: str, domaine: str, angle: str, question: str, prenom: str = "",
               contrat: str = "", docs: str = "", resume: str = "",
               memoire: str = "", memoire_contexte: str = "",
               n: int = 1, titre: str = "", angle_section: str = "",
               min_mots: int = 350) -> str:
    return _fmt(config.get_prompt("expert"), nom=nom, domaine=domaine, angle=angle,
                question=question, prenom=prenom, contrat=contrat,
                docs=docs, resume=resume, memoire=memoire,
                memoire_contexte=memoire_contexte, n=n, titre=titre,
                angle_section=angle_section, min_mots=min_mots, charte=get_charte())


def get_critique(titre: str, texte: str, contrat: str = "") -> str:
    return _fmt(config.get_prompt("critique"), titre=titre, texte=texte,
                contrat=contrat, charte=get_charte())


def get_editeur(question: str, contrat: str = "", sections: str = "") -> str:
    return _fmt(config.get_prompt("editeur"), question=question, contrat=contrat,
                sections=sections, charte=get_charte())


def get_reecriture(domaine: str, titre: str, note: str, texte: str,
                   contrat: str = "", min_mots: int = 350) -> str:
    return _fmt(config.get_prompt("reecriture"), domaine=domaine, titre=titre,
                note=note, texte=texte, contrat=contrat, min_mots=min_mots,
                charte=get_charte())


def get_memoire(consignes: str, ancien: str) -> str:
    return (
        f"MÉMOIRE DE LA MISSION PRÉCÉDENTE — l'utilisateur a demandé une réécriture.\n"
        f"Ses consignes : {consignes}\n"
        f"Ancienne version (extraits) :\n{ancien}\n"
        f"Garde ce qui était bon, applique exactement ses consignes et corrige les faiblesses sans inventer de sources."
    )


def get_analyse_saisie(prenom: str, brouillon: str, memoire: str = "") -> str:
    return _fmt(config.get_prompt("analyse_saisie"), prenom=prenom,
                brouillon=brouillon, memoire=memoire)


def get_emission(question: str, prenom: str, article: str,
                 documents: str, memoire: str = "") -> str:
    return _fmt(config.get_prompt("emission"), question=question, prenom=prenom,
                article=article, documents=documents, memoire=memoire,
                charte=get_charte())


def get_donnees(question: str, documents: str) -> str:
    return _fmt(config.get_prompt("donnees"), question=question, documents=documents)


def get_classement(entries: str) -> str:
    return _fmt(config.get_prompt("classement"), entries=entries)


def get_plan_secours() -> list[tuple[str, str]]:
    return config.get_plan_secours()

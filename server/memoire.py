"""Profil local et mémoire du STAR-IA — délègue à config.py."""
from __future__ import annotations

from . import config

# Réexports pour compatibilité avec le code existant
DOSSIER = config.DOSSIER
FICHIER = config.FICHIER
VALEURS = config.VALEURS_DEFAUT

nettoyer_prenom = config.nettoyer_texte
charger = config.charger
sauver = config.sauver
enregistrer_prenom = lambda p: config.mettre_a_jour_profil(prenom=p)
ajouter_observation = config.ajouter_observation
contexte = config.contexte_prompt
valeur_defaut = config.valeur_defaut

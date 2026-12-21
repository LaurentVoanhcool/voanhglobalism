import tempfile
import unittest
from pathlib import Path

from server import config, maitre


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ancien_dossier = config.DOSSIER
        self.ancien_fichier = config.FICHIER
        config.DOSSIER = Path(self.temp.name) / "STARTRECK"
        config.FICHIER = config.DOSSIER / "configuration.json"

    def tearDown(self):
        config.DOSSIER = self.ancien_dossier
        config.FICHIER = self.ancien_fichier
        self.temp.cleanup()

    def test_config_defaut_est_libre(self):
        cfg = config.charger()
        self.assertEqual(cfg["pays_cle"], "personnalise")
        self.assertFalse(cfg["config_complete"])
        self.assertEqual(cfg["prenom"], "")
        self.assertTrue(cfg["agents"])
        self.assertTrue(cfg["workflows"])

    def test_questionnaire_libre_configure_tout_le_systeme(self):
        config.appliquer_questionnaire({
            "prenom": "Amine", "nom_assistant": "Mon assistant",
            "contexte": "Japon et startups", "but_llm": "écrire des tutoriels",
            "public_cible": "débutants", "domaine": "programmation",
            "ton": "pédagogique", "format_prefere": "tutoriel",
            "valeurs": "rigueur, curiosité", "agents_souhaites": "Codeur, Traducteur",
            "workflows_souhaites": "Pipeline technique",
        })
        cfg = config.charger()
        self.assertEqual(cfg["contexte"], "Japon et startups")
        self.assertEqual(cfg["format_prefere"], "tutoriel")
        self.assertEqual(cfg["valeurs"], ["rigueur", "curiosité"])
        self.assertIn("Codeur", [agent["nom"] for agent in cfg["agents"]])
        self.assertIn("Pipeline technique", [workflow["nom"] for workflow in cfg["workflows"]])
        self.assertTrue(cfg["config_complete"])
        self.assertTrue(cfg["questionnaire_complete"])

    def test_ancien_preset_reste_compatible(self):
        config.mettre_a_jour_profil(prenom="Amine", pays_cle="france", but_llm="blog")
        cfg = config.charger()
        self.assertEqual(cfg["pays_cle"], "france")
        self.assertEqual(cfg["pays_nom"], "France")

    def test_phrases_personnalisees(self):
        config.mettre_a_jour_phrase("bouton_article", "CRÉER MON CONTENU")
        self.assertEqual(config.charger()["phrases"]["bouton_article"], "CRÉER MON CONTENU")

    def test_prompts_personnalises(self):
        config.mettre_a_jour_prompt("charte", "Ma charte personnalisée")
        self.assertEqual(config.charger()["prompts"]["charte"], "Ma charte personnalisée")

    def test_contexte_prompt_contient_les_reponses_libres(self):
        config.appliquer_questionnaire({
            "prenom": "Test", "contexte": "Mon univers", "domaine": "audiovisuel",
            "but_llm": "produire des vidéos", "public_cible": "jeunes",
        })
        ctx = config.contexte_prompt()
        self.assertIn("Test", ctx)
        self.assertIn("Mon univers", ctx)
        self.assertIn("audiovisuel", ctx)
        self.assertIn("vidéos", ctx)


class MissionConfigTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ancien_dossier = config.DOSSIER
        self.ancien_fichier = config.FICHIER
        config.DOSSIER = Path(self.temp.name) / "STARTRECK"
        config.FICHIER = config.DOSSIER / "configuration.json"

    def tearDown(self):
        config.DOSSIER = self.ancien_dossier
        config.FICHIER = self.ancien_fichier
        self.temp.cleanup()

    def test_mission_utilise_config(self):
        config.mettre_a_jour_profil(prenom="Amine", but_llm="blog", contexte="France")
        mission = maitre.Mission(1, "Test question", prenom="Amine")
        self.assertEqual(mission.prenom, "Amine")
        self.assertIn("France", mission.memoire_contexte)
        self.assertEqual(mission.contrat["type"], "article structuré")


if __name__ == "__main__":
    unittest.main()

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

    def test_config_defaut(self):
        cfg = config.charger()
        self.assertEqual(cfg["pays_cle"], "algerie")
        self.assertFalse(cfg["config_complete"])
        self.assertEqual(cfg["prenom"], "")

    def test_mettre_a_jour_profil(self):
        config.mettre_a_jour_profil(prenom="Amine", pays_cle="france", but_llm="blog")
        cfg = config.charger()
        self.assertEqual(cfg["prenom"], "Amine")
        self.assertEqual(cfg["pays_cle"], "france")
        self.assertEqual(cfg["pays_nom"], "France")
        self.assertTrue(cfg["config_complete"])

    def test_phrases_personnalisees(self):
        config.mettre_a_jour_phrase("bouton_article", "CRÉER MON CONTENU")
        cfg = config.charger()
        self.assertEqual(cfg["phrases"]["bouton_article"], "CRÉER MON CONTENU")

    def test_prompts_personnalises(self):
        config.mettre_a_jour_prompt("charte", "Ma charte personnalisée")
        cfg = config.charger()
        self.assertEqual(cfg["prompts"]["charte"], "Ma charte personnalisée")

    def test_contexte_prompt(self):
        config.mettre_a_jour_profil(prenom="Test", pays_cle="algerie", but_llm="articles")
        ctx = config.contexte_prompt()
        self.assertIn("Test", ctx)
        self.assertIn("Algérie", ctx)
        self.assertIn("articles", ctx)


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
        config.mettre_a_jour_profil(prenom="Amine", pays_cle="france", but_llm="blog")
        mission = maitre.Mission(1, "Test question", prenom="Amine")
        self.assertEqual(mission.prenom, "Amine")
        self.assertIn("France", mission.memoire_contexte)


if __name__ == "__main__":
    unittest.main()

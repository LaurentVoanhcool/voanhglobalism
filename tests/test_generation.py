import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from server import config, fleet, generation


class GenerationTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ancien_dossier = config.DOSSIER
        self.ancien_fichier = config.FICHIER
        self.anciennes_cles = fleet.FLOTTE.cles
        config.DOSSIER = Path(self.temp.name) / "STARTRECK"
        config.FICHIER = config.DOSSIER / "configuration.json"
        fleet.FLOTTE.cles = [object()]

    def tearDown(self):
        config.DOSSIER = self.ancien_dossier
        config.FICHIER = self.ancien_fichier
        fleet.FLOTTE.cles = self.anciennes_cles
        self.temp.cleanup()

    def test_generation_configuration_au_questionnaire(self):
        reponse = """{
          "charte": "Charte technique",
          "agents": [{"id": "codeur", "nom": "Codeur", "role": "développement", "mission": "Aider au code"}],
          "workflows": [{"nom": "Pipeline code", "mode": "sequential", "etapes": [{"agent": "codeur"}]}]
        }"""

        async def faux_appel(messages, max_tokens=1000, temperature=0.4):
            return reponse

        with patch.object(fleet.FLOTTE, "call", new=faux_appel):
            resultat = asyncio.run(generation.generer_configuration({"but_llm": "coder"}))
        self.assertEqual(resultat["agents"][0]["nom"], "Codeur")
        self.assertEqual(config.charger()["agents"][0]["id"], "codeur")
        self.assertEqual(config.charger()["workflows"][0]["etapes"][0]["agent"], "codeur")

    def test_generation_dedicated_a_une_question(self):
        reponse = """{
          "explication": "spécialisation utile",
          "agents": [{"id": "expert-ia", "nom": "Expert IA", "role": "IA", "mission": "Analyser l'IA"}],
          "workflow": {"nom": "Workflow IA", "mode": "sequential", "etapes": [{"agent": "expert-ia"}]}
        }"""

        async def faux_appel(messages, max_tokens=1000, temperature=0.4):
            return reponse

        with patch.object(fleet.FLOTTE, "call", new=faux_appel):
            resultat = asyncio.run(generation.generer_pour_question("Expliquer l'IA"))
        self.assertTrue(resultat["workflow"]["id"].startswith("question_"))
        self.assertEqual(resultat["workflow"]["etapes"][0]["agent"], "expert-ia")
        self.assertTrue(resultat["recherche_web"])
        self.assertTrue(resultat["verification_qualite"])


if __name__ == "__main__":
    unittest.main()

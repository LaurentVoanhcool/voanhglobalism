import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from server import config, fleet, workflows


class WorkflowsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ancien_dossier = config.DOSSIER
        self.ancien_fichier = config.FICHIER
        config.DOSSIER = Path(self.temp.name) / "STARTRECK"
        config.FICHIER = config.DOSSIER / "configuration.json"
        config.appliquer_questionnaire({"prenom": "Test", "but_llm": "tester"})

    def tearDown(self):
        config.DOSSIER = self.ancien_dossier
        config.FICHIER = self.ancien_fichier
        self.temp.cleanup()

    def test_catalogues_sont_disponibles(self):
        self.assertGreaterEqual(len(workflows.liste_agents()), 4)
        self.assertIsNotNone(workflows.trouver_workflow("optimiser_question"))

    def test_workflow_sequentiel_transmet_les_resultats(self):
        appels = []

        async def faux_appel(messages, max_tokens=1000, temperature=0.5):
            appels.append(messages[0]["content"])
            return f"réponse {len(appels)}"

        with patch.object(fleet.FLOTTE, "call", new=faux_appel):
            resultat = asyncio.run(workflows.executer_workflow(
                "optimiser_question", "ma question", mode="question",
            ))
        self.assertEqual(len(resultat["steps"]), 3)
        self.assertEqual(resultat["resultat"], "réponse 3")
        self.assertIn("réponse 1", appels[2])
        self.assertIn("réponse 2", appels[2])

    def test_workflow_parallel_regroupe_les_reponses(self):
        async def faux_appel(messages, max_tokens=1000, temperature=0.5):
            return "analyse croisée"

        with patch.object(fleet.FLOTTE, "call", new=faux_appel):
            resultat = asyncio.run(workflows.executer_workflow(
                "controle_qualite", "mon article", mode="reecriture",
            ))
        self.assertEqual(len(resultat["steps"]), 2)
        self.assertIn("analyse croisée", resultat["resultat"])

    def test_workflow_temporaire_utilise_ses_propres_agents(self):
        agent = {
            "id": "expert-temp", "nom": "Expert temp", "role": "spécialiste",
            "mission": "Apporter une expertise", "prompt": config.PROMPTS_DEFAUT["agent"], "actif": True,
        }
        workflow = {
            "id": "temp", "nom": "Workflow temp", "mode": "sequential",
            "etapes": [{"agent": "expert-temp"}],
        }

        async def faux_appel(messages, max_tokens=1000, temperature=0.5):
            return "apport spécial"

        with patch.object(fleet.FLOTTE, "call", new=faux_appel):
            resultat = asyncio.run(workflows.executer_workflow(
                "temp", "question", agents_supplementaires=[agent],
                workflow_supplementaire=workflow,
            ))
        self.assertEqual(resultat["resultat"], "apport spécial")
        self.assertEqual(resultat["steps"][0]["agent"], "Expert temp")

    def test_workflow_inconnu_est_refuse(self):
        with self.assertRaises(ValueError):
            asyncio.run(workflows.executer_workflow("inconnu", "texte"))


if __name__ == "__main__":
    unittest.main()

import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from server import animation, coding, config, fleet, workflows


class EvolutionsTest(unittest.TestCase):
    def test_parser_cles_conserve_les_reglages_etendus(self):
        simples = fleet.parser_cles("sk-abcdefghijk")
        etendus = fleet.parser_cles("principal|60|4|sk-abcdefghijk")
        self.assertEqual(len(simples), 1)
        self.assertIsInstance(simples[0], tuple)
        self.assertEqual(etendus[0]["parallel"], 4)
        self.assertEqual(etendus[0]["rpm"], 60)

    def test_dag_execute_les_branches_et_refuse_un_agent_inconnu(self):
        agents = [
            {"id": "a", "nom": "A", "role": "test", "mission": "test", "actif": True},
            {"id": "b", "nom": "B", "role": "test", "mission": "test", "actif": True},
            {"id": "c", "nom": "C", "role": "test", "mission": "test", "actif": True},
            {"id": "d", "nom": "D", "role": "test", "mission": "test", "actif": True},
        ]
        workflow = {
            "id": "dag-test", "nom": "DAG test", "mode": "dag",
            "etapes": [
                {"id": "a", "agent": "a"},
                {"id": "b", "agent": "b", "depends_on": ["a"]},
                {"id": "c", "agent": "c", "depends_on": ["a"]},
                {"id": "d", "agent": "d", "depends_on": ["b", "c"]},
            ],
        }

        async def faux_appel(messages, max_tokens=1000, temperature=0.5, **kwargs):
            return "résultat " + messages[0]["content"].split("Mode d'utilisation")[0][-20:]

        with patch.object(fleet.FLOTTE, "call", new=faux_appel):
            resultat = asyncio.run(workflows.executer_workflow(
                "dag-test", "question", agents_supplementaires=agents,
                workflow_supplementaire=workflow,
            ))
        self.assertEqual(len(resultat["steps"]), 4)
        self.assertEqual(resultat["steps"][-1]["id"], "d")
        workflow["etapes"][1]["agent"] = "inconnu"
        with self.assertRaises(ValueError):
            asyncio.run(workflows.executer_workflow(
                "dag-test", "question", agents_supplementaires=agents,
                workflow_supplementaire=workflow,
            ))

    def test_portail_secours_est_multifichier_et_valide(self):
        with tempfile.TemporaryDirectory() as temp:
            racine = Path(temp)
            with patch.object(coding, "_dossier_racine", return_value=racine), \
                    patch.object(fleet.FLOTTE, "cles", []):
                resultat = asyncio.run(coding.generer("Créer un portail de documentation"))
            self.assertIn("index.html", resultat["files"])
            self.assertIn("styles.css", resultat["files"])
            self.assertTrue(all(c["ok"] for c in resultat["checks"]))
            self.assertTrue(resultat["preview"].startswith("/portails/"))
            with self.assertRaises(ValueError):
                coding.normaliser_fichiers([{"path": "../secret.txt", "content": "x"}])

    def test_validation_conserve_les_dependances_dag(self):
        workflows_valides = config.valider_workflows([{
            "nom": "DAG", "mode": "dag",
            "etapes": [
                {"id": "premiere", "agent": "analyste"},
                {"id": "seconde", "agent": "redacteur", "depends_on": ["premiere"]},
            ],
        }])
        self.assertEqual(workflows_valides[0]["mode"], "dag")
        self.assertEqual(workflows_valides[0]["etapes"][1]["depends_on"], ["premiere"])

    def test_extraction_json_accepte_les_accolades_du_code(self):
        data = fleet.extraire_json('{"files":[{"path":"app.js","content":"if (x) { y(); }"}]}')
        self.assertEqual(data["files"][0]["path"], "app.js")

    def test_scene_svg_est_animee_et_contient_les_metadonnees(self):
        svg = animation.scene_svg({
            "titre": "Sources", "emoji": "🔎", "texte": "Une explication claire.",
            "sources": ["https://example.com/feed.xml"],
        }, 640, 360)
        self.assertIn("<svg", svg)
        self.assertIn("<animate", svg)
        self.assertIn("Sources", svg)
        self.assertIn("🔎", svg)


if __name__ == "__main__":
    unittest.main()

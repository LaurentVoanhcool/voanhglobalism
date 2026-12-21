import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from server import auth, config, fleet, generation, maitre, medias, main


class Pren3Test(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.racine = Path(self.temp.name) / "STARTRECK"
        self.sauvegardes = {
            "auth_racine": auth.RACINE, "auth_db": auth.DB_PATH,
            "config_dossier": config.DOSSIER, "config_fichier": config.FICHIER,
            "medias_db": medias.DB_PATH, "medias_legacy": medias.LEGACY_DB_PATH,
        }
        auth.RACINE = self.racine
        auth.DB_PATH = self.racine / "utilisateurs.db"
        config.DOSSIER = self.racine
        config.FICHIER = self.racine / "configuration.json"
        medias.DB_PATH = self.racine / "medias_universel.db"
        medias.LEGACY_DB_PATH = self.racine / "medias.db"

    def tearDown(self):
        auth.RACINE = self.sauvegardes["auth_racine"]
        auth.DB_PATH = self.sauvegardes["auth_db"]
        config.DOSSIER = self.sauvegardes["config_dossier"]
        config.FICHIER = self.sauvegardes["config_fichier"]
        medias.DB_PATH = self.sauvegardes["medias_db"]
        medias.LEGACY_DB_PATH = self.sauvegardes["medias_legacy"]
        self.temp.cleanup()

    def test_pin_hache_session_et_espace_prive(self):
        with self.assertRaises(ValueError):
            auth.inscrire("Alice", "12")
        utilisateur = auth.inscrire("Alice", "1234")
        self.assertNotIn(b"1234", auth.DB_PATH.read_bytes())
        _, token = auth.connecter("Alice", "1234")
        self.assertEqual(auth.session_de_token(token)["pseudo"], "Alice")
        with self.assertRaises(ValueError):
            auth.connecter("Alice", "9999")
        with auth.contexte_utilisateur(utilisateur):
            config.appliquer_questionnaire({"prenom": "Alice", "but_llm": "coder"})
            self.assertEqual(config.charger()["prenom"], "Alice")
            self.assertTrue((auth.dossier_utilisateur_courant() / "configuration.json").exists())
        autre = auth.inscrire("Bob", "0000")
        with auth.contexte_utilisateur(autre):
            self.assertEqual(config.charger()["prenom"], "")

    def test_demande_code_et_article_explicite(self):
        code = maitre.Mission(1, "Écris un script Python")
        self.assertEqual(code.contrat["kind"], "code")
        article = maitre.Mission(2, "Écris un script Python", type_demande="article")
        self.assertEqual(article.contrat["kind"], "document")

    def test_proposition_article_vient_de_la_base_sans_appel_ia(self):
        config.appliquer_questionnaire({"prenom": "Alice", "but_llm": "écrire"})

        async def ne_pas_appeler(*args, **kwargs):
            raise AssertionError("La proposition article ne doit pas généra d'agent")

        with patch.object(generation, "generer_pour_question", new=ne_pas_appeler):
            proposition = asyncio.run(generation.proposer_agents_workflows("Explique la photosynthèse", "article"))
        self.assertEqual(proposition["source"], "bdd")
        self.assertTrue(proposition["agents"])
        self.assertTrue(proposition["workflows"])

    def test_proposition_code_peut_creer_un_specialiste(self):
        config.appliquer_questionnaire({"prenom": "Alice", "but_llm": "coder"})

        async def generation_factice(question, type_demande="auto"):
            return {
                "explication": "spécialiste code",
                "agents": [{"id": "codeur-question", "nom": "Codeur", "role": "développement", "mission": "Produire du code"}],
                "workflow": {"id": "question_code", "nom": "Workflow code", "mode": "sequential",
                             "etapes": [{"agent": "codeur-question"}]},
            }

        with patch.object(generation, "generer_pour_question", new=generation_factice):
            proposition = asyncio.run(generation.proposer_agents_workflows("Crée une application Python", "code"))
        self.assertEqual(proposition["source"], "ia")
        self.assertIn("codeur-question", [a["id"] for a in proposition["agents"]])
        self.assertEqual(proposition["workflows"][-1]["etapes"][0]["agent"], "codeur-question")

    def test_tache_code_utilise_la_selection_puis_produit_le_portail(self):
        mission = maitre.Mission(99, "Crée une application Python", type_demande="code")
        mission.generation_question = {"agents": [], "workflows": []}

        async def selection_factice(_mission):
            return "apport des agents"

        async def portail_factice(question, contexte_agents=""):
            self.assertIn("apport des agents", contexte_agents)
            return {"id": "portail_test", "files": ["index.html"], "checks": [],
                    "preview": "/portails/portail_test/index.html", "avertissement": ""}

        async def publier(_ev):
            return None

        async def recherche_factice(_mission):
            return None

        with patch.object(main, "_executer_selection_code", new=selection_factice), \
                patch.object(main.MAITRE, "rechercher", new=recherche_factice), \
                patch.object(main.coding, "generer", new=portail_factice), \
                patch.object(main.maitre, "archiver", new=lambda _mission: None), \
                patch.object(main.BUS, "publier", new=publier):
            asyncio.run(main._lancer_code(mission))
        self.assertEqual(mission.statut, "livrée")
        self.assertEqual(mission.portail["id"], "portail_test")

    def test_api_exige_session_et_ne_reprend_pas_le_profil_legacy(self):
        config.mettre_a_jour_profil(prenom="Ancien", but_llm="ancien usage")

        def charger_vide():
            utilisateur = auth.utilisateur_courant()
            fleet.FLOTTE.utilisateur_id = utilisateur["id"] if utilisateur else None
            fleet.FLOTTE.cles = []
            return 0

        main._PREPARES.clear()
        with patch.object(fleet.FLOTTE, "charger", new=charger_vide), \
                patch.object(fleet.FLOTTE, "cles", []), \
                patch.object(fleet.FLOTTE, "utilisateur_id", None):
            client = TestClient(main.app)
            self.assertEqual(client.get("/api/config").status_code, 401)
            response = client.post("/api/auth/inscrire", json={"pseudo": "Alice", "pin": "1234"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(client.get("/api/config").json()["prenom"], "")
            response = client.post("/api/config/questionnaire", json={
                "reponses": {"prenom": "Alice", "but_llm": "coder"}, "generer": False,
            })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(client.get("/api/config").json()["prenom"], "Alice")
            client.post("/api/auth/deconnexion")
            self.assertEqual(client.get("/api/config").status_code, 401)
        main._PREPARES.clear()


if __name__ == "__main__":
    unittest.main()

import tempfile
import unittest
from pathlib import Path

from server import maitre, memoire


class MemoireSessionTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ancien_dossier = memoire.DOSSIER
        self.ancien_fichier = memoire.FICHIER
        memoire.DOSSIER = Path(self.temp.name) / "STARTRECK"
        memoire.FICHIER = memoire.DOSSIER / "memoire_algerienne.json"

    def tearDown(self):
        memoire.DOSSIER = self.ancien_dossier
        memoire.FICHIER = self.ancien_fichier
        self.temp.cleanup()

    def test_ancien_prenom_non_reutilise_sans_nouvelle_validation(self):
        memoire.enregistrer_prenom("Ancien")
        mission = maitre.Mission(1, "Paix en Algérie", prenom="")
        self.assertEqual(mission.prenom, "")
        self.assertNotIn("Ancien", mission.memoire_algerienne)
        self.assertIn("non communiqué", mission.memoire_algerienne)

    def test_nouveau_prenom_est_utilise_apres_validation(self):
        memoire.enregistrer_prenom("Ancien")
        mission = maitre.Mission(2, "Paix en Algérie", prenom="Nouveau")
        self.assertEqual(mission.prenom, "Nouveau")
        self.assertIn("Nouveau", mission.memoire_algerienne)
        self.assertNotIn("Ancien", mission.memoire_algerienne)

    def test_contexte_par_defaut_conserve_le_profil_pour_les_relances(self):
        memoire.enregistrer_prenom("Ancien")
        self.assertIn("Ancien", memoire.contexte())
        self.assertNotIn("Ancien", memoire.contexte(""))


if __name__ == "__main__":
    unittest.main()

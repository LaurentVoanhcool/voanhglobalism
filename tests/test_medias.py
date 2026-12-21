import tempfile
import unittest
from pathlib import Path

from server import leecher, maitre, medias


class MediasTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.ancien_dossier = medias.DOSSIER
        self.ancien_db = medias.DB_PATH
        medias.DOSSIER = Path(self.temp.name) / "STARTRECK"
        medias.DB_PATH = medias.DOSSIER / "medias.db"
        medias.initialiser()

    def tearDown(self):
        medias.DOSSIER = self.ancien_dossier
        medias.DB_PATH = self.ancien_db
        self.temp.cleanup()

    def test_moteurs_publics_sans_cle(self):
        attendus = {"duckduckgo", "wikipedia_fr", "wikipedia_en", "gnews", "openalex", "archive"}
        self.assertTrue(attendus.issubset(leecher.MOTEURS))
        self.assertNotIn("Authorization", Path(leecher.__file__).read_text(encoding="utf-8"))

    def test_parser_rss_et_atom(self):
        rss = """<rss version='2.0'><channel><item><title>Paix</title><link>https://example.org/paix</link><description><![CDATA[<p>Texte <b>utile</b></p>]]></description></item></channel></rss>""".encode()
        items = medias.parser_flux(rss)
        self.assertEqual(items[0]["titre"], "Paix")
        self.assertEqual(items[0]["texte"], "Texte utile")
        atom = """<feed xmlns='http://www.w3.org/2005/Atom'><entry><title>Culture</title><link href='https://example.org/culture'/><summary>Article</summary></entry></feed>""".encode()
        self.assertEqual(medias.parser_flux(atom)[0]["url"], "https://example.org/culture")

    def test_base_notée_et_classification(self):
        self.assertEqual(len(medias.liste_medias()), 19)
        doc = {
            "url": "https://example.org/article", "titre": "Article",
            "media_id": "tsa_algerie", "media": "TSA", "pays": "Algérie",
            "texte": "Contenu public", "date": "", "fiabilite": 4, "score_source": 90,
        }
        medias._enregistrer_connaissance(doc, "sujet test")
        self.assertEqual(medias.mettre_a_jour_classes([
            {"url": doc["url"], "categorie": "Histoire algérienne", "tags": ["paix"]}
        ]), 1)
        item = medias.connaissances(categorie="Histoire algérienne")[0]
        self.assertEqual(item["texte"], "Contenu public")

    def test_filtre_et_déduplique_les_sources(self):
        docs = [
            {"url": "https://example.org/a", "titre": "Paix", "texte": "paix"},
            {"url": "https://example.org/a", "titre": "Doublon"},
            {"url": "https://example.org/b", "titre": "Sport", "texte": "football"},
        ]
        resultat = maitre.filtrer_sources(docs, "paix")
        self.assertEqual(len(resultat), 1)
        self.assertEqual(resultat[0]["url"], "https://example.org/a")

    def test_extraction_html_sans_script(self):
        self.assertEqual(medias.nettoyer_texte("<script>secret</script><p>Bonjour <b>Algérie</b></p>"), "Bonjour Algérie")


if __name__ == "__main__":
    unittest.main()

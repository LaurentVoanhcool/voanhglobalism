import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path

from server import annuaire, medias


class AnnuaireTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.anciens = (medias.DOSSIER, medias.DB_PATH, medias.LEGACY_DB_PATH)
        medias.DOSSIER = Path(self.temp.name) / "STARTRECK"
        medias.DB_PATH = medias.DOSSIER / "medias_universel.db"
        medias.LEGACY_DB_PATH = medias.DOSSIER / "medias.db"
        medias.initialiser()
        annuaire.initialiser()

    def tearDown(self):
        medias.DOSSIER, medias.DB_PATH, medias.LEGACY_DB_PATH = self.anciens
        self.temp.cleanup()

    def test_extraction_des_liens_rss(self):
        html = '<link rel="alternate" type="application/rss+xml" href="/feed.xml"><a href="/rss">RSS</a>'
        liens = annuaire.extraire_flux_html(html, "https://example.com/actualites")
        self.assertIn("https://example.com/feed.xml", liens)
        self.assertIn("https://example.com/rss", liens)

    def test_ajout_annuaire_alimente_aussi_le_registre(self):
        entree = annuaire.ajouter(
            "Example Tech", "https://example.com", "https://example.com/feed.xml",
            categorie="Technologie", sujet="IA",
        )
        self.assertEqual(entree["categorie"], "Technologie")
        self.assertEqual(annuaire.liste(categorie="Technologie")[0]["nom"], "Example Tech")
        self.assertTrue(any(media["flux"] == "https://example.com/feed.xml" for media in medias.liste_medias()))

    def test_ajout_manuel_connaissance(self):
        doc = asyncio.run(medias.ajouter_connaissance_manuelle(
            url="https://example.com/article", titre="Article utile",
            texte="Un texte suffisamment long pour la base de connaissances.",
            categorie="Technologie", sujet="IA",
        ))
        self.assertEqual(doc["titre"], "Article utile")
        self.assertEqual(medias.connaissances(categorie="Technologie")[0]["url"], doc["url"])

    def test_import_ancienne_base_distincte(self):
        with sqlite3.connect(medias.LEGACY_DB_PATH) as connexion:
            connexion.executescript(medias.SCHEMA)
            connexion.execute(
                "INSERT INTO medias (id, nom, pays, langue, site, flux, fiabilite, priorite, description) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("legacy", "Legacy", "Divers", "fr", "https://legacy.example", "https://legacy.example/feed", 2, 40, "Ancien"),
            )
            connexion.execute(
                """INSERT INTO connaissances
                (url, titre, media_id, media, pays, sujet, texte, date_extraction, fiabilite, score_source)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                ("https://legacy.example/article", "Ancien article", "legacy", "Legacy", "Divers", "test", "Texte ancien", "2024-01-01", 2, 40),
            )
        resultat = medias.importer_legacy()
        self.assertTrue(resultat["importe"])
        self.assertEqual(resultat["connaissances"], 1)
        self.assertEqual(len(medias.connaissances(recherche="Ancien article")), 1)


if __name__ == "__main__":
    unittest.main()

"""Annuaire de sites et de flux RSS/Atom découvrables et modifiables."""
from __future__ import annotations

import asyncio
import hashlib
import re
import time
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse, urlunparse

import httpx

from . import leecher, medias

SCHEMA = """
CREATE TABLE IF NOT EXISTS annuaire (
  id TEXT PRIMARY KEY,
  nom TEXT NOT NULL,
  site TEXT NOT NULL,
  flux TEXT NOT NULL,
  categorie TEXT NOT NULL DEFAULT '',
  sujet TEXT NOT NULL DEFAULT '',
  langue TEXT NOT NULL DEFAULT 'fr',
  description TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL DEFAULT 'manuel',
  disponible INTEGER,
  dernier_test TEXT,
  erreur TEXT,
  date_ajout TEXT NOT NULL
);
"""


def _maintenant() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def initialiser() -> None:
    medias.initialiser()
    with medias._connexion() as connexion:
        connexion.executescript(SCHEMA)


def _identifiant(flux: str) -> str:
    return "annuaire_" + hashlib.sha1(_normaliser_flux(flux).encode()).hexdigest()[:12]


def _normaliser_flux(url: str) -> str:
    try:
        partie = urlparse(url.strip())
        chemin = partie.path.rstrip("/") or "/"
        return urlunparse((partie.scheme.lower(), partie.netloc.lower(), chemin,
                           partie.params, partie.query, ""))
    except Exception:
        return url.strip()


_CACHE_FLUX: dict[str, tuple[float, bytes]] = {}
_DERNIERE_REQUETE: dict[str, float] = {}
_VERROU_REQUETE = asyncio.Lock()


async def _get_url(client: httpx.AsyncClient, url: str, actualiser: bool = False) -> httpx.Response:
    now = time.monotonic()
    if not actualiser and url in _CACHE_FLUX:
        date, contenu = _CACHE_FLUX[url]
        if now - date < 300:
            return httpx.Response(200, content=contenu, request=client.build_request("GET", url))
    domaine = urlparse(url).netloc.lower()
    async with _VERROU_REQUETE:
        attente = 0.8 - (time.monotonic() - _DERNIERE_REQUETE.get(domaine, 0.0))
        if attente > 0:
            await asyncio.sleep(attente)
        _DERNIERE_REQUETE[domaine] = time.monotonic()
    response = await client.get(url, timeout=10, follow_redirects=True,
                                headers={"User-Agent": medias.USER_AGENT})
    if response.status_code == 200:
        _CACHE_FLUX[url] = (time.monotonic(), response.content)
    return response


def _url_valide(url: str) -> bool:
    return bool(re.match(r"^https?://", url or ""))


def liste(categorie: str = "", sujet: str = "") -> list[dict]:
    initialiser()
    clauses, params = [], []
    if categorie.strip():
        clauses.append("categorie LIKE ?")
        params.append(f"%{categorie.strip()}%")
    if sujet.strip():
        clauses.append("(sujet LIKE ? OR nom LIKE ? OR description LIKE ?)")
        terme = f"%{sujet.strip()}%"
        params.extend([terme, terme, terme])
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with medias._connexion() as connexion:
        rows = connexion.execute(
            f"SELECT * FROM annuaire{where} ORDER BY date_ajout DESC", params,
        ).fetchall()
    return [dict(row) for row in rows]


def ajouter(nom: str, site: str, flux: str, categorie: str = "", sujet: str = "",
            langue: str = "fr", description: str = "", source: str = "manuel") -> dict:
    initialiser()
    nom, site, flux = nom.strip(), site.strip(), _normaliser_flux(flux.strip())
    if not nom or not _url_valide(site) or not _url_valide(flux):
        raise ValueError("Nom, site et flux RSS sont requis avec des URL HTTP(S).")
    identifiant = _identifiant(flux)
    with medias._connexion() as connexion:
        connexion.execute(
            """INSERT OR IGNORE INTO annuaire
            (id, nom, site, flux, categorie, sujet, langue, description, source, date_ajout)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (identifiant, nom[:200], site, flux, categorie[:100], sujet[:200],
             langue[:20], description[:500], source[:40], _maintenant()),
        )
        connexion.execute(
            """UPDATE annuaire SET categorie=?, sujet=?, description=? WHERE id=?""",
            (categorie[:100], sujet[:200], description[:500], identifiant),
        )
    medias.ajouter_media({
        "id": "rss_" + hashlib.sha1(flux.encode()).hexdigest()[:12],
        "nom": nom, "site": site, "flux": flux, "pays": categorie or "Divers",
        "langue": langue, "fiabilite": 2, "priorite": 45,
        "description": description or f"Flux {categorie or 'général'} : {sujet}",
    })
    return next(item for item in liste() if item["id"] == identifiant)


def extraire_flux_html(html: str, page_url: str) -> list[str]:
    liens: list[str] = []
    for tag in re.findall(r"<link\b[^>]*>", html or "", re.I):
        if not re.search(r"application/(rss|atom)\+xml", tag, re.I):
            continue
        href = re.search(r"href=[\"']([^\"']+)[\"']", tag, re.I)
        if href:
            liens.append(urljoin(page_url, href.group(1)))
    for href in re.findall(r"href=[\"']([^\"']+)[\"']", html or "", re.I):
        if re.search(r"/(feed|rss|atom)(/|\.xml$|\?|$)", href, re.I):
            liens.append(urljoin(page_url, href))
    return list(dict.fromkeys(liens))[:10]


async def _valide_flux(client: httpx.AsyncClient, url: str, actualiser: bool = False) -> bool:
    try:
        response = await _get_url(client, url, actualiser=actualiser)
        response.raise_for_status()
        medias.parser_flux(response.content)
        return True
    except Exception:
        return False


async def tester_entree(identifiant: str) -> dict | None:
    initialiser()
    with medias._connexion() as connexion:
        row = connexion.execute("SELECT * FROM annuaire WHERE id=?", (identifiant,)).fetchone()
    if row is None:
        return None
    async with httpx.AsyncClient() as client:
        disponible = await _valide_flux(client, row["flux"], actualiser=True)
    with medias._connexion() as connexion:
        connexion.execute(
            "UPDATE annuaire SET disponible=?, dernier_test=?, erreur=? WHERE id=?",
            (1 if disponible else 0, _maintenant(), "" if disponible else "Flux RSS/Atom invalide", identifiant),
        )
    return next(item for item in liste() if item["id"] == identifiant)


async def decouvrir(sujet: str = "", categorie: str = "", langue: str = "fr",
                    limite: int = 8) -> list[dict]:
    initialiser()
    sujet, categorie = sujet.strip(), categorie.strip()
    if not sujet and not categorie:
        raise ValueError("Indique un sujet ou une catégorie pour découvrir des flux.")
    terme = sujet or categorie
    requetes = [
        f'"{terme}" "flux RSS"',
        f'"{terme}" "RSS feed"',
        f'"{categorie or sujet}" XML RSS',
    ]
    async with httpx.AsyncClient() as client:
        resultats = await asyncio.gather(
            *(leecher.duckduckgo(client, requete, 5) for requete in requetes),
            return_exceptions=True,
        )
        pages: list[dict] = []
        vues: set[str] = set()
        for resultat in resultats:
            if not isinstance(resultat, list):
                continue
            for item in resultat:
                url = item.get("url", "")
                if not _url_valide(url) or url in vues:
                    continue
                vues.add(url)
                pages.append(item)
                if len(pages) >= 12:
                    break
            if len(pages) >= 12:
                break
        candidats: list[tuple[str, str, str]] = []
        for page in pages:
            page_url = page["url"]
            try:
                response = await _get_url(client, page_url)
                html = response.text if response.status_code == 200 else ""
            except Exception:
                html = ""
            flux_trouves = extraire_flux_html(html, page_url)
            if not flux_trouves and re.search(r"(feed|rss|atom|\.xml)", page_url, re.I):
                flux_trouves = [page_url]
            if not flux_trouves:
                flux_trouves = [urljoin(page_url, "/feed"), urljoin(page_url, "/feed.xml")]
            for flux in flux_trouves[:3]:
                candidats.append((page["titre"] or urlparse(page_url).netloc, page_url, flux))
        sem = asyncio.Semaphore(3)
        verrou_ecriture = asyncio.Lock()

        async def valider(candidat: tuple[str, str, str]) -> dict | None:
            nom, site, flux = candidat
            async with sem:
                if not await _valide_flux(client, flux):
                    return None
            async with verrou_ecriture:
                return ajouter(
                    nom=nom[:200], site=site, flux=flux, categorie=categorie,
                    sujet=sujet, langue=langue,
                    description=f"Découvert via une recherche ouverte pour {sujet or categorie}.",
                    source="duckduckgo",
                )

        resultats_flux = await asyncio.gather(
            *(valider(candidat) for candidat in candidats[: max(6, limite * 3)]),
            return_exceptions=True,
        )
    return [item for item in resultats_flux if isinstance(item, dict)][:limite]

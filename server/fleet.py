"""Flotte Agnes : quotas et parallélisme par clé, modèles découverts et images dédiées.

Les clés restent locales. Le fichier de sauvegarde est créé avec des permissions
restrictives et ne contient jamais de journalisation des secrets.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import sqlite3
import time
from pathlib import Path

import httpx

RPM_WINDOW = 60.0
REQUEST_TIMEOUT = 120.0
IMAGE_TIMEOUT = 180.0
BASE = os.environ.get("STARTRECK_BASE", "https://apihub.agnes-ai.com/v1")
MODEL = os.environ.get("STARTRECK_MODEL", "agnes-3.0-flash")
MODEL_FALLBACK = os.environ.get("STARTRECK_MODEL_FALLBACK", "agnes-2.5-flash")
IMAGE_MODEL = os.environ.get("STARTRECK_IMAGE_MODEL", "agnes-image-2.5-flash")
IMAGE_RPM_PAR_CLE = int(os.environ.get("STARTRECK_IMAGE_RPM", "6"))
PARALLEL_PAR_CLE = int(os.environ.get("STARTRECK_PARALLEL", "2"))
RPM_DEFAUT = int(os.environ.get("STARTRECK_RPM_DEFAUT", "30"))
MEDIA = Path(__file__).resolve().parent.parent / "media"


def media_courant() -> Path:
    from . import auth
    dossier = auth.dossier_utilisateur_courant()
    return dossier / "media" if dossier else MEDIA


CODE_DIR = Path(__file__).resolve().parent.parent

NUDITY_BAN = ("STRICT RULE: absolutely no nudity, no nude figures, no "
              "erotic or sexualized content of any kind; every figure is "
              "fully clothed. No text in the image.")

SK_RE = re.compile(r"sk-[A-Za-z0-9_\-]{8,}")


class Cle:
    def __init__(self, label: str, api_key: str, rpm: int, parallel: int | None = None,
                 modeles: list[str] | None = None, image_modele: str | None = None,
                 image_rpm: int | None = None):
        self.label = label
        self.api_key = api_key
        self.rpm = max(1, int(rpm))
        self.parallel = max(1, int(parallel or PARALLEL_PAR_CLE))
        self.modeles = list(modeles or [])
        self.image_modele = image_modele or IMAGE_MODEL
        self.image_rpm = max(1, int(image_rpm or IMAGE_RPM_PAR_CLE))
        self.fenetre: list[float] = []
        self.img_fenetre: list[float] = []
        self.en_vol = 0
        self.echecs = 0
        self.quarantaine_jusqua = 0.0
        self.appels = 0
        self.appels_image = 0
        self.lock = asyncio.Lock()

    def rpm_utilise(self, now: float) -> int:
        return len([t for t in self.fenetre if now - t < RPM_WINDOW])

    def img_rpm_utilise(self, now: float) -> int:
        return len([t for t in self.img_fenetre if now - t < RPM_WINDOW])

    def dispo(self, now: float) -> bool:
        return (self.quarantaine_jusqua <= now
                and self.en_vol < self.parallel
                and self.rpm_utilise(now) < self.rpm)

    def attente(self, now: float) -> float:
        q = max(0.0, self.quarantaine_jusqua - now)
        if q > 0:
            return q
        if self.rpm_utilise(now) >= self.rpm and self.fenetre:
            plus_ancien = min(self.fenetre)
            return max(0.05, RPM_WINDOW - (now - plus_ancien))
        return 0.0

    def serialisable(self) -> dict:
        return {
            "label": self.label, "api_key": self.api_key, "rpm": self.rpm,
            "parallel": self.parallel, "modeles": self.modeles,
            "image_modele": self.image_modele, "image_rpm": self.image_rpm,
        }


def _cle_depuis(entree) -> Cle | None:
    if isinstance(entree, Cle):
        return entree
    if isinstance(entree, dict):
        cle = str(entree.get("api_key") or entree.get("key") or "").strip()
        if not cle:
            return None
        modeles = entree.get("modeles") or entree.get("models") or []
        if isinstance(modeles, str):
            modeles = [m.strip() for m in modeles.split(",") if m.strip()]
        return Cle(
            str(entree.get("label") or "cle"), cle,
            max(1, int(entree.get("rpm") or entree.get("rpm_limit") or RPM_DEFAUT)),
            entree.get("parallel"), modeles,
            entree.get("image_modele") or entree.get("image_model"),
            entree.get("image_rpm"),
        )
    if isinstance(entree, (list, tuple)) and len(entree) >= 2:
        label, cle = str(entree[0] or "cle"), str(entree[1] or "").strip()
        if not cle:
            return None
        rpm = int(entree[2]) if len(entree) > 2 and str(entree[2]).isdigit() else RPM_DEFAUT
        parallel = int(entree[3]) if len(entree) > 3 and str(entree[3]).isdigit() else None
        modeles = entree[4] if len(entree) > 4 and isinstance(entree[4], (list, tuple)) else None
        image_modele = entree[5] if len(entree) > 5 else None
        return Cle(label, cle, rpm, parallel, list(modeles or []), image_modele)
    return None


class Flotte:
    def __init__(self) -> None:
        self.cles: list[Cle] = []
        self.client: httpx.AsyncClient | None = None
        self.origine = ""
        self.utilisateur_id: int | None = None
        self.utilisateur_racine: str | None = None

    def charger(self) -> int:
        from . import auth
        utilisateur = auth.utilisateur_courant()
        self.utilisateur_id = utilisateur["id"] if utilisateur else None
        self.utilisateur_racine = str(auth.RACINE)
        self.origine = ""
        entrees = []
        cru = os.environ.get("STARTRECK_API_KEYS", "")
        if cru:
            entrees = parser_cles(cru)
        if not entrees:
            entrees, self.origine = self._cles_fichier()
        if not entrees and not auth.dossier_utilisateur_courant():
            entrees = self._cles_bigone()
        self.cles = [cle for entree in entrees if (cle := _cle_depuis(entree))]
        return len(self.cles)

    def armer_texte(self, texte: str) -> int:
        entrees = parser_cles(texte)
        cles = [cle for entree in entrees if (cle := _cle_depuis(entree))]
        if not cles:
            return 0
        self.cles = cles
        self.origine = "collées dans le HUD"
        self._sauvegarder(cles)
        return len(cles)

    @staticmethod
    def _chemin_sauvegarde() -> Path:
        from . import auth
        dossier = auth.dossier_utilisateur_courant() or (Path.home() / "STARTRECK")
        try:
            dossier.mkdir(parents=True, exist_ok=True)
            return dossier / "cles.json"
        except Exception:
            return CODE_DIR / "cles.json"

    def _sauvegarder(self, cles) -> None:
        try:
            chemin = self._chemin_sauvegarde()
            serialisees = [cle.serialisable() if isinstance(cle, Cle) else cle for cle in cles]
            chemin.write_text(json.dumps({"cles": serialisees}, ensure_ascii=False, indent=2),
                              encoding="utf-8")
            try:
                os.chmod(chemin, 0o600)
            except OSError:
                pass
        except Exception:
            pass

    def chemins_cles(self) -> list[Path]:
        from . import auth
        candidats = []
        env = os.environ.get("STARTRECK_KEYS_FILE", "")
        if env:
            candidats.append(Path(env))
        if auth.dossier_utilisateur_courant():
            candidats.append(self._chemin_sauvegarde())
        else:
            candidats += [
                self._chemin_sauvegarde(), CODE_DIR / "cles.json", Path.cwd() / "cles.json",
                Path.cwd().parent / "cles.json", CODE_DIR.parent / "cles.json",
            ]
        vus: set[Path] = set()
        out = []
        for c in candidats:
            if c not in vus:
                vus.add(c)
                out.append(c)
        return out

    def _cles_fichier(self):
        for fichier in self.chemins_cles():
            if not fichier.exists():
                continue
            try:
                os.chmod(fichier, 0o600)
            except OSError:
                pass
            try:
                data = json.loads(fichier.read_text(encoding="utf-8"))
            except Exception:
                continue
            entrees = data.get("cles") if isinstance(data, dict) else data
            if not isinstance(entrees, list):
                continue
            if any(isinstance(e, dict) for e in entrees):
                cles = [e for e in entrees if _cle_depuis(e)]
            else:
                cles = parser_cles("\n".join(str(e) for e in entrees))
            if cles:
                return cles, str(fichier)
        return [], ""

    def _cles_bigone(self) -> list[tuple[str, str, int]]:
        for candidat in (CODE_DIR.parent / "data" / "bigone.db",
                         Path.home() / "STARTRECK" / "data" / "bigone.db"):
            if not candidat.exists():
                continue
            try:
                con = sqlite3.connect(f"file:{candidat}?mode=ro", uri=True)
                rows = con.execute(
                    "SELECT COALESCE(label, ''), api_key, rpm_limit "
                    "FROM api_keys WHERE active = 1 ORDER BY id").fetchall()
                con.close()
                if rows:
                    self.origine = f"importées de {candidat.parent.name}"
                    return [(r[0] or f"bigone-{i}", r[1], max(1, int(r[2] or RPM_DEFAUT)))
                            for i, r in enumerate(rows, 1)]
            except Exception:
                continue
        return []

    async def _http(self) -> httpx.AsyncClient:
        if self.client is None or self.client.is_closed:
            self.client = httpx.AsyncClient(timeout=REQUEST_TIMEOUT)
        return self.client

    async def call(self, messages: list[dict], max_tokens: int = 2400,
                   temperature: float = 0.7, segments: int = 3,
                   type_tache: str = "texte", model: str | None = None) -> str:
        texte, _ = await self._call_detail(messages, max_tokens, temperature, type_tache, model)
        for _ in range(max(0, segments - 1)):
            if len(texte.split()) < 40 or not texte.strip():
                break
            chain = messages + [
                {"role": "assistant", "content": texte},
                {"role": "user", "content": "Reprends EXACTEMENT là où tu t'es arrêté, sans "
                                            "répéter la moindre phrase déjà écrite, même style, jusqu'à la fin naturelle."},
            ]
            suite, fini = await self._call_detail(chain, max_tokens, temperature, type_tache, model)
            texte = self._fusion(texte, suite)
            if fini:
                break
        return texte

    async def _call_detail(self, messages, max_tokens, temperature,
                           type_tache: str = "texte", model: str | None = None) -> tuple[str, bool]:
        last_error: Exception | None = None
        for _ in range(12):
            now = time.monotonic()
            dispo = sorted((c for c in self.cles if c.dispo(now)),
                           key=lambda c: (c.en_vol, c.rpm_utilise(now)))
            if dispo:
                cle = dispo[0]
                async with cle.lock:
                    now = time.monotonic()
                    cle.fenetre = [t for t in cle.fenetre if now - t < RPM_WINDOW]
                    cle.fenetre.append(now)
                    cle.en_vol += 1
                    cle.appels += 1
                try:
                    return await self._execute_texte(cle, messages, max_tokens, temperature,
                                                     type_tache, model)
                except Exception as exc:
                    last_error = exc
                finally:
                    cle.en_vol -= 1
            attentes = [c.attente(time.monotonic()) for c in self.cles]
            await asyncio.sleep(min(attentes) if attentes else 0.4)
        raise last_error or RuntimeError("flotte saturée : toutes les clés sont en quarantaine")

    @staticmethod
    def _modeles_pour(cle: Cle, type_tache: str, model: str | None) -> list[str]:
        if model:
            return [model]
        if cle.modeles:
            textuels = [m for m in cle.modeles if "image" not in m.lower()] or cle.modeles
            if type_tache == "code":
                codes = [m for m in textuels if any(x in m.lower() for x in ("code", "coder", "pro"))]
                textuels = codes or textuels
            return list(dict.fromkeys(textuels + [MODEL, MODEL_FALLBACK]))
        return [MODEL, MODEL_FALLBACK]

    async def _execute_texte(self, cle: Cle, messages, max_tokens, temperature,
                             type_tache: str = "texte", model: str | None = None) -> tuple[str, bool]:
        http = await self._http()
        erreur: Exception | None = None
        for modele in self._modeles_pour(cle, type_tache, model):
            try:
                resp = await http.post(
                    f"{BASE}/chat/completions",
                    json={"model": modele, "messages": messages, "max_tokens": max_tokens,
                          "temperature": temperature},
                    headers={"Authorization": f"Bearer {cle.api_key}"})
                if resp.status_code == 429:
                    cle.quarantaine_jusqua = time.monotonic() + 10
                    continue
                if resp.status_code >= 400:
                    cle.echecs += 1
                    continue
                data = resp.json()
                choix = (data.get("choices") or [{}])[0]
                contenu = choix.get("message", {}).get("content", "")
                if contenu.strip():
                    cle.echecs = 0
                    return contenu, choix.get("finish_reason") != "length"
            except Exception as exc:
                cle.echecs += 1
                erreur = exc
                continue
        cle.quarantaine_jusqua = time.monotonic() + 30
        raise erreur or RuntimeError(f"clé {cle.label} : tous les modèles ont échoué")

    async def decouvrir_modeles(self) -> list[dict]:
        """Interroge /models sans bloquer le démarrage si le service est indisponible."""
        http = await self._http()
        for cle in self.cles:
            try:
                resp = await http.get(f"{BASE}/models", headers={"Authorization": f"Bearer {cle.api_key}"})
                if resp.status_code >= 400:
                    continue
                data = resp.json()
                modeles = data.get("data") or data.get("models") or []
                noms = [m.get("id") for m in modeles if isinstance(m, dict) and m.get("id")]
                noms += [m for m in modeles if isinstance(m, str)]
                if noms:
                    cle.modeles = list(dict.fromkeys(noms))
                images = [m for m in cle.modeles if "image" in m.lower()]
                if images:
                    cle.image_modele = images[0]
            except Exception:
                continue
        return self.stats()

    @staticmethod
    def _fusion(texte: str, suite: str) -> str:
        suite = suite.strip()
        if not suite:
            return texte
        limite = min(len(texte), len(suite), 400)
        for taille in range(limite, 7, -1):
            if texte[-taille:] == suite[:taille]:
                return texte + suite[taille:]
        return texte.rstrip() + (" " if texte[-1:].isalnum() else "\n") + suite

    async def image(self, prompt: str, chemin: Path, taille: str = "1024x1024") -> Path | None:
        prompt = f"{prompt.strip()[:850]} — {NUDITY_BAN}"
        for _ in range(6):
            now = time.monotonic()
            dispo = sorted((c for c in self.cles
                            if c.quarantaine_jusqua <= now and c.img_rpm_utilise(now) < c.image_rpm),
                           key=lambda c: c.img_rpm_utilise(now))
            if not dispo:
                await asyncio.sleep(1.0)
                continue
            cle = dispo[0]
            cle.img_fenetre.append(now)
            cle.appels_image += 1
            http = await self._http()
            try:
                resp = await http.post(
                    f"{BASE}/images/generations",
                    json={"model": cle.image_modele, "prompt": prompt, "n": 1, "size": taille,
                          "response_format": "b64_json"},
                    headers={"Authorization": f"Bearer {cle.api_key}"}, timeout=IMAGE_TIMEOUT)
                if resp.status_code == 429:
                    cle.quarantaine_jusqua = time.monotonic() + 12
                    continue
                if resp.status_code >= 400:
                    cle.echecs += 1
                    continue
                b64 = (resp.json().get("data") or [{}])[0].get("b64_json", "")
                if b64:
                    cle.echecs = 0
                    chemin.parent.mkdir(parents=True, exist_ok=True)
                    chemin.write_bytes(base64.b64decode(b64))
                    return chemin
            except Exception:
                cle.echecs += 1
                continue
        return None

    def stats(self) -> list[dict]:
        now = time.monotonic()
        return [{"label": c.label, "rpm": c.rpm, "parallel": c.parallel,
                 "modeles": c.modeles, "image_modele": c.image_modele, "image_rpm": c.image_rpm,
                 "rpm_utilise": c.rpm_utilise(now), "en_vol": c.en_vol,
                 "appels": c.appels, "images": c.appels_image, "echecs": c.echecs,
                 "quarantaine": c.quarantaine_jusqua > now}
                for c in self.cles]


def parser_cles(texte: str) -> list:
    """Parse les formats historiques et les réglages étendus.

    Formats simples : ``sk-…`` ou ``label|rpm|sk-…``.
    Format étendu : ``label|rpm|parallel|sk-…``. Un JSON de dictionnaires est
    également accepté pour les modèles et le quota image de chaque clé.
    """
    texte = (texte or "").strip()
    if texte.startswith(("[", "{")):
        try:
            data = json.loads(texte)
            entrees = data.get("cles", []) if isinstance(data, dict) else data
            if isinstance(entrees, list):
                return [e for e in entrees if _cle_depuis(e)]
        except Exception:
            pass
    out: list = []
    vues: set[str] = set()

    def ajouter(label: str, cle: str, rpm: int, parallel: int | None = None) -> None:
        cle = cle.strip()
        if not cle or cle in vues:
            return
        vues.add(cle)
        if parallel is None:
            out.append((label or f"cle-{len(out) + 1}", cle, max(1, rpm)))
        else:
            out.append({"label": label or f"cle-{len(out) + 1}", "api_key": cle,
                        "rpm": max(1, rpm), "parallel": max(1, parallel)})

    for brut in texte.splitlines():
        brut = brut.strip()
        if not brut or brut.startswith(("#", "//")):
            continue
        motif = re.compile(r'([^|"\[\]{}]+)\|(\d{1,4})(?:\|(\d{1,3}))?\|'
                           r'(sk-[A-Za-z0-9_\-]{8,})')
        for m in motif.finditer(brut):
            ajouter(m.group(1).strip().strip('" ,'), m.group(4), int(m.group(2)),
                    int(m.group(3)) if m.group(3) else None)
        for m in SK_RE.finditer(brut):
            ajouter("", m.group(0), RPM_DEFAUT)
    return out


FLOTTE = Flotte()


def extraire_json(brut: str):
    brut = (brut or "").strip()
    if brut.startswith("```"):
        brut = brut.split("```")[1]
        if brut.startswith("json"):
            brut = brut[4:]
    decoder = json.JSONDecoder()
    for ouvrant in ("{", "["):
        for index, caractere in enumerate(brut):
            if caractere != ouvrant:
                continue
            try:
                data, _ = decoder.raw_decode(brut[index:])
                return data
            except (json.JSONDecodeError, TypeError):
                continue
    return None

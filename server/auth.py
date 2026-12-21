"""Authentification locale STAR-IA : comptes, sessions et espaces de données.

Le PIN à quatre chiffres n'est jamais enregistré en clair. Chaque utilisateur
possède un répertoire privé sous PROFILE\\STARTRECK\\utilisateurs.
"""
from __future__ import annotations

import contextlib
import contextvars
import hashlib
import hmac
import re
import secrets
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

RACINE = Path.home() / "STARTRECK"
DB_PATH = RACINE / "utilisateurs.db"
DUREE_SESSION = timedelta(days=7)
ITERATIONS_PIN = 120_000
_UTILISATEUR: contextvars.ContextVar[dict | None] = contextvars.ContextVar(
    "star_utilisateur_courant", default=None,
)


def _maintenant() -> datetime:
    return datetime.now(timezone.utc)


def _date(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def initialiser() -> None:
    RACINE.mkdir(parents=True, exist_ok=True)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as connexion:
        connexion.executescript(
            """
            CREATE TABLE IF NOT EXISTS utilisateurs (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              pseudo TEXT NOT NULL UNIQUE COLLATE NOCASE,
              pin_salt TEXT NOT NULL,
              pin_hash TEXT NOT NULL,
              date_creation TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
              token TEXT PRIMARY KEY,
              utilisateur_id INTEGER NOT NULL,
              expire_le TEXT NOT NULL,
              FOREIGN KEY(utilisateur_id) REFERENCES utilisateurs(id) ON DELETE CASCADE
            );
            """
        )
    try:
        RACINE.chmod(0o700)
        DB_PATH.chmod(0o600)
    except OSError:
        pass


def _connexion() -> sqlite3.Connection:
    initialiser()
    connexion = sqlite3.connect(DB_PATH)
    connexion.row_factory = sqlite3.Row
    return connexion


def _pseudo_valide(pseudo: str) -> str:
    valeur = str(pseudo or "").strip()
    if not 2 <= len(valeur) <= 40 or any(ord(c) < 32 for c in valeur):
        raise ValueError("Le pseudo doit contenir entre 2 et 40 caractères.")
    return valeur


def _pin_valide(pin: str) -> str:
    valeur = str(pin or "")
    if not re.fullmatch(r"[0-9]{4}", valeur):
        raise ValueError("Le code PIN doit contenir exactement 4 chiffres.")
    return valeur


def _hacher_pin(pin: str, sel: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256", pin.encode("utf-8"), bytes.fromhex(sel), ITERATIONS_PIN,
    ).hex()


def _public(row: sqlite3.Row | dict) -> dict:
    return {"id": int(row["id"]), "pseudo": row["pseudo"]}


def dossier_utilisateur(utilisateur_id: int) -> Path:
    return RACINE / "utilisateurs" / str(utilisateur_id)


def preparer_dossier(utilisateur_id: int) -> Path:
    dossier = dossier_utilisateur(utilisateur_id)
    dossier.mkdir(parents=True, exist_ok=True)
    try:
        dossier.chmod(0o700)
    except OSError:
        pass
    return dossier


def dossier_utilisateur_courant() -> Path | None:
    utilisateur = _UTILISATEUR.get()
    return dossier_utilisateur(utilisateur["id"]) if utilisateur else None


def utilisateur_courant() -> dict | None:
    return _UTILISATEUR.get()


@contextmanager
def contexte_utilisateur(utilisateur: dict | None):
    jeton = _UTILISATEUR.set(utilisateur)
    try:
        yield
    finally:
        _UTILISATEUR.reset(jeton)


def inscrire(pseudo: str, pin: str) -> dict:
    pseudo = _pseudo_valide(pseudo)
    pin = _pin_valide(pin)
    sel = secrets.token_hex(16)
    with _connexion() as connexion:
        if connexion.execute("SELECT 1 FROM utilisateurs WHERE pseudo=?", (pseudo,)).fetchone():
            raise ValueError("Ce pseudo existe déjà. Choisis-en un autre.")
        cursor = connexion.execute(
            "INSERT INTO utilisateurs(pseudo,pin_salt,pin_hash,date_creation) VALUES(?,?,?,?)",
            (pseudo, sel, _hacher_pin(pin, sel), _date(_maintenant())),
        )
        utilisateur_id = int(cursor.lastrowid)
    preparer_dossier(utilisateur_id)
    return {"id": utilisateur_id, "pseudo": pseudo}


def connecter(pseudo: str, pin: str) -> tuple[dict, str]:
    pseudo = _pseudo_valide(pseudo)
    pin = _pin_valide(pin)
    with _connexion() as connexion:
        row = connexion.execute("SELECT * FROM utilisateurs WHERE pseudo=?", (pseudo,)).fetchone()
        if row is None or not hmac.compare_digest(_hacher_pin(pin, row["pin_salt"]), row["pin_hash"]):
            raise ValueError("Pseudo ou code PIN incorrect.")
        token = secrets.token_urlsafe(32)
        expire = _maintenant() + DUREE_SESSION
        connexion.execute(
            "INSERT INTO sessions(token,utilisateur_id,expire_le) VALUES(?,?,?)",
            (token, row["id"], _date(expire)),
        )
        return _public(row), token


def session_de_token(token: str | None) -> dict | None:
    if not token:
        return None
    with _connexion() as connexion:
        row = connexion.execute(
            """SELECT u.id,u.pseudo,s.expire_le FROM sessions s
            JOIN utilisateurs u ON u.id=s.utilisateur_id WHERE s.token=?""",
            (token,),
        ).fetchone()
        if row is None:
            return None
        try:
            expire = datetime.fromisoformat(row["expire_le"])
        except (TypeError, ValueError):
            expire = _maintenant() - timedelta(seconds=1)
        if expire <= _maintenant():
            connexion.execute("DELETE FROM sessions WHERE token=?", (token,))
            return None
        return _public(row)


def deconnecter(token: str | None) -> None:
    if not token:
        return
    with _connexion() as connexion:
        connexion.execute("DELETE FROM sessions WHERE token=?", (token,))


def nombre_utilisateurs() -> int:
    with _connexion() as connexion:
        return int(connexion.execute("SELECT COUNT(*) FROM utilisateurs").fetchone()[0])


def utilisateur_par_id(utilisateur_id: int) -> dict | None:
    with _connexion() as connexion:
        row = connexion.execute("SELECT id,pseudo FROM utilisateurs WHERE id=?", (utilisateur_id,)).fetchone()
        return _public(row) if row else None


def supprimer_donnees_utilisateur(utilisateur_id: int) -> None:
    """Supprime les sessions puis le dossier privé d'un compte, avec confirmation métier."""
    with _connexion() as connexion:
        connexion.execute("DELETE FROM sessions WHERE utilisateur_id=?", (utilisateur_id,))
        connexion.execute("DELETE FROM utilisateurs WHERE id=?", (utilisateur_id,))
    with contextlib.suppress(OSError):
        shutil.rmtree(dossier_utilisateur(utilisateur_id), ignore_errors=True)

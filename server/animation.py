"""Scènes SVG animées et narration locale pour les émissions STAR-IA.

Les images SVG sont rasterisées avec un outil système s'il est disponible ;
sinon le moteur MP4 conserve son rendu de secours. La voix utilise espeak ou
le filtre flite de ffmpeg, sans service distant.
"""
from __future__ import annotations

import base64
import html
import mimetypes
import shutil
import subprocess
import textwrap
from pathlib import Path


def _lignes(texte: str, largeur: int, maximum: int = 7) -> list[str]:
    lignes: list[str] = []
    for paragraphe in (texte or "").splitlines():
        lignes.extend(textwrap.wrap(paragraphe, width=largeur, break_long_words=True) or [""])
    if len(lignes) > maximum:
        lignes = lignes[:maximum]
        lignes[-1] = lignes[-1].rstrip() + "…"
    return lignes


def scene_svg(scene: dict, largeur: int = 1080, hauteur: int = 1920) -> str:
    titre = html.escape(str(scene.get("titre") or "STAR-IA"))
    emoji = html.escape(str(scene.get("emoji") or "🎙️"))
    sources = scene.get("sources") if isinstance(scene.get("sources"), list) else []
    source_texte = html.escape("Sources : " + ", ".join(str(s) for s in sources[:2])) if sources else "Sources vérifiées dans STAR-IA"
    par_ligne = max(18, int(largeur / 34))
    lignes = _lignes(str(scene.get("texte") or ""), par_ligne)
    corps = "\n".join(
        f'<text x="{largeur / 2}" y="{hauteur * 0.57 + i * 54}" text-anchor="middle" '
        f'font-family="DejaVu Sans,Arial,sans-serif" font-size="34" fill="#f4f7ff">{html.escape(ligne)}</text>'
        for i, ligne in enumerate(lignes)
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{largeur}" height="{hauteur}" viewBox="0 0 {largeur} {hauteur}">
<defs><linearGradient id="fond" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#07111f"/><stop offset="1" stop-color="#173b63"/></linearGradient>
<radialGradient id="lueur"><stop stop-color="#65e6c4" stop-opacity=".65"/><stop offset="1" stop-color="#65e6c4" stop-opacity="0"/></radialGradient></defs>
<rect width="100%" height="100%" fill="url(#fond)"/>
<circle cx="{largeur * .82}" cy="{hauteur * .18}" r="{largeur * .42}" fill="url(#lueur)"><animate attributeName="r" values="{largeur * .35};{largeur * .48};{largeur * .35}" dur="8s" repeatCount="indefinite"/></circle>
<path d="M0 {hauteur * .78} Q {largeur * .25} {hauteur * .68}, {largeur * .5} {hauteur * .78} T {largeur} {hauteur * .76} V {hauteur} H0Z" fill="#0c1b2d" opacity=".85"><animate attributeName="d" values="M0 {hauteur * .78} Q {largeur * .25} {hauteur * .68}, {largeur * .5} {hauteur * .78} T {largeur} {hauteur * .76} V {hauteur} H0Z;M0 {hauteur * .8} Q {largeur * .25} {hauteur * .74}, {largeur * .5} {hauteur * .8} T {largeur} {hauteur * .78} V {hauteur} H0Z" dur="6s" repeatCount="indefinite"/></path>
<text x="{largeur / 2}" y="{hauteur * .19}" text-anchor="middle" font-size="{largeur * .12}">{emoji}<animate attributeName="opacity" values=".65;1;.65" dur="3s" repeatCount="indefinite"/></text>
<text x="{largeur / 2}" y="{hauteur * .29}" text-anchor="middle" font-family="DejaVu Sans,Arial,sans-serif" font-weight="700" font-size="48" fill="#65e6c4">{titre}</text>
{corps}
<text x="{largeur / 2}" y="{hauteur * .91}" text-anchor="middle" font-family="DejaVu Sans,Arial,sans-serif" font-size="22" fill="#b8c8dc">{source_texte}</text>
<text x="{largeur / 2}" y="{hauteur * .96}" text-anchor="middle" font-family="DejaVu Sans,Arial,sans-serif" font-size="20" fill="#7f96b1">STAR-IA · émission structurée</text>
</svg>'''


def image_scene(scene: dict, destination: Path, largeur: int = 1080, hauteur: int = 1920) -> Path | None:
    """Rasterise une scène SVG avec rsvg-convert ou ImageMagick, si installé."""
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        svg = destination.with_suffix(".svg")
        contenu_svg = scene_svg(scene, largeur, hauteur)
        reference_image = scene.get("image")
        if reference_image:
            from . import fleet
            source_image = fleet.media_courant() / str(reference_image)
            if source_image.exists() and fleet.media_courant().resolve() in source_image.resolve().parents:
                mime = mimetypes.guess_type(source_image.name)[0] or "image/png"
                encode = base64.b64encode(source_image.read_bytes()).decode("ascii")
                fond_image = (f'<image href="data:{mime};base64,{encode}" x="0" y="0" '
                              f'width="{largeur}" height="{hauteur}" preserveAspectRatio="xMidYMid slice" opacity=".28"/>')
                contenu_svg = contenu_svg.replace(
                    '<rect width="100%" height="100%" fill="url(#fond)"/>',
                    '<rect width="100%" height="100%" fill="url(#fond)"/>' + fond_image, 1,
                )
        svg.write_text(contenu_svg, encoding="utf-8")
        rsvg = shutil.which("rsvg-convert")
        if rsvg:
            subprocess.run([rsvg, "-w", str(largeur), "-h", str(hauteur), str(svg), "-o", str(destination)],
                           check=True, capture_output=True, timeout=30)
            return destination if destination.exists() else None
        convert = shutil.which("magick") or shutil.which("convert")
        if convert:
            subprocess.run([convert, "-background", "none", str(svg), str(destination)],
                           check=True, capture_output=True, timeout=30)
            return destination if destination.exists() else None
    except Exception:
        return None
    return None


def _flite_disponible(ffmpeg: str) -> bool:
    try:
        resultat = subprocess.run([ffmpeg, "-hide_banner", "-filters"], capture_output=True,
                                  text=True, timeout=15)
        return " flite " in resultat.stdout
    except Exception:
        return False


def tts_disponible() -> tuple[str, str] | None:
    for nom in ("espeak-ng", "espeak"):
        exe = shutil.which(nom)
        if exe:
            return nom, exe
    from . import rendu
    ffmpeg = rendu.trouver_ffmpeg()
    if ffmpeg and _flite_disponible(ffmpeg):
        return "flite", ffmpeg
    return None


def _escape_flite(texte: str) -> str:
    return texte.replace("\\", "\\\\").replace("'", "\\'").replace(":", "\\:").replace(",", "\\,")


def narration(texte: str, destination: Path, duree: float = 8.0) -> Path | None:
    """Crée une piste WAV locale ; retourne None si aucune voix n'est installée."""
    moteur = tts_disponible()
    if not moteur or not texte.strip():
        return None
    kind, exe = moteur
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        if kind in {"espeak", "espeak-ng"}:
            subprocess.run([exe, "-w", str(destination), texte[:1200]], check=True,
                           capture_output=True, timeout=45)
        else:
            filtre = f"flite=text='{_escape_flite(texte[:1200])}':voice=slt"
            subprocess.run([exe, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
                            "-i", filtre, "-t", str(max(1, int(duree))), "-ar", "22050",
                            str(destination)], check=True, capture_output=True, timeout=45)
        return destination if destination.exists() else None
    except Exception:
        return None

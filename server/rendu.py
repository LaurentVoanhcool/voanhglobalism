"""STARTRECK — le film MP4 : scènes SVG animées, images Agnes, texte et
narration locale optionnelle (espeak ou flite), puis concaténation FFmpeg.
Portrait TikTok 1080x1920 par défaut, paysage 1920x1080 en option."""
from __future__ import annotations

import asyncio
import shutil
import textwrap
from pathlib import Path

from . import animation, fleet, scenes

FPS = 30
FORMATS = {"portrait": (1080, 1920), "paysage": (1920, 1080)}

POLICES = [
    "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf",
    "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/calibri.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def trouver_ffmpeg() -> str | None:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    candidats = [
        Path.home() / "AppData" / "Local" / "STAR-IA" / "ffmpeg" / "bin" / "ffmpeg.exe",
        Path.home() / "AppData" / "Local" / "STARSHIP" / "ffmpeg" / "bin" / "ffmpeg.exe",
    ]
    return next((str(chemin) for chemin in candidats if chemin.exists()), None)


def trouver_police() -> str | None:
    candidats = list(POLICES)
    perso = Path.home() / ".fonts" / "DejaVuSans-Bold.ttf"
    if perso.exists():
        candidats.append(str(perso))
    for p in candidats:
        if Path(p).exists():
            return p
    return None


def _echapper_chemin(p: str) -> str:
    return p.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def _duree(texte: str, role: str) -> float:
    if role in ("titre", "générique de fin"):
        return 4.0
    return max(3.0, min(16.0, len((texte or "").split()) * 0.38))


def _texte_scene(texte: str, largeur: int, role: str) -> tuple[str, int]:
    """Pré-enroule le texte et réduit la police pour garder la scène dans le cadre."""
    titre = role == "titre"
    tailles = [88, 72, 60, 48] if titre else [46, 40, 34, 28, 24]
    max_lignes = 5 if titre else (12 if largeur < 1200 else 7)
    lignes: list[str] = []
    taille = tailles[-1]
    for candidat in tailles:
        taille = candidat
        par_ligne = max(12, int(largeur * .88 / (taille * .55)))
        lignes = []
        for paragraphe in (texte or "").splitlines():
            lignes.extend(textwrap.wrap(
                paragraphe, par_ligne, break_long_words=True,
                break_on_hyphens=True) or [""])
        if len(lignes) <= max_lignes:
            break
    if len(lignes) > max_lignes:
        lignes = lignes[:max_lignes]
        lignes[-1] = lignes[-1].rstrip() + "…"
    return "\n".join(lignes), taille


def _zoompan(index: int, duree: float, W: int, H: int) -> str:
    """Ken Burns alterné (zoom avant / zoom arrière) sur image fixe."""
    frames = max(1, int(duree * FPS))
    if index % 2 == 0:
        z = "min(1+0.0004*on,1.10)"
    else:
        z = "max(1.10-0.0004*on,1.0)"
    return (f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)'"
            f":y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS}")


def _filtres(sc: dict, index: int, dims: tuple[int, int],
             police: str | None, fichier_txt: Path | None) -> tuple[str, float]:
    """Chaîne de filtres ffmpeg de la scène (sans l'entrée)."""
    W, H = dims
    role = sc.get("role", "")
    duree = _duree(sc.get("texte", ""), role)
    avec_image = bool(sc.get("image")) and (fleet.media_courant() / sc["image"]).exists()
    etapes: list[str] = []
    if avec_image:
        etapes.append(f"scale={W}:{H}:force_original_aspect_ratio=increase")
        etapes.append(f"crop={W}:{H}")
        etapes.append(_zoompan(index, duree, W, H))
    if police and fichier_txt:
        texte, taille = _texte_scene(sc.get("texte", ""), W, role)
        fichier_txt.write_text(texte, encoding="utf-8")
        y = "(h-text_h)/2" if role == "titre" else "h-text_h-140"
        etapes.append(
            f"drawtext=fontfile='{_echapper_chemin(police)}'"
            f":textfile='{_echapper_chemin(str(fichier_txt))}'"
            f":fontcolor=white:fontsize={taille}"
            f":line_spacing={int(taille * 0.45)}"
            f":x=(w-text_w)/2:y={y}"
            f":box=1:boxcolor=0x02050E@0.55:boxborderw=30")
    if not etapes:
        return "null", duree
    return ",".join(etapes), duree


async def _lancer(ffmpeg: str, args: list[str]) -> None:
    proc = await asyncio.create_subprocess_exec(
        ffmpeg, *args, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE)
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        detail = (stderr or b"").decode("utf-8", "replace")[-500:]
        raise RuntimeError(f"ffmpeg a échoué : {detail}")


async def exporter(manifest: list[dict], mission_id: int, format_: str,
                   publier) -> Path:
    """Rend les scènes SVG/image avec zoom, texte et narration locale si disponible."""
    ffmpeg = trouver_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("ffmpeg introuvable : relance STARSHIP.bat (il "
                           "l'installe automatiquement) ou installe-le "
                           "depuis https://www.gyan.dev/ffmpeg/builds/")
    W, H = FORMATS.get(format_, FORMATS["portrait"])
    dossier = fleet.media_courant() / f"mission_{mission_id}"
    travail = dossier / "_rendu"
    travail.mkdir(parents=True, exist_ok=True)
    police = trouver_police()
    segments: list[Path] = []
    total = len(manifest)
    narrations: list[Path | None] = [None] * total
    audio = animation.tts_disponible() is not None
    try:
        if audio:
            for i, sc in enumerate(manifest):
                narrations[i] = animation.narration(
                    str(sc.get("texte") or ""), travail / f"voix_{i:03d}.wav", _duree(sc.get("texte", ""), sc.get("role", "")),
                )
                if narrations[i] is None:
                    audio = False
                    narrations = [None] * total
                    break
        for i, sc in enumerate(manifest):
            fichier_txt = travail / f"txt_{i}.txt"
            svg_png = travail / f"scene_{i:03d}.png"
            svg_utilise = animation.image_scene(sc, svg_png, W, H) is not None
            sc_rendu = dict(sc)
            img = fleet.media_courant() / sc["image"] if sc.get("image") else None
            if svg_utilise:
                img = svg_png
                sc_rendu["image"] = str(img.relative_to(fleet.media_courant()))
            filtres, duree = _filtres(sc_rendu, i, (W, H), police,
                                      None if svg_utilise else fichier_txt)
            segment = travail / f"seg_{i:03d}.mp4"
            args = ["-y", "-hide_banner", "-loglevel", "error"]
            if img and img.exists():
                args += ["-i", str(img)]
            else:
                palette = scenes.PALETTES.get(
                    (sc.get("decor") or {}).get("palette", "nuit"),
                    scenes.PALETTES["nuit"])
                fond = (f"gradients=s={W}x{H}"
                        f":c0=0x{palette['ciel2'][1:]}:c1=0x{palette['ciel1'][1:]}"
                        f":x0=0:y0=0:x1=0:y1={H}:d={duree:.2f}:r={FPS}")
                args += ["-f", "lavfi", "-t", f"{duree:.2f}", "-i", fond]
            if audio and narrations[i] is not None:
                args += ["-i", str(narrations[i])]
            args += ["-filter_complex", f"[0:v]{filtres}[v]", "-map", "[v]"]
            if audio and narrations[i] is not None:
                args += ["-map", "1:a", "-c:a", "aac", "-af", "apad"]
            args += ["-t", f"{duree:.2f}", "-r", str(FPS), "-c:v", "libx264",
                     "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "21", str(segment)]
            await _lancer(ffmpeg, args)
            segments.append(segment)
            await publier({"type": "export", "mission": mission_id, "format": format_,
                           "statut": "encours", "fait": i + 1, "total": total, "audio": audio})
        liste = travail / "liste.txt"
        liste.write_text("".join(f"file '{seg.name}'\n" for seg in segments), encoding="utf-8")
        film = dossier / f"film_{format_}.mp4"
        await _lancer(ffmpeg, ["-y", "-hide_banner", "-loglevel", "error",
                               "-f", "concat", "-safe", "0", "-i", str(liste),
                               "-c", "copy", "-movflags", "+faststart", str(film)])
    finally:
        shutil.rmtree(travail, ignore_errors=True)
    if not film.exists():
        raise RuntimeError("le film n'a pas été produit")
    return film

@echo off
setlocal
title STAR-IA - installation et lancement
cd /d "%~dp0"

set "PS_CHECK=JABqAD0ARwBlAHQALQBDAG8AbgB0AGUAbgB0ACAAJwBzAHQAYQByAC0AaQBhAC0AYwBvAG0AbQBpAHQALgBqAHMAbwBuACcAIAAtAFIAYQB3ACAAfAAgAEMAbwBuAHYAZQByAHQARgByAG8AbQAtAEoAcwBvAG4AOwAgACQAZAA9AFsARABhAHQAZQBUAGkAbQBlAF0AOgA6AFAAYQByAHMAZQAoACQAagAuAGMAbwBtAG0AaQB0AC4AYwBvAG0AbQBpAHQAdABlAHIALgBkAGEAdABlACkALgBUAG8AVQBuAGkAdgBlAHIAcwBhAGwAVABpAG0AZQAoACkAOwAgACQAcwB0AGEAbQBwAD0AJwAuAHMAdABhAHIALQBpAGEALQBjAG8AbQBtAGkAdAAtAGQAYQB0AGUAJwA7ACAAaQBmACAAKABUAGUAcwB0AC0AUABhAHQAaAAgACQAcwB0AGEAbQBwACkAIAB7ACAAJABsAD0AWwBEAGEAdABlAFQAaQBtAGUAXQA6ADoAUABhAHIAcwBlACgAKABHAGUAdAAtAEMAbwBuAHQAZQBuAHQAIAAkAHMAdABhAG0AcAAgAC0AUgBhAHcAKQAuAFQAcgBpAG0AKAApACkALgBUAG8AVQBuAGkAdgBlAHIAcwBhAGwAVABpAG0AZQAoACkAIAB9ACAAZQBsAHMAZQAgAHsAIAAkAGwAPQBbAEQAYQB0AGUAVABpAG0AZQBdADoAOgBTAHAAZQBjAGkAZgB5AEsAaQBuAGQAKABbAEQAYQB0AGUAVABpAG0AZQBdADoAOgBNAGkAbgBWAGEAbAB1AGUALABbAEQAYQB0AGUAVABpAG0AZQBLAGkAbgBkAF0AOgA6AFUAdABjACkAIAB9ADsAIABpAGYAIAAoACQAZAAgAC0AbABlACAAJABsACkAIAB7ACAAJwBKAE8AVQBSACcAIAB9ACAAZQBsAHMAZQAgAHsAIAAnAE0AQQBKACcAIAB9AA=="
set "PS_WRITE=JABqAD0ARwBlAHQALQBDAG8AbgB0AGUAbgB0ACAAJwBzAHQAYQByAC0AaQBhAC0AYwBvAG0AbQBpAHQALgBqAHMAbwBuACcAIAAtAFIAYQB3ACAAfAAgAEMAbwBuAHYAZQByAHQARgByAG8AbQAtAEoAcwBvAG4AOwAgAFMAZQB0AC0AQwBvAG4AdABlAG4AdAAgAC0AUABhAHQAaAAgACcALgBzAHQAYQByAC0AaQBhAC0AYwBvAG0AbQBpAHQALQBkAGEAdABlACcAIAAtAFYAYQBsAHUAZQAgACQAagAuAGMAbwBtAG0AaQB0AC4AYwBvAG0AbQBpAHQAdABlAHIALgBkAGEAdABlACAALQBOAG8ATgBlAHcAbABpAG4AZQA="

echo.
echo  ============================================
echo   STAR-IA - installation complete Windows
echo   Tout s'installe DANS CE DOSSIER : %~dp0
echo  ============================================
echo.

where curl >nul 2>nul
if errorlevel 1 (
  echo [X] curl.exe introuvable. Utilise Windows 10 1803 ou superieur.
  pause & exit /b 1
)
where tar >nul 2>nul
if errorlevel 1 (
  echo [X] tar.exe introuvable. Utilise Windows 10 1803 ou superieur.
  pause & exit /b 1
)

set "PYTHON=python"
where python >nul 2>nul
if errorlevel 1 (
  where py >nul 2>nul
  if not errorlevel 1 set "PYTHON=py -3"
)

if "%PYTHON%"=="python" (
  where python >nul 2>nul
  if errorlevel 1 (
    where winget >nul 2>nul
    if not errorlevel 1 (
      echo [*] Python absent : installation via Winget...
      winget install --id Python.Python.3.12 -e --accept-source-agreements --accept-package-agreements >nul
      where python >nul 2>nul
      if not errorlevel 1 set "PYTHON=python"
      if "%PYTHON%"=="python" (
        where py >nul 2>nul
        if not errorlevel 1 set "PYTHON=py -3"
      )
    )
  )
)

where python >nul 2>nul
if errorlevel 1 (
  where py >nul 2>nul
  if errorlevel 1 (
    echo [X] Python 3.10+ est necessaire.
    echo     Installe-le depuis https://www.python.org/downloads/ en cochant Add python.exe to PATH.
    pause & exit /b 1
  )
  set "PYTHON=py -3"
)

echo [*] Dossier d'installation : %CD%
set "REMOTE_OK=0"
del /q star-ia-commit.json >nul 2>nul
curl -L -sS --fail -H "Accept: application/vnd.github+json" -H "User-Agent: STAR-IA" -o star-ia-commit.json https://api.github.com/repos/LaurentVoanhcool/voanhglobalism/commits/main
if not errorlevel 1 set "REMOTE_OK=1"

if exist "server\main.py" goto :mise_a_jour
goto :installation

:mise_a_jour
echo [*] Installation existante detectee. Verification de la date du dernier commit...
set "ETAT_MAJ=MAJ"
if "%REMOTE_OK%"=="1" (
  for /f "delims=" %%R in ('powershell -NoProfile -EncodedCommand %PS_CHECK%') do set "ETAT_MAJ=%%R"
)
if "%ETAT_MAJ%"=="JOUR" (
  echo [*] Code deja a jour selon la date du dernier commit.
  del /q star-ia-commit.json >nul 2>nul
  goto :verifier_deps
)
echo [*] Telechargement de la version distante...
curl -L -sS --fail -o star-ia.zip https://github.com/LaurentVoanhcool/voanhglobalism/archive/refs/heads/main.zip
if errorlevel 1 goto :horsligne
if exist "voanhglobalism-main" rmdir /s /q "voanhglobalism-main"
tar -xf star-ia.zip 2>nul
if not exist "voanhglobalism-main\server\main.py" goto :horsligne
echo [*] Mise a jour du code sans effacer .venv, media et les cles...
xcopy /e /i /y "voanhglobalism-main\server" "server" >nul
xcopy /e /i /y "voanhglobalism-main\web" "web" >nul
copy /y "voanhglobalism-main\requirements.txt" "requirements.txt" >nul
if exist "voanhglobalism-main\cles.exemple.json" copy /y "voanhglobalism-main\cles.exemple.json" "cles.exemple.json" >nul
if exist "voanhglobalism-main\README.md" copy /y "voanhglobalism-main\README.md" "README.md" >nul
if "%REMOTE_OK%"=="1" powershell -NoProfile -EncodedCommand %PS_WRITE% >nul
rmdir /s /q "voanhglobalism-main"
del /q star-ia.zip star-ia-commit.json >nul 2>nul
goto :verifier_deps

:installation
echo [*] Telechargement de la derniere version du projet...
curl -L -sS --fail -o star-ia.zip https://github.com/LaurentVoanhcool/voanhglobalism/archive/refs/heads/main.zip
if errorlevel 1 goto :horsligne
if exist "voanhglobalism-main" rmdir /s /q "voanhglobalism-main"
tar -xf star-ia.zip 2>nul
if not exist "voanhglobalism-main\server\main.py" goto :horsligne
xcopy /e /i /y "voanhglobalism-main\*" "." >nul
if "%REMOTE_OK%"=="1" powershell -NoProfile -EncodedCommand %PS_WRITE% >nul
rmdir /s /q "voanhglobalism-main"
del /q star-ia.zip star-ia-commit.json >nul 2>nul
goto :verifier_deps

:horsligne
del /q star-ia.zip star-ia-commit.json >nul 2>nul
if exist "server\main.py" (
  echo [!] Internet indisponible : utilisation de la version deja installee.
  goto :verifier_deps
)
echo [X] Telechargement impossible et aucune installation existante.
pause & exit /b 1

:verifier_deps
if not exist ".venv" (
  echo [*] Creation de l'environnement Python...
  %PYTHON% -m venv .venv
  if errorlevel 1 (
    echo [X] Impossible de creer l'environnement Python.
    pause & exit /b 1
  )
) else (
  echo [*] Environnement Python existant.
)

".venv\Scripts\python.exe" -c "import hashlib,importlib.util,pathlib,sys; p=pathlib.Path('requirements.txt'); s=pathlib.Path('.venv/requirements.sha256'); h=hashlib.sha256(p.read_bytes()).hexdigest(); deps=all(importlib.util.find_spec(x) for x in ('fastapi','uvicorn','httpx','pydantic')); sys.exit(0 if s.exists() and s.read_text().strip()==h and deps else 1)" >nul 2>nul
if not errorlevel 1 goto :deps_ok

echo [*] Verification ou installation des dependances...
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
".venv\Scripts\python.exe" -m pip install -r requirements.txt --quiet
if errorlevel 1 (
  echo [X] Echec de l'installation des dependances.
  pause & exit /b 1
)
".venv\Scripts\python.exe" -c "import hashlib,pathlib; pathlib.Path('.venv/requirements.sha256').write_text(hashlib.sha256(pathlib.Path('requirements.txt').read_bytes()).hexdigest(),encoding='utf-8')"

:deps_ok
echo [*] Dependances deja a jour.

set "FFBIN=%LOCALAPPDATA%\STAR-IA\ffmpeg\bin"
if exist "%FFBIN%\ffmpeg.exe" goto :ffmpeg_ok
where ffmpeg >nul 2>nul
if not errorlevel 1 goto :ffmpeg_ok

echo [*] ffmpeg absent : telechargement pour l'export MP4...
curl -L -sS --fail -o ffmpeg.zip https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip
if errorlevel 1 goto :ffmpeg_winget
if exist "%LOCALAPPDATA%\STAR-IA\ffmpeg" rmdir /s /q "%LOCALAPPDATA%\STAR-IA\ffmpeg"
powershell -NoProfile -Command "Expand-Archive -Force 'ffmpeg.zip' '%LOCALAPPDATA%\STAR-IA\ffmpeg-dl'" >nul
if errorlevel 1 goto :ffmpeg_winget
for /d %%D in ("%LOCALAPPDATA%\STAR-IA\ffmpeg-dl\ffmpeg-*") do (
  robocopy "%%D\bin" "%FFBIN%" /e /nfl /ndl /njh /njs >nul
)
rmdir /s /q "%LOCALAPPDATA%\STAR-IA\ffmpeg-dl" >nul 2>nul
del /q ffmpeg.zip >nul 2>nul
if exist "%FFBIN%\ffmpeg.exe" goto :ffmpeg_ok

:ffmpeg_winget
del /q ffmpeg.zip >nul 2>nul
where winget >nul 2>nul
if not errorlevel 1 (
  winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements >nul
)
if exist "%FFBIN%\ffmpeg.exe" goto :ffmpeg_ok
echo [!] ffmpeg non installe : l'animation reste disponible, l'export MP4 sera refuse.
goto :lancement

:ffmpeg_ok
if exist "%FFBIN%\ffmpeg.exe" set "PATH=%FFBIN%;%PATH%"
echo [*] ffmpeg pret pour l'export MP4.

:lancement
echo.
echo  ============================================
echo   STAR-IA pret : http://127.0.0.1:7891
echo   Ferme cette fenetre pour arreter le serveur.
echo  ============================================
echo.
start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:7891"
".venv\Scripts\python.exe" -m uvicorn server.main:app --host 127.0.0.1 --port 7891
pause

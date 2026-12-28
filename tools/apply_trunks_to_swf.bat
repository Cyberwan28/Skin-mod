@echo off
REM ============================================================
REM  Remplacement AUTOMATIQUE des shapes du skin de base par
REM  les SVG Trunks (dossier TrunksVal), via la CLI JPEXS FFDec.
REM
REM  Usage :
REM    - glisser-deposer le SWF de base sur ce .bat, ou
REM    - renommer le SWF en "skin_base.swf" a la racine du repo
REM      puis double-cliquer ce .bat, ou
REM    - indiquer FFDEC_CMD si ffdec est ailleurs, ex. :
REM        set FFDEC_CMD=C:\chemin\ffdec-cli.exe
REM ============================================================
setlocal EnableDelayedExpansion
chcp 65001 >nul

set "ROOT=%~dp0.."
set "SHAPES=%ROOT%\TrunksVal"

REM --- 1. Trouver le SWF d'entree -----------------------------------
set "IN=%~1"
if not defined IN if exist "%ROOT%\skin_base.swf" set "IN=%ROOT%\skin_base.swf"
if not defined IN (
    set /p "IN=Chemin du SWF du skin de base : "
)
if not defined IN (
    echo [ERREUR] Aucun SWF indique. Glisse le SWF sur ce .bat ou nomme-le skin_base.swf a la racine du repo.
    pause
    exit /b 1
)
if not exist "%IN%" (
    echo [ERREUR] SWF introuvable : %IN%
    pause
    exit /b 1
)

REM --- 2. Trouver FFDec ----------------------------------------------
set "FFDEC_CMD="
if defined FFDEC_CMD if not exist "%FFDEC_CMD%" set "FFDEC_CMD="
if not defined FFDEC_CMD if exist "%ROOT%\ffdec\ffdec-cli.exe" set "FFDEC_CMD=%ROOT%\ffdec\ffdec-cli.exe"
if not defined FFDEC_CMD if exist "%ROOT%\ffdec-cli.exe" set "FFDEC_CMD=%ROOT%\ffdec-cli.exe"
if not defined FFDEC_CMD if exist "%ProgramFiles%\JPEXS Free Flash Decompiler\ffdec-cli.exe" set "FFDEC_CMD=%ProgramFiles%\JPEXS Free Flash Decompiler\ffdec-cli.exe"
if not defined FFDEC_CMD (
    for %%C in (ffdec-cli.exe ffdec-cli ffdec.bat ffdec.exe) do (
        if not defined FFDEC_CMD (
            for /f "delims=" %%P in ('where %%C 2^>nul') do if not defined FFDEC_CMD set "FFDEC_CMD=%%P"
        )
    )
)
set "FFDEC_JAR="
if not defined FFDEC_CMD (
    if exist "%ROOT%\ffdec.jar" set "FFDEC_JAR=%ROOT%\ffdec.jar"
    if exist "%ROOT%\ffdec\ffdec.jar" set "FFDEC_JAR=%ROOT%\ffdec\ffdec.jar"
    if exist "%ROOT%\lib\ffdec-cli.jar" set "FFDEC_JAR=%ROOT%\lib\ffdec-cli.jar"
)
if not defined FFDEC_CMD if not defined FFDEC_JAR (
    echo [ERREUR] FFDec introuvable.
    echo          Installe JPEXS Free Flash Decompiler :
    echo          https://github.com/jindrapetrik/jpexs-decompiler/releases
    echo          puis relance ce .bat ^(ou definis FFDEC_CMD vers ffdec-cli.exe^).
    pause
    exit /b 1
)

REM --- 3. Sortie : meme dossier que le SWF, suffixe _Trunks -----------
for %%F in ("%IN%") do (
    set "OUTDIR=%%~dpF"
    set "OUTNAME=%%~nF"
)
set "OUT=%OUTDIR%%OUTNAME%_Trunks.swf"
if /i "%IN%"=="%OUT%" (
    echo [ERREUR] La sortie ecrase l'entree, arret.
    pause
    exit /b 1
)

echo Entree : %IN%
echo Sortie : %OUT%
echo Shapes Trunks : %SHAPES%
echo.

REM --- 4. Remplacement en masse (une seule commande, les 80 shapes) ---
if defined FFDEC_JAR (
    java -jar "%FFDEC_JAR%" -importShapes "%IN%" "%OUT%" "%SHAPES%"
) else (
    "%FFDEC_CMD%" -importShapes "%IN%" "%OUT%" "%SHAPES%"
)
if errorlevel 1 (
    echo.
    echo [ERREUR] FFDec a echoue, voir les messages ci-dessus.
    pause
    exit /b 1
)
if not exist "%OUT%" (
    echo [ERREUR] Le SWF de sortie n'a pas ete cree.
    pause
    exit /b 1
)

echo.
echo ====================================================================
echo  OK : %OUT%
echo  Verifie dans la sortie ci-dessus : "80 shapes successfully imported"
echo  Si le nombre est plus petit, les numeros du SWF ne correspondent
echo  pas a ceux de TrunksVal : garde le log et envoie-le moi.
echo ====================================================================
pause
endlocal

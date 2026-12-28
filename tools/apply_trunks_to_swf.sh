#!/usr/bin/env bash
# ============================================================
#  Remplacement AUTOMATIQUE des shapes du skin de base par
#  les SVG Trunks (dossier TrunksVal), via la CLI JPEXS FFDec.
#
#  Usage :
#    ./tools/apply_trunks_to_swf.sh [skin_base.swf]
#    (a defaut : ./skin_base.swf a la racine du repo)
#    FFDec est cherche dans le PATH, dans ./ffdec/, ou via
#    la variable FFDEC_CMD (chemin vers ffdec-cli / ffdec.sh).
#  Sortie : <nom_du_swf>_Trunks.swf a cote du fichier d'entree.
# ============================================================
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SHAPES="$ROOT/TrunksVal"

IN="${1:-}"
if [ -z "$IN" ] && [ -f "$ROOT/skin_base.swf" ]; then
    IN="$ROOT/skin_base.swf"
fi
if [ -z "$IN" ] || [ ! -f "$IN" ]; then
    echo "[ERREUR] SWF d'entree introuvable." >&2
    echo "         Usage : $0 /chemin/skin_base.swf" >&2
    echo "         ou renomme le SWF en skin_base.swf a la racine du repo." >&2
    exit 1
fi
# Chemin absolu de l'entree (pour que OUT soit a cote, quel que soit le cwd)
IN_DIR="$(cd "$(dirname "$IN")" && pwd)"
IN_NAME="$(basename "$IN")"
IN="$IN_DIR/$IN_NAME"
case "$IN_NAME" in
    *.swf|*.SWF) STEM="${IN_NAME%.*}" ;;
    *)           STEM="$IN_NAME" ;;
esac
OUT="$IN_DIR/${STEM}_Trunks.swf"
if [ "$IN" = "$OUT" ]; then
    echo "[ERREUR] La sortie ecrase l'entree, arret." >&2
    exit 1
fi

# --- Trouver FFDec ---------------------------------------------------
FFDEC_CMD="${FFDEC_CMD:-}"
if [ -z "$FFDEC_CMD" ]; then
    for cand in ffdec-cli ffdec ffdec.sh; do
        if command -v "$cand" >/dev/null 2>&1; then
            FFDEC_CMD="$(command -v "$cand")"
            break
        fi
    done
fi
if [ -z "$FFDEC_CMD" ]; then
    for cand in "$ROOT/ffdec/ffdec-cli" "$ROOT/ffdec/ffdec.sh" "$ROOT/ffdec-cli" "$ROOT/ffdec.sh"; do
        if [ -x "$cand" ]; then
            FFDEC_CMD="$cand"
            break
        fi
    done
fi
FFDEC_JAR=""
if [ -z "$FFDEC_CMD" ]; then
    for cand in "$ROOT/ffdec.jar" "$ROOT/ffdec/ffdec.jar" "$ROOT/lib/ffdec-cli.jar"; do
        if [ -f "$cand" ]; then
            FFDEC_JAR="$cand"
            break
        fi
    done
fi
if [ -z "$FFDEC_CMD" ] && [ -z "$FFDEC_JAR" ]; then
    echo "[ERREUR] FFDec introuvable." >&2
    echo "         Installe JPEXS Free Flash Decompiler :" >&2
    echo "         https://github.com/jindrapetrik/jpexs-decompiler/releases" >&2
    echo "         puis relance ce script (ou exporte FFDEC_CMD=/chemin/ffdec-cli)." >&2
    exit 1
fi

echo "Entree : $IN"
echo "Sortie : $OUT"
echo "Shapes Trunks : $SHAPES"
echo

# --- Remplacement en masse (une seule commande, les 80 shapes) -------
if [ -n "$FFDEC_JAR" ]; then
    java -jar "$FFDEC_JAR" -importShapes "$IN" "$OUT" "$SHAPES"
else
    "$FFDEC_CMD" -importShapes "$IN" "$OUT" "$SHAPES"
fi

if [ ! -s "$OUT" ]; then
    echo "[ERREUR] Le SWF de sortie n'a pas ete cree." >&2
    exit 1
fi

echo
echo "===================================================================="
echo " OK : $OUT"
echo " Verifie dans la sortie ci-dessus : \"80 shapes successfully imported\""
echo " Si le nombre est plus petit, les numeros du SWF ne correspondent"
echo " pas a ceux de TrunksVal : garde le log et envoie-le moi."
echo "===================================================================="

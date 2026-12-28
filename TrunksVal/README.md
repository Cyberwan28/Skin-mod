# Mod Trunks pour Val — basé sur TechnoNinja

80 fichiers SVG (`1.svg` … `2547.svg`) : **mêmes noms et mêmes dimensions
(`width`/`height`) que les fichiers de `../TechnoNinja/`**, dessinés en
Trunks de Dragon Ball Z.

## Couleur utilisée (une seule)

La **1ʳᵉ couleur en haut à gauche** de `../trunks assets inspi.png` :
cheveux lilas, veste violette (logo Capsule Corp), sangle bleue,
t-shirt et pantalon noirs, gants noirs, bottes dorées, peau hâlée,
yeux cyan.

Pour l'épée, la lame **argentée encadrée à gauche** de
`../trunks sword asset inspi.png` : lame argent/bleu clair, garde noire,
poignée marron, pommeau argent. La version « chargée » (`49.svg`) garde
une aura, mais bleue au lieu du rose synthwave du mod source.

> Le mod source (`../Trunks inspi/`) est en version *synthwave*
> (rose néon `#ff28b3`, cyan néon `#5befff`, manches bleu pervenche).
> Ces couleurs ont été supprimées — vérifié : elles n'apparaissent
> dans aucun des 80 fichiers générés.

## D'où vient le dessin ?

Les pièces de `../TechnoNinja/` et de `../Trunks inspi/` sont les mêmes
poses de Val (même personnage, même ordre d'export), mais le mod Trunks
source est basé sur un **autre skin** (Synthwave Val) : numéros et cadres
différents. Chaque pièce Trunks a donc été recadrée dans le cadre exact
de la pièce TechnoNinja correspondante, avec une **échelle uniforme**
(même facteur en X et en Y : les proportions du dessin d'origine sont
préservées, aucun étirement) et un centrage dans le cadre — le contenu
ne déborde jamais, il peut laisser de petites marges transparentes
quand les proportions diffèrent.

> Correction v1.1.1 : la première version appliquait une échelle X et Y
> indépendantes pour « remplir » le cadre — le personnage assemblé en
> jeu apparaissait étiré verticalement (facteurs jusqu'à 1,57 sur le
> torse, vu dans `../mod result.png`). L'échelle uniforme corrige ce
> défaut.

Le détail pièce par pièce est dans [`mapping.csv`](mapping.csv).

Cas particuliers :

| Fichier TechnoNinja | Traitement |
|---|---|
| `1880.svg`, `1922.svg`, `1962.svg` | Correspondent à `Trunks inspi/1668.svg`, `1704.svg`, `1740.svg` (manches) |
| `2028.svg` → `2380.svg` | Décalage d'un cran après les pièces FX du mod source (voir ci-dessous) |
| `2485.svg` | Correspond à `Trunks inspi/2198.svg` (pointe de chaussure) |
| `2513.svg`, `2514.svg`, `2547.svg` | Mains nues : pas d'équivalent dans le mod Trunks source → pièce TechnoNinja recolorée (peau Trunks, manche de veste violette) |
| `2546.svg` | Grille FX invisible (1220.6 × 506.55) : copie conforme de TechnoNinja |

Pièces du mod source **sans équivalent TechnoNinja** (ignorées, elles
n'ont pas d'emplacement dans le skin de base) :
`Trunks inspi/1655.svg` (minuscule point rose) et
`Trunks inspi/1741.svg` (croissant FX).

## Régénérer

```bash
python3 tools/build_trunks_val.py   # depuis la racine du repo
```

Le script (`tools/build_trunks_val.py`) contient la correspondance
complète et les règles de palette ; modifie-le pour changer une couleur.

## Utilisation

Remplace les shapes du skin TechnoNinja par ces SVG dans ton outil de
modding : les noms et les dimensions étant identiques à l'original,
l'alignement des sprites d'origine est conservé.

### Remplacement automatique dans le SWF (outil Python, recommandé)

[`../tools/replace_shapes_in_swf.py`](../tools/replace_shapes_in_swf.py)
réécrit le SWF directement (bibliothèque standard Python uniquement,
ni FFDec ni Java requis) : chaque `<numero>.svg` remplace le
DefineShape du même numéro, **pivot et bornes d'origine conservés**,
les autres tags sont recopiés octet par octet, et le fichier produit
est relu et décodé en vérification finale.

```bash
python3 tools/replace_shapes_in_swf.py Gfx_TechnoNinja.swf TrunksVal Gfx_TechnoNinja_Trunks.swf
# (depuis la racine du repo ; tout autre SWF peut être passé en entrée)
```

Le résultat déjà généré est commité à la racine du repo :
[`../Gfx_TechnoNinja_Trunks.swf`](../Gfx_TechnoNinja_Trunks.swf).

> **76 shapes sur 80** dans `Gfx_TechnoNinja.swf` : les numéros
> `2513`, `2514`, `2546`, `2547` n'existent pas dans ce fichier
> (vérifié : tags de premier niveau, sprites imbriqués et gros tag
> binaire — aucune trace). Ces 4 pièces (mains nues + grille FX)
> viennent sans doute d'un autre fichier Gfx du jeu : si tu nous le
> fournis, le même outil les remplacera aussi.
>
> Validation effectuée sur le SWF généré : 2429 tags inchangés à
> l'octet près, exactement les 76 shapes attendues modifiées ;
> couverture géométrique relue par un décodeur indépendant comparée
> au rendu des SVG (IoU médian 0,999) ; couleurs unies et matrices
> de dégradés vérifiés numériquement.

⚠️ **Teste en jeu avec une copie de sauvegarde de
`Gfx_TechnoNinja.swf`** tant que tu n'as pas vérifié le résultat
dans Brawlhalla.

### Alternative : FFDec CLI (bulk)

Pas besoin de remplacer les shapes à la main non plus : FFDec a une
commande d'import en masse qui associe chaque fichier `<numero>.svg`
au shape du même numéro dans le SWF. Les lanceurs sont dans
`../tools/` :

1. Installe **JPEXS Free Flash Decompiler** :
   https://github.com/jindrapetrik/jpexs-decompiler/releases
   (Windows : dézippe-le, ou installe-le ; il faut `ffdec-cli.exe` dans
   le PATH, dans `./ffdec/`, ou `FFDEC_CMD` défini vers l'exécutable)
2. Mets le SWF du skin de base à la racine du repo sous le nom
   `skin_base.swf` (garde une copie de l'original !), **ou** glisse-dépose
   le SWF directement sur le `.bat`
3. Lance :
   - Windows : `tools\apply_trunks_to_swf.bat` (ou glisser-déposer le SWF dessus)
   - Linux/macOS : `./tools/apply_trunks_to_swf.sh [skin_base.swf]`
4. Ça produit `<nom>_Trunks.swf` à côté du fichier d'entrée, via :
   `ffdec -importShapes <skin_base.swf> <sortie> TrunksVal`

⚠️ Dans la sortie de FFDec, vérifie **`76 shapes successfully imported`**
pour `Gfx_TechnoNinja.swf` (les 4 numéros absents du fichier : voir
ci-dessus). Si le nombre est encore plus petit, c'est que les numéros
de shapes de TON SWF ne correspondent pas à ceux de `TechnoNinja/` :
exporte les shapes du
SWF (`ffdec-cli -export shape <dossier_export> <skin_base.swf>`, les
fichiers seront dans `<dossier_export>/shapes/`) et compare leurs noms
à `mapping.csv`, puis garde le log pour debug.

⚠️ Comme le dessin Trunks vient d'un autre skin de base, quelques pièces
peuvent demander un ajustement visuel en jeu (surtout tête/cheveux) —
les dimensions des fichiers, elles, sont strictement identiques.

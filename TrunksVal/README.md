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
différents. Chaque pièce Trunks a donc été recadrée à l'échelle du cadre
exact de la pièce TechnoNinja correspondante (le contenu visible remplit
le nouveau cadre, sans déborder).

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
modding (ex. FFDec / import de shape) : les noms et les dimensions étant
identiques à l'original, l'alignement des sprites d'origine est conservé.

⚠️ Comme le dessin Trunks vient d'un autre skin de base, quelques pièces
peuvent demander un ajustement visuel en jeu (surtout tête/cheveux) —
les dimensions des fichiers, elles, sont strictement identiques.

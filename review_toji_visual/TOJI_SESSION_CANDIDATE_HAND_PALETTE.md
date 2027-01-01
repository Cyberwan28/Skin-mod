# Toji — diagnostic de palette des mains/gants

## Fichier

`Gfx_TechnoNinja_Toji_session_CANDIDATE_HAND_PALETTE.swf`

**Statut : CANDIDAT DE DIAGNOSTIC — NON VALIDÉ EN JEU — NE PAS INSTALLER.**

Ce fichier est distinct des candidats `CANDIDATE`, `FIXED` et
`BASE_HANDS_MOUTH` déjà publiés. Il ne remplace aucun de ces fichiers et ne
valide ni le rig complet, ni les animations, ni l'installation, ni l'absence de
crash en jeu.

## Construction

- entrée : `Gfx_TechnoNinja_Toji_session_CANDIDATE_BASE_HANDS_MOUTH.swf` ;
- 36 shapes `TechNinja` de mains/gants recolorées, sans réencodage des contours ;
- 380 références de couleur inspectées, 314 octets de couleur RGB modifiés ;
- les variantes `ScubaGear`, `Synth` et `NutCrackNinja` ne sont pas incluses ;
- les sprites, les timelines, les placements et les quatre avant-bras restaurés
  `178`, `210`, `242`, `274` sont inchangés ;
- la shape de bouche `2528` est inchangée ;
- les shapes JJK clonées `2524–2527` ne sont pas référencées dans ce diagnostic
  publié et ne sont pas utilisées comme source de mains.

Le palette conserve la structure mécanique existante, y compris le disque et
l'emblème. **C'est un test de recolorisation, pas la reproduction exacte de
l'art de référence Toji.** Les contours, les bornes et les autres octets des
shapes sont conservés.

## Empreintes

- entrée : `01cdcce1f35526042ed6cab029a0293ea219019384f3a320fff6418e23ab20d1`
- nouveau diagnostic : `2169178a4d8258ce966e1fd0655a2f0632496cfc741b1d864f4d603afeadf6c0`
- taille : 1 956 704 octets
- 2 542 tags et 1 318 shapes relus ; aucun ID dupliqué ni référence manquante.

## Contrôles

- les 36 payloads de shapes correspondent au test de palette déjà rendu ;
- 37 sprites de mains/gants + la bouche : 38/38 chargés par Ruffle, zéro erreur ;
- SWF complet : `loaded:true`, zéro erreur console/page ;
- comparaison pixel par pixel de la bouche entre l'entrée et le nouveau fichier :
  **0 différence** ;
- les aperçus isolés ne valident pas le rig, les animations ou l'installation.

Planches :

- `session-previews/hand_palette_gloves.png` ;
- `session-previews/hand_palette_mouth_unchanged.png`.

Le script reproductible est `tools/patch_toji_hand_palette.py`. Le rapport
machine détaillé est `toji_session_candidate_hand_palette.json`.

# Toji — mains couleur peau, sans avant-bras gris

## Fichier

`Gfx_TechnoNinja_Toji_session_CANDIDATE_SKIN_NO_GRAY_FOREARMS.swf`

**Statut : CANDIDAT DE DIAGNOSTIC — NON VALIDÉ EN JEU — NE PAS INSTALLER.**

Ce fichier est distinct du diagnostic `HAND_PALETTE` et des candidats
précédents. Il ne valide ni le rig complet, ni les animations, ni
l'installation, ni l'absence de crash en jeu.

## Demande appliquée

- les 33 shapes de mains restantes utilisent maintenant des teintes de peau
  (`#f8c394`, `#a27974`, `#eed0b8`) ;
- les contours noirs et la géométrie sont conservés ;
- les sept shapes d'avant-bras gris `177`, `209`, `241`, `273`, `1880`, `1922`
  et `1962` sont masquées visuellement ;
- les huit références `PlaceObject` correspondantes pointent vers de nouvelles
  shapes vides `2536–2542`, avec les mêmes bornes que les shapes d'origine ;
- les definitions d'origine et les timelines sont conservées : seuls les
  character IDs de ces huit placements sont substitués.

## Empreintes et structure

- entrée : `2169178a4d8258ce966e1fd0655a2f0632496cfc741b1d864f4d603afeadf6c0`
- nouveau diagnostic : `412d3526a2c7f42041660689aaab10250ae29e38a7e6773a72911caefde44f12`
- taille : 1 956 709 octets
- 2 549 tags et 1 325 shapes relus ; aucun ID dupliqué ni référence manquante.

## Contrôles

- 69 couleurs de wraps/disques sombres converties en ombre de peau ;
- 42 aperçus isolés chargés par Ruffle sans erreur ;
- les huit sprites d'avant-bras masqués produisent chacun un fond uniforme,
  sans pixels de la shape grisée ;
- SWF complet : `loaded:true`, zéro erreur console/page ;
- bouche inchangée : **0 différence pixel par pixel** avec l'entrée ;
- reconstruction reproductible avec la même empreinte SHA-256.

Planches :

- `session-previews/skin_no_gray_hands.png` ;
- `session-previews/skin_no_gray_masked_forearms.png` ;
- `session-previews/skin_no_gray_mouth_unchanged.png`.

Le script reproductible est `tools/patch_toji_skin_no_gray_forearms.py`. Le
rapport machine détaillé est `toji_session_candidate_skin_no_gray_forearms.json`.

Les aperçus isolés ne valident pas le rig, les animations ou l'installation.

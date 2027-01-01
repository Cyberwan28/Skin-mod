# Toji — gants de la référence

## Fichier

`Gfx_TechnoNinja_Toji_session_CANDIDATE_REFERENCE_GLOVES_DO_NOT_INSTALL.swf`

**Statut : CANDIDAT DE DIAGNOSTIC — NON VALIDÉ EN JEU — NE PAS INSTALLER.**

Ce candidat remplace les mains recolorées par les gant(s) de la planche de
référence : main ouverte avec bandage, poing compact et poing avec longs
bandages. Il ne valide ni le rig complet, ni les animations, ni
l'installation, ni l'absence de crash en jeu.

## Empreintes

- entrée `SKIN_NO_GRAY_FOREARMS` : `412d3526a2c7f42041660689aaab10250ae29e38a7e6773a72911caefde44f12`
- référence `reference-toji.png` : `0e1d65a7882d6830132d0075b8de08bced8db89e2dc02b820c46aca20b073050`
- nouveau diagnostic : `68cae173896c87cc39769c565bc974cb2d83899da320918ce115a116f6401502`
- taille : 2 104 181 octets

## Construction

- 33 shapes de mains remplacées par des remplissages bitmap RGBA transparents ;
- cinq variantes bitmap : ouverte, poing compact et poing long, avec rotations ;
- les bornes et les pivots des shapes d'origine sont conservés ;
- les timelines des sprites sont conservées ;
- les sept shapes grises d'avant-bras restent présentes mais ne sont plus
  référencées ; les huit masques vides `2536–2542` sont conservés ;
- la bouche `2528` est inchangée.

Le builder reproductible est `tools/patch_toji_reference_gloves.py`. Le rapport
machine détaillé est `toji_session_candidate_reference_gloves.json`.

## Contrôles

- 2 554 tags et 1 325 shapes relus ; aucun ID dupliqué ni référence manquante ;
- les cinq bitmap Lossless2 font l'objet d'un aller-retour avec les dimensions
  attendues ;
- 42 aperçus isolés chargés par Ruffle sans erreur ;
- les huit aperçus d'avant-bras masqués sont uniformes `(128,128,128)` ;
- SWF complet : `loaded:true`, zéro erreur console/page ;
- bouche : **0 différence pixel par pixel** avec le candidat précédent ;
- reconstruction reproductible avec la même empreinte SHA-256.

Planches :

- `session-previews/reference_gloves_hands.png` ;
- `session-previews/reference_gloves_masked_forearms.png` ;
- `session-previews/reference_gloves_mouth_unchanged.png`.

Les aperçus isolés ne valident pas le rig, les animations ou l'installation.

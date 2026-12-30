# Toji — bases des mains et retouche de la bouche

## Fichier

`Gfx_TechnoNinja_Toji_session_CANDIDATE_BASE_HANDS_MOUTH.swf`

**Statut : DIAGNOSTIC — NON VALIDÉ EN JEU — NE PAS INSTALLER.**

Ce fichier est distinct du candidat original installé et du FIXED publié. Il
ne remplace aucun de ces fichiers et ne valide ni le rig complet, ni les
animations, ni le crash en jeu.

## Retouches demandées

- restauration des quatre sprites d’avant-bras de base `178`, `210`, `242`
  et `274` (`a_Forearm*`), à partir de `Gfx_TechnoNinja.swf` ;
- conservation du gant `1209 a_WeaponFistsOpen09_TechNinja`, déjà identique
  à la base ;
- dans le sprite `932 a_Mouth_TechNinja`, shape `2528`, attenuation légère
  de la petite marque sombre de droite et déplacement de **1 px vers la
  gauche**, sous la bouche.

La marque utilise maintenant une teinte locale `55,55,55` au lieu du noir.
Seul ce contour est déplacé/recoloré. Les autres contours de la bouche et
les tableaux de styles d’origine sont conservés ; une table locale ajoute la
teinte grise. Les arêtes du contour sont copiées bit pour bit.

Les 672 sprites dont le nom contient `Hand`, `Fist` ou `Forearm` sont
identiques à ceux de la base. Les autres tags du SWF sont copiés sans
modification, sauf le tag de la shape `2528`.

## Contrôles

- relecture du SWF : 2 542 tags et 1 318 shapes décodés ;
- aucun ID de définition dupliqué et aucune référence de character manquante ;
- un seul tag modifié par rapport à `BASE_HANDS` ;
- contrôle sans retouche : différence pixel par pixel **0** dans le rendu
  Ruffle isolé de la bouche ;
- Ruffle complet : `loaded:true`, zéro erreur console/page ;
- sprites isolés `932`, `274` et `1209` : chargés sans erreur ;
- aperçus avant/après et sprites restaurés dans `session-previews/`.

Le rendu complet Ruffle affiche surtout un fond gris et un bandeau : il ne
constitue pas une preuve visuelle du personnage dans Brawlhalla. Les
aperçus isolés ne valident pas non plus l’installation en jeu.

## Empreintes

- BASE_HANDS source : `363a3b17b8ebf768953d9648ef0d3962b644371869b3d327884265a7ff240075`
- nouveau diagnostic : `01cdcce1f35526042ed6cab029a0293ea219019384f3a320fff6418e23ab20d1`
- taille : 1 956 716 octets
- candidat original inchangé : `60cc7b6738731f3bdaa0fdd825db34403ecab249c2a4e06bcef1f31cec49f905`
- FIXED publié inchangé : `a4c161292ce139369b16851973454b9dfd9112e01fc55903e2091e268721e29a`

Le script reproductible est `tools/patch_toji_base_hands_mouth.py`. Le rapport
machine est `toji_session_candidate_base_hands_mouth.json`.

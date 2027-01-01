# Toji — candidat corrigé de collision d’ID

## Fichier

`Gfx_TechnoNinja_Toji_session_CANDIDATE_FIXED.swf`

**Statut : DIAGNOSTIC STRUCTUREL — NON VALIDÉ EN JEU — NE PAS INSTALLER.**

Cette version est une réparation du candidat précédent, pas une version finale
du skin et pas une preuve que le crash en jeu est résolu.

## Pourquoi cette réparation

Le test A/B de l’utilisateur a montré que le Toji d’origine ne crashait pas,
mais que le candidat crashait lorsqu’on choisissait Val pour voir son rendu.
L’inspection du SWF a trouvé une collision de character ID :

- le nouveau shape cloné `2498` (shape des cheveux) ;
- le sprite déjà présent `2498`, nommé `a_Foot1Bent_Mikey`.

Ruffle tolérait cette collision dans les tests isolés, mais le rig du jeu ne
doit pas être considéré comme validé avec deux définitions portant le même ID.

## Réparation effectuée

- le shape cloné `2498` a été réattribué à l’ID libre `2535` ;
- une seule référence `PlaceObject2` a été mise à jour, dans le sprite `981`
  (`a_Hair_TechNinja`) ;
- les données de dessin du shape sont inchangées octet par octet après son ID ;
- aucun gant, bandage, disque, emblème ou variant de gant n’a été modifié.

Le script reproductible est `tools/fix_toji_candidate_character_ids.py`.
Le rapport machine est `toji_session_candidate_fixed.json`.

## Contrôles effectués

- relecture du SWF produit ;
- `0` ID de définition dupliqué après réparation ;
- `0` référence de character manquante après réparation ;
- décodage des 37 shapes clonés et des 36 shapes v4.6 repris ;
- chargement du SWF complet dans Ruffle : `loaded:true`, zéro erreur console/page ;
- 37 SWF isolés correspondant aux sprites modifiés : 37/37 chargés, zéro erreur.

Ces contrôles ne valident **ni le rig complet, ni les animations, ni le crash en
jeu**. Le candidat reste donc à ne pas installer tant que l’utilisateur n’a pas
confirmé un test en jeu.

## Empreintes

Ancien candidat : `60cc7b6738731f3bdaa0fdd825db34403ecab249c2a4e06bcef1f31cec49f905`

Nouveau candidat corrigé : `a4c161292ce139369b16851973454b9dfd9112e01fc55903e2091e268721e29a`

Taille : 1 956 708 octets.

L’ancien candidat reste un diagnostic rejeté pour l’installation. Les essais
Black Light Fists/Unarmed restent séparés et `DO NOT INSTALL`.

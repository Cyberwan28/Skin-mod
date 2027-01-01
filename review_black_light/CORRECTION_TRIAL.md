# Black Light — essai current-base Sword

**Statut : trial de revue uniquement. Aucun fichier de jeu n'a été installé ou modifié. Aucune validation en jeu.**

> Note : cet archive est volontairement limitée au Sword. Un essai distinct `black-light-fists-unarmed-current-base-TRIAL.zip` a ensuite été produit pour les attaques de base Fists et Unarmed ; consulte `FISTS_UNARMED_TRIAL.md`. Les exclusions ci-dessous décrivent donc le périmètre de cette archive Sword, pas l'absence totale d'essai Fists/Unarmed.

## Archive

`downloads-work/black-light-sword-current-base-TRIAL.zip`

- SHA-256 du ZIP : `b584e0730c73fbfd27712d73bb02d472468d7fedf29d40b7e91327c8b071dc2d`
- SHA-256 du SWF produit : `270ba77b60633d75484b6fb292eff29ef5d8c9c1d7fe1f1300d0c19a8499ade2`
- Source inchangée : `Mod a faire/Fichiers du jeu de base/bones/Bones_Sword.swf`
- SHA-256 de la source : `eb6b781a702dc0996a5b7e43c88bd1b6de5c882e225de692d9be4c72a9fed407`

L'archive contient le SWF, la sélection, le README et le rapport de validation. Elle est distincte de l'ancien `TEST` et de l'ancien dry-run.

## Périmètre réellement appliqué

Neuf effets marqués `candidate` dans `review_black_light/approval_review.json` :

- `a_Swoosh1HR_AttackAirSidea`
- `a_Swoosh1HR_AttackRecoverFront`
- `a_Swoosh1HR_Combo3a`
- `a_Swoosh1HR_Combo3b`
- `a_Swoosh1HR_AttackDown2`
- `a_Swoosh1HR_AttackSideb`
- `a_Swoosh1HR_AttackSide`
- `a_Swoosh1HR_AttackAirSideb`
- `a_Swoosh1HR_AttackAirDown2b`

Cela représente **50 shapes current-base** et **208 enregistrements RGB assombris**. Les shapes 3622 et 3623 sont partagées par `AttackSide` et `AttackSideb`, qui sont toutes deux sélectionnées. Aucun utilisateur local d'une shape sélectionnée n'appartient à un effet non sélectionné.

Seuls les octets RGB des shapes sélectionnées sont changés. Les contours, la géométrie, les frames, les profondeurs, les matrices, les tags, les références et l'alpha sont conservés. Les effets marqués `review` ou `hold`, RainbowVal et les autres mods ne sont pas inclus.

## Contrôles techniques

- Les 2 787 tags et les 2 405 shapes du fichier relisent sans erreur de décodage.
- Aucune modification hors des enregistrements RGB sélectionnés.
- Aucun changement d'alpha, de géométrie, de style, de tag non-shape ou de shape non sélectionnée.
- Le ZIP passe `testzip()` et chaque membre relu est identique au fichier produit.

Ces contrôles sont structurels, **pas une validation visuelle en jeu**.

## Fists et Unarmed — hors de cette archive Sword

Les diagnostics initiaux ne trouvaient pas de correspondance locale assez sûre pour inclure Fists ou Unarmed dans le trial Sword de recoloration. Cette archive ne les contient donc toujours pas. Un essai séparé, fondé sur une allowlist explicite de noms `SymbolClass` et sur la recréation des définitions old manquantes, a ensuite été produit : voir `FISTS_UNARMED_TRIAL.md` et `fists_unarmed_validation.json`.

Cet essai distinct ne rend pas le trial Sword plus complet et ne constitue pas une validation que tous les effets du mod fonctionnent en jeu. Les sources et les effets non sélectionnés restent hors périmètre.

## Suite nécessaire

Tester sur une copie le nouvel archive Fists + Unarmed et vérifier le rendu ainsi que le chargement en jeu. Ne pas utiliser l'un ou l'autre trial comme preuve que le mod complet fonctionne sans cette validation.

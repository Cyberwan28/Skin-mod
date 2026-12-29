# Black Light — essai current-base Sword

**Statut : trial de revue uniquement. Aucun fichier de jeu n'a été installé ou modifié. Aucune validation en jeu.**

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

## Pourquoi Fists et Unarmed ne sont pas inclus

### Fists

La comparaison frame/depth avec le parseur complet ne trouve aucun sprite commun dont la source old soit sensiblement plus sombre que la base actuelle. Les sprites sombres propres à l'ancienne version ont des noms différentes (`MOD`, `ADD…`, anciens préfixes) et ne donnent pas de correspondance géométrique exacte suffisamment fiable pour une transplantation ou une recoloration sûre. Plusieurs noms du fichier actuel sont seulement des entrées `SymbolClass`, sans sprite local à patcher.

Aucun candidat Fists n'est donc affirmé corrigé. Une sélection explicite d'effets actuels reste nécessaire.

### Unarmed

La base actuelle contient 7 tags, **0 shape et 0 sprite local**, 343 noms `SymbolClass` et une `DefineBinaryData`. La source old contient 88 tags, 60 shapes et 21 sprites avec des identifiants incompatibles. Il n'existe donc pas de shape current-base à recolorer sans importer une structure ancienne. Le prototype de remappe n'est pas inclus.

## Suite nécessaire

Pour élargir l'essai, il faut soit des noms exacts d'effets Fists actuellement présents à approuver, soit une décision explicite sur une adaptation structurelle Unarmed distincte. Ne pas utiliser ce trial comme preuve que le mod complet fonctionne en jeu.

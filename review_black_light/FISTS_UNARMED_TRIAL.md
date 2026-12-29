# Black Light — essai current-base Fists et Unarmed

**Statut : trial de revue structurelle uniquement. Aucun fichier de jeu n’a été installé ou modifié. Aucune validation visuelle ou en jeu.**

## Archive

`downloads-work/black-light-fists-unarmed-current-base-TRIAL.zip`

- Taille : 6 508 200 octets
- SHA-256 du ZIP : `d5c6ae9afb00b6dd76039c3ec3934f35cbefb8ba788dff9ebf7d1e1c6f676319`
- La sélection complète et les correspondances sont dans `selection.json` et `validation.json` à l’intérieur de l’archive.
- Les SWF de travail ont été générés dans `/tmp/fists-unarmed-current-base/` ; ils ne sont pas ajoutés séparément au dépôt.

## Fists

### Effets déjà présents dans la base actuelle

Quatre sprites locaux ont été conservés avec leurs frames, matrices et références. Leurs **31 shapes** ont été recolorées sur la rampe noire, sans changer la géométrie ni l’alpha :

- `a_SwooshFAttackUpSmash` — shapes 1830, 1831
- `a_SwooshFSmashSidebee` — shapes 1857 à 1867
- `a_SwooshFSmashDownb` — shapes 3787 à 3793
- `a_SwooshFSmashDowna` — shapes 3795 à 3805

Aucune de ces shapes n’est utilisée par un sprite non sélectionné dans la base actuelle.

### Effets absents localement et recréés

Quinze sprites old ont été réinsérés avec les **identifiants `SymbolClass` existants de la base actuelle**. Les shapes importées ont reçu de nouveaux identifiants (4039–4076), et toutes les références de placement ont été remappées. Cela évite de modifier les identifiants utilisés par les données binaires de la base.

- `a_SwooshFistsAttackUp`
- `a_SwooshFAttackAirDownHeavy2`
- `a_FFXAttackDown_Front`
- `a_FFXAttackDown_Rear`
- `a_SwooshFMultiFist`
- `a_SwooshFAttackNeutral`
- `a_SwooshFAttackAir4Hitb`
- `a_SwooshFAttackAir4Hit`
- `a_SwooshFickAttackMisc3`
- `a_SwooshFAttackSideb`
- `a_SwooshFsomgt`
- `a_SwooshFAttackAirDownHeavyHitGround`
- `a_SwooshFickAttackMiscExplosion`
- `a__FistsTempAnimation_AirHeavyDownSFX1` → `a_AirHeavyDownSFX1`
- `a__FistsTempAnimation_AirHeavyDownSFX2` → `a_AirHeavyDownSFX2`

Le total Fists est donc de **19 effets de base, 69 shapes sélectionnées et 113 enregistrements RGB modifiés** (193 enregistrements RGB examinés). Le SWF produit contient 2 920 tags, 2 464 shapes et 444 sprites.

Les noms `a__FistsAnimation_*` qui restent uniquement des entrées externes, sans définition locale dans la source old, ne sont pas inventés. Les effets spéciaux et les sprites de personnage ne font pas partie de cette allowlist.

## Unarmed

La base actuelle est un stub de 7 tags, sans shape ni sprite local, mais avec 343 noms `SymbolClass` et une `DefineBinaryData`. La source old contient les définitions nécessaires.

Dix-huit sprites d’attaque ont été recréés avec leurs identifiants `SymbolClass` actuels et **49 nouvelles shapes** (identifiants 645–693). Les références internes ont été remappées. Les couleurs ont été converties sur la rampe noire ; 16 enregistrements RGB ont réellement changé sur 148 examinés.

Les trois sprites d’item/Horn suivants sont volontairement exclus, car ils ne font pas partie des attaques de base demandées :

- `a_SwooshKItemHornb`
- `a_SwooshKItemHorna`
- `a_Horn`

Le SWF Unarmed produit contient 74 tags, 49 shapes et 18 sprites. Les noms `SymbolClass` et la `DefineBinaryData` de la base sont conservés octet par octet.

## Contrôles techniques effectués

- Relecture indépendante des deux SWF avec le parseur du dépôt.
- Décodage de **toutes** les shapes produites : 2 464 Fists et 49 Unarmed, aucune erreur.
- Lecture de tous les styles/couleurs des shapes produites : aucune erreur.
- Tags d’origine non ciblés conservés octet par octet ; seule l’insertion des définitions demandées et les RGB des shapes sélectionnées sont différents.
- Géométrie, styles hors RGB, alpha, frames, profondeurs et matrices des sprites importés conservés.
- Toutes les références des sprites importés pointent vers une shape présente dans le SWF produit.
- `SymbolClass` et `DefineBinaryData` de la base conservés ; les identifiants de sprites existants sont préservés pour ne pas casser leurs références.
- ZIP relu avec `testzip()`, absence de membres dupliqués et comparaison octet par octet des membres avec les fichiers produits.

Ces contrôles sont structurels. Ils ne prouvent ni le rendu visuel ni le chargement en jeu par Brawlhalla/Ruffle. Le trial doit être testé sur une copie du jeu avant toute installation.

## Empreintes

| Fichier | SHA-256 |
|---|---|
| Base Fists | `11010d3e04dd83b323ee16de150256d9accb59562eeff6539115618dc9c7caec` |
| Old Fists | `9ee74e0e39ccb860b34c10af7b767d323bf37428e5e271c0ccc95abe4db2c0f2` |
| SWF Fists produit | `c5b4d34f1ef79614143b0cbb86e92ef2de40cc4ff0f7c3c1ef9d8289f47a3560` |
| Base Unarmed | `cc2a1b16e9ac25eb15815caea40b4c9fcd077e2d7c859c40a85ab7b1f66cfa73` |
| Old Unarmed | `7202ce7abecb3bc22adbf89a40724ba5c84731e2785c5aa786d35b2291da2213` |
| SWF Unarmed produit | `8e245ca811edeadc5004f5e44a045dedfc261a2b6fc8359ac2c5cdea63db018c` |

Les sources et les fichiers protégés n’ont pas été réécrits.

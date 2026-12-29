# Downloads de travail — trials pour test

**Ces archives sont des trials pour test uniquement, pas des mods finals approuvés.** Sauvegarde tes fichiers de jeu et teste sur une copie. Les originaux du dépôt et les fichiers de jeu ne sont pas modifiés par la publication de ces essais.

## Archives

- `blacklight-sword-fists-unarmed-TEST.zip` — **TEST BLACK LIGHT ISOLÉ** : uniquement Sword, Fists et Unarmed. Unarmed est identique à la base.
- `all-five-mods-COMPLETE-TEST.zip` — **BUNDLE COMPLET DE TEST** : les fichiers finaux de Black Hit, Black Light, Dash, KO Banned et RainbowVal, avec les fichiers partagés dédupliqués et les sons KO. Voir `MANIFEST.json` dans l’archive.
- `black-hit-dash-gold-combined-TRIALS.zip` — **COMBINÉ POUR TEST** : Black Hit hybride dash + Dash Gold sélectif ou générique. Choisir une seule variante `SFX_1.swf`. Voir `review_black_hit/combined/`.
- `dash-gold-TRIALS.zip` — deux essais Gold pour `SFX_1.swf` : générique (83 couleurs) et sélectif (63 couleurs, 20 conservés). Voir `review_dash/REVIEW.md`.
- `black-light-dry-run-TRIAL.zip` — sept dry-run Black Light sur les `Bones` (82 effets, 240 shapes, 712 couleurs). Voir `review_black_light/REVIEW.md`.
- `black-light-sword-current-base-TRIAL.zip` — **ESSAI Sword current-base, couleurs uniquement** : 9 effets `candidate`, 50 shapes, 208 couleurs assombries. Fists et Unarmed sont exclus de cette archive Sword uniquement ; voir l’essai distinct ci-dessous. Trial non approuvé, non installé et non validé en jeu.
- `black-light-fists-unarmed-current-base-TRIAL.zip` — **NOUVEL ESSAI Fists + Unarmed current-base** : 19 attaques de base Fists (4 recolorées localement, 15 recréées), 69 shapes, et 18 sprites d’attaque Unarmed recréés avec 49 shapes. Les 3 sprites item/Horn sont exclus. Correspondances, empreintes et contrôles dans `review_black_light/FISTS_UNARMED_TRIAL.md`. Trial structurel non approuvé, non installé et non validé en jeu.
- `black-hit-provisional-TRIAL.zip` — **DO NOT INSTALL** : expérience générique de silhouette, pas une adaptation fidèle de l'ancien mod. Voir `review_black_hit/REVIEW.md` et les planches incluses.
- `black-hit-coherent-TRIALS.zip` — **À TESTER UNIQUEMENT** : candidat hybride cohérent pour les variantes base et dash. Six effets, formes vectorielles anciennes transférées sélectivement et recoloration des formes actuelles lorsque nécessaire. Voir `review_black_hit/hybrid/` et les planches incluses.

`manifest.json` contient les empreintes SHA-256 des archives et des sources. `validation.json` contient les contrôles octet par octet : tags, alpha, autres shapes et tags non-shapes conservés.

## Scopes non terminés

- Le combiné Black Hit + Dash Gold est aussi un trial, basé sur le fichier dash ; choisir sélectif ou générique, pas les deux.
- Black Hit reste en revue : `black-hit-coherent-TRIALS.zip` est le candidat hybride retenu pour comparaison, mais il n'est ni approuvé ni installé. `Explosion02Dragon` reste un recolorage de la géométrie actuelle, car l'ancien mod ne la contient pas.
- Black Light reste soumis à approbation individuelle.
- Unarmed : l'ancien `/tmp/Bones_Unarmed.remapped.swf` reste un prototype non inclus. Le nouvel essai current-base Fists + Unarmed est une archive distincte et reste lui aussi non installé et non validé en jeu.
- `banned_ko-effect_07c1f` et ses fichiers sont préservés.

Le bundle `all-five-mods-COMPLETE-TEST.zip` rassemble les cinq mods pour test. Les autres archives restent des trials de revue ; l'ancien essai `black-hit-provisional-TRIAL.zip` reste marqué **DO NOT INSTALL**. Aucun bundle ne remplace une validation en jeu.

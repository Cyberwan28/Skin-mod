# Combiné Black Hit + Dash Gold — trial de test

**Statut : trial pour test uniquement, non approuvé, non installé et non validé en jeu.**

Les deux fichiers partent du `SFX_1.swf` dash et combinent :
- le candidat Black Hit hybride dash ;
- le trial Dash Gold correspondant, avec ses shapes exactes.

## Variantes

- `selective/SFX_1.swf` : Dash Gold sélectif (63 enregistrements RGB modifiés, 20 halos conservés).
- `generic/SFX_1.swf` : Dash Gold générique (83 enregistrements RGB modifiés).

Choisir une seule variante : les deux remplacent le même `SFX_1.swf`.

## Contrôles

- Les shapes Dash Gold et Black Hit ne se chevauchent pas.
- Les payloads Dash Gold du combiné sont identiques aux trials Gold individuels.
- Les timelines et payloads Black Hit du candidat dash sont conservés.
- Les deux SWF passent les contrôles de structure, références, alpha et octets hors RGB.
- 54 paires de frames représentatives (27 par palette) sont pixel-identiques aux candidats individuels : AE = 0.

Les planches `selective_black_hit.png`, `selective_gold.png`, `generic_black_hit.png` et `generic_gold.png` montrent le combiné à côté de la référence individuelle. Les aperçus Ruffle ne remplacent pas un test en jeu. `banned_ko-effect_07c1f` et les sources du dépôt sont intacts.

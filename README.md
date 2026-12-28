# Skin-mod

Mod skin **Trunks (Dragon Ball Z) pour Val** (Brawlhalla), basé sur le skin TechnoNinja.

- [`TrunksVal/`](TrunksVal/) — les 80 SVG du mod (mêmes noms et mêmes dimensions que `TechnoNinja/`), 1ʳᵉ couleur du visuel Trunks. Voir [`TrunksVal/README.md`](TrunksVal/README.md).
- [`tools/build_trunks_val.py`](tools/build_trunks_val.py) — le générateur (correspondance des pièces + palette).
- [`Gfx_TechnoNinja_Trunks.swf`](Gfx_TechnoNinja_Trunks.swf) — le SWF du skin TechnoNinja déjà modifié (shapes Trunks remplacées, voir ci-dessous).
- [`tools/replace_shapes_in_swf.py`](tools/replace_shapes_in_swf.py) — remplacement **automatique** des shapes dans un SWF, en Python pur (aucun FFDec/Java requis) : `python3 tools/replace_shapes_in_swf.py <skin.swf> TrunksVal <sortie.swf>`.
- [`tools/apply_trunks_to_swf.bat`](tools/apply_trunks_to_swf.bat) / [`tools/apply_trunks_to_swf.sh`](tools/apply_trunks_to_swf.sh) — alternative via la CLI FFDec (`-importShapes`, un seul appel pour toutes les shapes).
- `TechnoNinja/` — assets du skin de base. `Trunks inspi/` — assets du mod Trunks source (Synthwave Val), utilisés comme inspiration.
- `Gfx_TechnoNinja_trunk_reference.swf` — fichier Gfx complet du skin source (Synthwave Val) : référence pour les placements exacts des pièces (sprites `a_<Partie>_Synth01`).

# Nouveau SWF Toji — candidat de session

## Fichier

`Gfx_TechnoNinja_Toji_session_CANDIDATE.swf`

**Statut : CANDIDAT DE DIAGNOSTIC — NON VALIDÉ EN JEU — NE PAS INSTALLER.**

> Version précédente rejetée pour l’installation : elle contient une collision
> entre le shape cloné `2498` et le sprite existant `2498`
> (`a_Foot1Bent_Mikey`). Voir `TOJI_SESSION_CANDIDATE_FIXED.md` pour la
> réparation de diagnostic ; celle-ci n’est pas validée en jeu non plus.

Ce fichier est une nouvelle construction distincte de l’ancien Toji v4.6.
Il ne doit pas être présenté comme une version finale du skin.

## Construction

- base : les 37 sprites clonés structurellement dans
  `Gfx_TechnoNinja_Toji_cloned.swf` ;
- corrections visuelles v4.6 reprises pour 36 shapes non exclues ;
- les shapes de gants et les shapes de bandage aux avant-bras ne reprennent
  pas les modifications v4.6 ;
- aucune modification du disque, de l’emblème ou des variantes de gants.

Le détail des identifiants et les empreintes des sources sont dans
`toji_session_candidate.json`.

## Contrôles effectués

- relecture du SWF produit avec le parseur SWF existant ;
- décodage des 36 shapes v4.6 reprises ;
- décodage des 37 nouvelles shapes clonées ;
- sept aperçus Ruffle générés et chargés sans erreur de navigateur :
  cheveux, torse, avant-bras, gant, katana, mâchoire et bouche.

Ces contrôles sont structurels et visuels isolés. **`loaded:true` ne vaut pas
validation du rig, des animations ou de l’installation en jeu.**

## Empreinte du candidat

SHA-256 : `60cc7b6738731f3bdaa0fdd825db34403ecab249c2a4e06bcef1f31cec49f905`

Taille : 1 956 707 octets.

Les fichiers sources v4.6 et clone n’ont pas été modifiés. Les essais
Black Light Fists/Unarmed restent séparés et `DO NOT INSTALL`.

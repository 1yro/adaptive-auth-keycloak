# Visualisation Lycoris

Plugin Obsidian local qui dessine le graphe réel des notes en forme de lycoris. Fonction complémentaire, hors du cœur universitaire. Décision : [[ADR-006 Visualisation par plugin Obsidian local]].

## Correspondance

| Partie | Donnée |
|---|---|
| Point | Une note Markdown, colorée selon son dossier |
| Tracé | Une paire de notes liées (un seul, même si le lien va dans les deux sens) |
| Cœur | Note la plus reliée |
| Pied de la tige | Note la plus reliée parmi les voisines du cœur ; ses liens montent en faisceau |
| Étamines | Liens du cœur |
| Pétales (rubans) | Liens entre les autres notes |
| Points au sol | Notes sans lien |

La courbure est artistique ; les connexions viennent de `metadataCache.resolvedLinks`. La disposition change quand le graphe change.

## Installation

1. Depuis la racine : `python scripts/install_obsidian_plugin.py`.
2. Dans Obsidian : Réglages, Extensions communautaires, activer, puis activer « Lycoris ». Redémarrer Obsidian s'il n'apparaît pas.
3. Palette de commandes (`Ctrl+P`) : « Lycoris: Ouvrir la fleur ».

Retrait : désactiver le plugin ou supprimer `.obsidian/plugins/lycoris-graph/`. Activer les extensions communautaires quitte le mode restreint : chaque extension a alors les accès d'Obsidian.

## Usage

Survol d'un point ou d'un tracé ; clic ou touche Entrée pour ouvrir la note ; molette pour zoomer et glisser pour déplacer ; boutons de dossiers ; curseur de formation ; « Figer ».

## Vérifications

`node --test obsidian-plugin/lycoris-graph/test/core.test.js` : un point par note, un tracé par lien, extrémités exactes, cas limites, absence d'écriture et de réseau dans le code.

Au banc d'essai dans un navigateur (imitation d'Obsidian, 2026-12-01) : rendu, survol, clic, filtre, formation, ajout et retrait d'un lien, zoom, immobilisation.

Dans Obsidian (capture d'écran du 2026-12-01, thème sombre) : rendu et survol corrects ; 30 notes, 70 liens et 1 note isolée, identiques à un comptage indépendant incluant les liens Markdown.

**Non vérifié dans Obsidian** : clic, zoom, filtres, formation, mise à jour automatique, thème clair, très grand coffre.

Pour vérifier un affichage, contrôler que le module est activé et que l'onglet s'intitule « Lycoris » (la vue graphique native ne dessine pas la fleur).

## Limites

Forme actuelle (ombelle rouge stylisée) conservée à la demande de l'étudiant le 2026-12-01 ; l'accentuation des traits du *Lycoris radiata* (pétales recourbés, longues étamines) n'est pas retenue.

Ordre de formation indicatif (dates de création des fichiers, perdues à la copie). Au-delà de quelques dizaines de notes la fleur se densifie. Sans note centrale, la silhouette est moins nette. Au-delà de 600 notes sur la couronne, l'ordre n'est plus optimisé.

## Erreur corrigée

Redessiner pendant qu'un point avait le focus provoquait une exception : retirer l'élément déclenche `blur` alors que le nouveau graphe était déjà en place. L'ancien dessin est désormais retiré d'abord.

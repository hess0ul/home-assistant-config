# Config Home Assistant

[English](README.md) · **Français**

Le côté Home Assistant de [home](https://github.com/hess0ul/home) : la carte du plan avec les personnes et les lumières, les automatisations de chaque pièce, le mode soirée. Les capteurs viennent des autres dépôts ; les règles sont ici.

> **État : prévu.** Aucune config publiée pour l'instant : cette page garde ce qu'elle fera et les règles déjà décidées.

## Ce qu'il contiendra

- **Carte du plan :** le plan de l'appartement avec les personnes détectées (X / Y des cibles des LD2450 et des FP2) et les lumières allumées.
- **Zones :** une zone Home Assistant par pièce, teintée comme sur le plan de [home](https://github.com/hess0ul/home).
- **Automatisations par pièce :** allumé dès que quelqu'un est là, éteint un temps réglé après que la pièce s'est vidée.
- **Règle de nuit des chambres :** entre 20 h et 8 h, quelqu'un au lit et seul dans la pièce, c'est lumières éteintes, sans délai ([bed-occupancy-sensor](https://github.com/hess0ul/bed-occupancy-sensor)). Entrées et sorties comptées à la porte, pour le bureau au fond de la chambre.
- **Mode soirée :** soirées à 8 à 12 personnes, surtout au salon : tout allumé au salon.
- **Le canapé comme troisième chambre** quand quelqu'un y dort.

## Entrées

| Source | Donne | Dépôt |
|---|---|---|
| Radars LD2410C / LD2450 sous ESPHome | présence, distance, X / Y de 3 cibles au plus | [mmwave-presence-enclosures](https://github.com/hess0ul/mmwave-presence-enclosures) |
| Aqara FP2 sous ESPHome | zones, X / Y de 5 cibles au plus | [aqara-fp2-esphome](https://github.com/hess0ul/aqara-fp2-esphome) |
| Jauges sous le lit | 0, 1 ou 2 personnes au lit | [bed-occupancy-sensor](https://github.com/hess0ul/bed-occupancy-sensor) |
| Capteurs Zigbee / Thread existants | | |

## Pas de secrets ici

`secrets.yaml`, `.storage/`, les bases de données, les journaux et les sauvegardes sont dans `.gitignore`. Tout ce qui est sensible passe par `!secret`, et `secrets.yaml` n'est jamais commité.

## À faire

- [ ] Carte du plan.
- [ ] Zones et automatisations par pièce.
- [ ] Règle de nuit des chambres et comptage à la porte.
- [ ] Mode soirée.

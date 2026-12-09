<div align="center">

# 🏡 Ma configuration Home Assistant

**Le plan de l'appartement et les lumières qui suivent les gens.**

![Home Assistant](https://img.shields.io/badge/Home_Assistant-18BCF2?style=for-the-badge&logo=homeassistant&logoColor=white)
![ESPHome](https://img.shields.io/badge/ESPHome-000000?style=for-the-badge&logo=esphome&logoColor=white)
![YAML](https://img.shields.io/badge/YAML-CB171E?style=for-the-badge&logo=yaml&logoColor=white)

[English](README.md) · **Français**

</div>

La partie Home Assistant de mon installation : une carte qui dessine l'appartement avec les personnes détectées, et les automatisations qui allument et éteignent les lumières. Tu trouveras ici les fichiers tels qu'ils tournent chez moi, à adapter à ton logement.

**Tu cherches les capteurs ?** Ils sont dans les autres dépôts, listés [en bas de page](#-le-projet-complet).

## 📂 Ce qu'il y a ici

| Fichier | Ce que c'est |
|---|---|
| [`automations/automations.yaml`](automations/automations.yaml) | les 8 automatisations de lumière |
| [`helpers.yaml`](helpers.yaml) | les deux entrées qu'elles utilisent : mode du salon, mode douche |
| [`dashboard/plan-card.yaml`](dashboard/plan-card.yaml) | la configuration de la carte du plan |
| [`www/maison-plan-card.js`](www/maison-plan-card.js) | le code de la carte du plan |
| [`dashboard/fp2-cards.yaml`](dashboard/fp2-cards.yaml) | les cartes de réglage des deux Aqara FP2 |
| [`recorder.yaml`](recorder.yaml) | les mesures des radars à ne pas garder dans l'historique |

Les noms de personnes et de chambres sont remplacés par `habitant_1`, `chambre_1`, etc.

## 💡 Les automatisations

| Automatisation | Ce qu'elle fait |
|---|---|
| Cuisine, lumière de présence | Allume la cuisine quand quelqu'un est dans sa zone, s'il fait sombre, et l'éteint 2 s après son départ. |
| Salon, lumière de présence | Pareil pour le salon, sauf en mode Film ou Full off. |
| Salon, mode | Applique le mode choisi (Normal, Film, Soirée, Full off) et revient à Normal quand le salon est vide. |
| Salon, télécommandes | Les quatre boutons de trois télécommandes Zigbee choisissent le mode du salon. |
| Salle de bain, lumière de présence | Allume et éteint avec le radar de la pièce. |
| Salle de bain, mode douche | Quand la personne est au fond de la pièce, dans la baignoire, la lumière attend 30 s au lieu de s'éteindre tout de suite. |
| WC, lumière de présence | Allume et éteint avec le radar de la pièce. |
| Couloir, lumière de présence | Allume le couloir quand quelqu'un y passe, seulement s'il fait sombre. |

Deux règles valent partout : la nuit, de 2 h à 6 h 30, les lumières s'allument à 50 % ; et aucune automatisation ne change la couleur.

## 🚀 Par où commencer

1. **Copie** `www/maison-plan-card.js` dans le dossier `www/` de ton Home Assistant, puis déclare-le comme ressource du tableau de bord.
2. **Dessine ton plan** dans `dashboard/plan-card.yaml` : chaque pièce est une liste de points, en mètres.
3. **Crée les deux entrées** de `helpers.yaml`.
4. **Reprends les automatisations** une par une en remplaçant mes entités par les tiennes.

## 📍 Où en est le projet

| | État |
|---|---|
| Carte du plan avec les personnes en direct | ✅ en service |
| Lumières de la cuisine, du salon, du couloir, du WC, de la salle de bain | ✅ en service |
| Modes du salon et télécommandes | ✅ en service |
| Chambres | à venir, les capteurs ne sont pas posés |
| Règle de nuit des chambres (personne au lit = lumière éteinte) | à venir |

## ⚠️ Limites connues

- **Le plafonnier Zigbee du couloir décroche du réseau** plusieurs fois par jour. Il reste alors allumé alors que l'ordre d'extinction est bien parti. La cause n'est pas trouvée : le signal est bon et c'est la seule ampoule touchée. Pistes : la réappairer, puis la remplacer par un autre modèle.
- **Une ampoule coupée à l'interrupteur mural n'existe plus** pour Home Assistant. Il faut laisser les interrupteurs allumés, ou les remplacer par des modèles connectés.
- **Le WC et la salle de bain se confondent.** Leurs radars voient à travers la cloison : quelqu'un dans le WC allume la salle de bain. Aucun réglage ne le corrige ; il faudra déplacer un capteur ou changer de radar. Le détail est dans le [retour d'expérience des boîtiers](https://github.com/hess0ul/mmwave-presence-enclosures/blob/main/docs/fr/field-notes.md).
- **Le mode douche repose sur une distance.** Si la portée du radar est réduite, il ne se déclenche plus et la lumière clignote sous la douche.
- **Les fichiers sont liés à mon logement.** Les entités, les pièces et les cotes sont les miennes : rien ne marche sans adaptation.
- **Les automatisations sont générées par un script** qui n'est pas publié. Le YAML se lit et se modifie quand même à la main.

## ❓ FAQ

<details>
<summary><b>Pourquoi un délai de 2 secondes seulement ?</b></summary>

Parce que les radars voient une personne immobile. Pas besoin d'attendre plusieurs minutes « au cas où » comme avec un détecteur de mouvement.
</details>

<details>
<summary><b>La carte du plan marche-t-elle avec d'autres capteurs ?</b></summary>

Oui, avec tout capteur qui donne une position X/Y (Aqara FP2, LD2450) ou une distance (LD2410). Les options sont décrites en tête de `maison-plan-card.js`.
</details>

## 🔬 Pour aller plus loin

<details>
<summary><b>Allumer directement au bon niveau</b></summary>

Avant chaque `light.turn_on`, Home Assistant écrit dans l'ampoule le niveau auquel elle doit s'allumer. Sans ça, elle repartait de son dernier niveau : un éclair à 100 % avant de descendre à 50 % la nuit.
</details>

<details>
<summary><b>Ce qui est retiré de l'historique</b></summary>

Les positions des cibles et les énergies par tranche changent plusieurs fois par seconde. `recorder.yaml` les exclut : la présence et la distance principale suffisent pour comprendre ce qui s'est passé.
</details>

<details>
<summary><b>Pas de secrets ici</b></summary>

`secrets.yaml`, `.storage/`, les bases de données et les sauvegardes sont dans `.gitignore`. Aucune adresse, aucun nom, aucun mot de passe dans les fichiers.
</details>

## 🧩 Le projet complet

Ce dépôt fait partie d'un ensemble décrit dans **[home](https://github.com/hess0ul/home)** :

- [mmwave-presence-enclosures](https://github.com/hess0ul/mmwave-presence-enclosures) : les capteurs imprimés (WC, salle de bain, couloir, chambres) ;
- [aqara-fp2-esphome](https://github.com/hess0ul/aqara-fp2-esphome) : les deux Aqara FP2 du salon et de la cuisine.

## 📄 Licence

[MIT](LICENSE). Les retours et les issues sont bienvenus.

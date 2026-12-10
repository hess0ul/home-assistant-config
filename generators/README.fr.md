# Générateurs

[English](README.md) · **Français**

Les automatisations et le tableau de bord de ce dépôt ne sont pas écrits à la main. Deux scripts Python les construisent, et un script shell les envoie à Home Assistant. Ils sont là pour te servir de point de départ.

## À quoi sert chaque fichier

| Fichier | Ce qu'il fait |
|---|---|
| `build_automations.py` | Construit les 8 automatisations de lumière et les affiche en JSON. Converti en YAML, c'est [`automations/automations.yaml`](../automations/automations.yaml). |
| `build_dashboard.py` | Construit le tableau de bord et l'affiche en JSON : météo, plan, une section par pièce, et une vue pour régler les radars. Les cartes du plan sont celles de [`dashboard/plan-card.yaml`](../dashboard/plan-card.yaml), les cartes des FP2 celles de [`dashboard/fp2-cards.yaml`](../dashboard/fp2-cards.yaml). |
| `deploy.sh` | Envoie la carte, le tableau de bord et les automatisations à Home Assistant. |
| `ha.mjs` | Petit client pour l'API WebSocket de Home Assistant. Utilisé par `deploy.sh`. |
| `fe.mjs` | Lit et écrit des fichiers sur Home Assistant avec le module File editor. Utilisé par `deploy.sh` pour envoyer la carte. |

## Ce qu'il te faut

- Python 3. Les deux scripts de construction n'utilisent que la bibliothèque standard.
- Node 22 ou plus récent, pour `ha.mjs` et `fe.mjs`.
- Bash et `curl`, pour `deploy.sh`.
- Un jeton d'accès longue durée d'un administrateur (ta page de profil dans Home Assistant, onglet Sécurité), rangé seul dans un fichier que toi seul peux lire.
- Le module File editor, démarré. Il ne sert qu'à envoyer la carte.
- Les entrées de [`helpers.yaml`](../helpers.yaml).

## Regarde d'abord le résultat

Les scripts de construction ne font qu'afficher. Ils ne parlent jamais à Home Assistant.

```
python3 build_automations.py > automations.json
python3 build_dashboard.py > dashboard.json
```

## Déployer

Règle les variables, puis lance le script :

```
export HA_URL=http://homeassistant.local:8123
export HA_TOKEN_FILE=/chemin/complet/du/fichier-jeton
bash deploy.sh automations
```

| Variable | Ce que c'est | Nécessaire pour |
|---|---|---|
| `HA_URL` | Adresse de Home Assistant. | tout |
| `HA_TOKEN_FILE` | Chemin complet du fichier qui contient le jeton. | tout |
| `LOVELACE_RESOURCE_ID` | Identifiant de la ressource du tableau de bord qui charge la carte. | `card` |
| `HA_DASHBOARD_URL_PATH` | Le `url_path` du tableau de bord à écrire, par exemple `dashboard-maison`. | `dashboard` |
| `HA_CARD_DIR` | Dossier de la carte sur Home Assistant. Par défaut : `/homeassistant/www/maison`. | `card` |
| `PYTHON` | Commande Python. Par défaut : `python3`. | `dashboard`, `automations` |

`bash deploy.sh` prend un mot : `card`, `dashboard`, `automations` ou `all`.

- `automations` crée ou remplace chaque automatisation d'après son `id`. Les autres automatisations ne bougent pas.
- `dashboard` remplace tout le tableau de bord. Les changements faits dans l'interface sont perdus. Crée d'abord le tableau de bord dans l'interface.
- `card` envoie [`www/maison-plan-card.js`](../www/maison-plan-card.js), le vérifie, puis met à jour la ressource pour que les navigateurs le rechargent.

La première fois, ajoute la carte à la main comme ressource (Paramètres, Tableaux de bord, Ressources, URL `/local/maison/maison-plan-card.js`, type module). Puis trouve son identifiant :

```
node ha.mjs '{"type":"lovelace/resources"}'
```

## Adapter à ton logement

Les noms d'entités sont de simples chaînes dans les deux fichiers Python. Les noms, les alias et les modes sont en français, parce que Home Assistant les affiche tels quels.

Dans `build_automations.py` :

- Un appel à `lumiere_presence(...)` correspond à une pièce. Donne-lui un identifiant, un nom, la lumière et les capteurs de présence de la pièce.
- `NUIT`, `DELAI_OFF` et `RETOUR_NORMAL`, en haut, règlent les heures de nuit et les délais.
- `sombre()` contient le capteur de luminosité et le seuil qui décident s'il fait sombre.
- `NIVEAU_ALLUMAGE` liste l'entité « niveau à l'allumage » de chaque lampe Matter. Retires-en une lampe si la tienne n'en a pas.
- `TELECOMMANDES` contient les sujets MQTT des télécommandes Zigbee2MQTT. Un sujet, c'est le nom de l'appareil dans Zigbee2MQTT.
- Les noms des modes (`Normal`, `Film`, `Soirée`, `Full off`) doivent être les options de `input_select.mode_salon`.

Dans `build_dashboard.py` :

- `WEATHER` est ton entité météo.
- `PLAN` est le logement : pièces, murs et capteurs, en mètres. Mesure tes pièces et remplace les points.
- Les tuiles de chaque pièce sont listées sous le plan.

Après un changement, relance le script et lis le JSON avant de déployer.

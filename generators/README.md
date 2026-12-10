# Generators

**English** · [Français](README.fr.md)

The automations and the dashboard of this repository are not written by hand. Two Python scripts build them, and a shell script sends them to Home Assistant. They are here as a starting point for your own setup.

## What each file does

| File | What it does |
|---|---|
| `build_automations.py` | Builds the 8 light automations and prints them as JSON. Converted to YAML, this is [`automations/automations.yaml`](../automations/automations.yaml). |
| `build_dashboard.py` | Builds the dashboard and prints it as JSON: weather, floor plan, one section per room, and a view to tune the radars. The plan cards are the ones in [`dashboard/plan-card.yaml`](../dashboard/plan-card.yaml), the FP2 cards the ones in [`dashboard/fp2-cards.yaml`](../dashboard/fp2-cards.yaml). |
| `deploy.sh` | Sends the card, the dashboard and the automations to Home Assistant. |
| `ha.mjs` | Small client for the Home Assistant WebSocket API. Used by `deploy.sh`. |
| `fe.mjs` | Reads and writes files on Home Assistant through the File editor add-on. Used by `deploy.sh` to upload the card. |

## What you need

- Python 3. The two build scripts use the standard library only.
- Node 22 or later, for `ha.mjs` and `fe.mjs`.
- Bash and `curl`, for `deploy.sh`.
- A long-lived access token of an administrator (your profile page in Home Assistant, Security tab), saved alone in a file that only you can read.
- The File editor add-on, started. It is only needed to upload the card.
- The helpers of [`helpers.yaml`](../helpers.yaml).

## Look at the result first

The build scripts only print. They never talk to Home Assistant.

```
python3 build_automations.py > automations.json
python3 build_dashboard.py > dashboard.json
```

## Deploy

Set the variables, then run the script:

```
export HA_URL=http://homeassistant.local:8123
export HA_TOKEN_FILE=/full/path/to/token-file
bash deploy.sh automations
```

| Variable | What it is | Needed for |
|---|---|---|
| `HA_URL` | Address of Home Assistant. | everything |
| `HA_TOKEN_FILE` | Full path of the file that holds the token. | everything |
| `LOVELACE_RESOURCE_ID` | Id of the dashboard resource that loads the card. | `card` |
| `HA_DASHBOARD_URL_PATH` | The `url_path` of the dashboard to write, for example `dashboard-maison`. | `dashboard` |
| `HA_CARD_DIR` | Folder of the card on Home Assistant. Default: `/homeassistant/www/maison`. | `card` |
| `PYTHON` | Python command. Default: `python3`. | `dashboard`, `automations` |

`bash deploy.sh` takes one word: `card`, `dashboard`, `automations` or `all`.

- `automations` creates or replaces each automation by its `id`. Other automations are left alone.
- `dashboard` replaces the whole dashboard. Changes made in the interface are lost. Create the dashboard in the interface first.
- `card` uploads [`www/maison-plan-card.js`](../www/maison-plan-card.js), checks it, then updates the resource so that browsers reload it.

The first time, add the card by hand as a resource (Settings, Dashboards, Resources, URL `/local/maison/maison-plan-card.js`, type module). Then find its id:

```
node ha.mjs '{"type":"lovelace/resources"}'
```

## Adapt to your home

Entity names are plain strings in the two Python files. Names, aliases and modes are in French, because Home Assistant shows them as they are.

In `build_automations.py`:

- One call to `lumiere_presence(...)` is one room. Give it an id, a name, the light and the presence sensors of the room.
- `NUIT`, `DELAI_OFF` and `RETOUR_NORMAL` at the top set the night hours and the delays.
- `sombre()` holds the lux sensor and the threshold that decide if it is dark.
- `NIVEAU_ALLUMAGE` lists the "level at turn-on" entity of each Matter lamp. Remove a lamp from it if yours has none.
- `TELECOMMANDES` holds the MQTT topics of the Zigbee2MQTT remotes. A topic is the name of the device in Zigbee2MQTT.
- The mode names (`Normal`, `Film`, `Soirée`, `Full off`) must be the options of `input_select.mode_salon`.

In `build_dashboard.py`:

- `WEATHER` is your weather entity.
- `PLAN` is the flat: rooms, walls and sensors, in metres. Measure your own rooms and replace the points.
- The tiles of each room are listed below the plan.

After a change, run the script again and read the JSON before you deploy.

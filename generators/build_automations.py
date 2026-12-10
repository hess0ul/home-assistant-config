"""Build the presence lighting automations and print them as JSON on stdout.

One entry = one Home Assistant automation (`id` is the key of /api/config/automation/config/<id>).
`deploy.sh automations` sends each of them to Home Assistant.

Occupancy is handled in the triggers, with no helper: the light turns on as soon as a zone sees someone and
turns off once every zone has been empty for DELAI_OFF. A short delay works here because radar reflections
already hold the zones on for a while after people leave.

Living room mode (`input_select.mode_salon`):
  Normal   -> plain presence lighting;
  Film     -> living room ceiling light always off; kitchen at 50 % as soon as someone walks toward it;
  Soirée   -> ceiling light at 100 %, never turned off automatically;
  Full off -> people sleep in the living room: its ceiling light is off and presence never turns it on,
              the kitchen only goes to 10 %. No automatic return to Normal (a sleeper who does not move may
              not be seen any more): leave this mode with a remote or the dashboard;
  back to Normal once the living room has been empty for RETOUR_NORMAL (Film and Soirée only).
"""
import json
import sys

NUIT = {"after": "02:00:00", "before": "06:30:00"}   # night light hours: lights turn on at 50 %
DELAI_OFF = "00:00:02"
RETOUR_NORMAL = "00:30:00"
MODE = "input_select.mode_salon"
FULL_OFF = "Full off"
SALON = "light.h60a6_salon"
ZONES_SALON = ["binary_sensor.radar_cuisine_passage_salon_presence", "binary_sensor.radar_salon_zone_salon_presence"]
# Walking toward the kitchen in Film mode: the passage strip along the bottom wall. Coming from the sofa, the
# strip turns on about 1.5-2 m and 3 s before the kitchen zone does, so no extra radar zone is needed.
APPROCHE_CUISINE = ["binary_sensor.radar_cuisine_passage_salon_presence"]
# "Empty" living room for the return to Normal: the zones plus the global presence of the living room radar
# (safer: someone sitting still and missed by a zone must not end Film mode).
VIDE_SALON = ZONES_SALON + ["binary_sensor.fp2_salon_presence"]


def sombre():
    """Dark enough: lux threshold in the living room, or low sun. (The kitchen lux sensor reads as high
    with its own lamp on as in daylight, so it is not used.)"""
    return {"condition": "or", "conditions": [
        {"condition": "numeric_state", "entity_id": "sensor.fp2_salon_illuminance", "below": 20},
        {"condition": "numeric_state", "entity_id": "sun.sun", "attribute": "elevation", "below": 3},
    ]}


def mode_est(*modes):
    return {"condition": "state", "entity_id": MODE, "state": list(modes)}


# Matter start-up level (OnLevel attribute, 0-254; 255 = "previous level") of each lamp, written BEFORE turning
# it on so that it lights up at the right level straight away. Without it, Home Assistant sends
# MoveToLevelWithOnOff: the lamp starts from its last level (100 %) then dims to 50 %, a visible flash.
NIVEAU_ALLUMAGE = {"light.a19_cuisine": "number.a19_cuisine_niveau_a_l_allumage",
                   "light.h60a6_salon": "number.h60a6_salon_niveau_a_l_allumage",
                   "light.a19_salle_de_bain": "number.a19_salle_de_bain_niveau_a_l_allumage",
                   "light.a19_wc": "number.a19_wc_niveau_a_l_allumage"}


def allumer(lumiere, pct, kelvin):
    seq = []
    if lumiere in NIVEAU_ALLUMAGE:
        seq.append({"action": "number.set_value", "target": {"entity_id": NIVEAU_ALLUMAGE[lumiere]},
                    "data": {"value": round(pct * 254 / 100)}})
    seq.append({"action": "light.turn_on", "target": {"entity_id": lumiere}})   # plain On: lights up at OnLevel
    seq.append({"action": "light.turn_on", "target": {"entity_id": lumiere},     # lamp already on: set the level
                "data": {"brightness_pct": pct}})
    # No colour temperature is sent: the lamp keeps the colour chosen by hand. `kelvin` is ignored.
    return seq


def lumiere_presence(aid, alias, lumiere, zones, kelvin_jour, film=None, soiree=False, zones_film=(),
                     delai_off=DELAI_OFF, si_sombre=True, prolonge=None, full_off=None):
    """Turn `lumiere` on when one of `zones` sees someone (if it is dark and the light is off), and off once
    every zone has been empty for `delai_off` (DELAI_OFF by default).
    si_sombre: only turn on when it is dark (False for a room with no window).
    film: None = same as Normal; "eteinte" = do nothing in Film mode; (pct, kelvin) = setting in Film mode.
    soiree: True = 100 % and no automatic turn-off in Soirée mode.
    zones_film: zones that turn the light on in Film mode only (walking toward the kitchen).
    full_off: None = same as Normal; "eteinte" = do nothing in Full off mode; (pct, kelvin) = setting in
    Full off mode.
    prolonge: (input_boolean, delay): while the input_boolean is `on`, the turn-off waits `delay` instead of
    `delai_off` (shower mode of the bathroom)."""
    toutes = list(zones) + list(zones_film)
    vide = " and ".join(f"is_state('{z}', 'off')" for z in toutes)
    triggers = [{"trigger": "state", "entity_id": list(zones), "to": "on", "id": "arrivee"},
                {"trigger": "template", "value_template": "{{ " + vide + " }}", "for": delai_off, "id": "depart"}]
    if zones_film:
        triggers.insert(1, {"trigger": "state", "entity_id": list(zones_film), "to": "on", "id": "arrivee_film"})
    if prolonge:
        triggers.append({"trigger": "template", "value_template": "{{ " + vide + " }}", "for": prolonge[1],
                         "id": "depart_long"})

    reglage = []   # setting picked when turning on, from the most specific to the most general
    if isinstance(film, tuple):
        reglage.append({"conditions": [mode_est("Film")], "sequence": allumer(lumiere, *film)})
    if isinstance(full_off, tuple):
        reglage.append({"conditions": [mode_est(FULL_OFF)], "sequence": allumer(lumiere, *full_off)})
    if soiree:
        reglage.append({"conditions": [mode_est("Soirée")], "sequence": allumer(lumiere, 100, kelvin_jour)})
    reglage.append({"conditions": [{"condition": "time", **NUIT}], "sequence": allumer(lumiere, 50, 2700)})

    arrivee = [{"condition": "state", "entity_id": lumiere, "state": "off"}] + ([sombre()] if si_sombre else [])
    eteinte = (["Film"] if film == "eteinte" else []) + ([FULL_OFF] if full_off == "eteinte" else [])
    if eteinte:
        arrivee.insert(0, {"condition": "not", "conditions": [mode_est(*eteinte)]})
    depart = [{"condition": "trigger", "id": "depart"}, {"condition": "state", "entity_id": lumiere, "state": "on"}]
    garde = eteinte + (["Soirée"] if soiree else [])
    if garde:
        depart.append({"condition": "not", "conditions": [mode_est(*garde)]})
    depart_long = []
    if prolonge:
        depart_long = [{"condition": "trigger", "id": "depart_long"}, {"condition": "state", "entity_id": prolonge[0],
                        "state": "on"}] + depart[1:]
        depart.append({"condition": "state", "entity_id": prolonge[0], "state": "off"})

    choix = [{"conditions": [{"condition": "trigger", "id": "arrivee"}] + arrivee,
              "sequence": [{"choose": reglage, "default": allumer(lumiere, 100, kelvin_jour)}]}]
    if zones_film:
        choix.append({"conditions": [{"condition": "trigger", "id": "arrivee_film"}, mode_est("Film")] + arrivee,
                      "sequence": allumer(lumiere, *film) if isinstance(film, tuple) else []})
    choix.append({"conditions": depart, "sequence": [{"action": "light.turn_off", "target": {"entity_id": lumiere}}]})
    if depart_long:
        choix.append({"conditions": depart_long,
                      "sequence": [{"action": "light.turn_off", "target": {"entity_id": lumiere}}]})
    return {
        "id": aid,
        "alias": alias,
        "description": "Eclairage par presence (zones FP2).",
        "mode": "restart",
        "triggers": triggers,
        "conditions": [],
        "actions": [{"choose": choix}],
    }


MODE_SALON = {
    "id": "salon_mode",
    "alias": "Salon - mode film / soiree",
    "description": "Applique le mode du salon et revient a Normal quand le salon est vide.",
    "mode": "queued",
    "triggers": [
        {"trigger": "state", "entity_id": MODE, "to": "Film", "id": "film"},
        {"trigger": "state", "entity_id": MODE, "to": "Soirée", "id": "soiree"},
        {"trigger": "state", "entity_id": MODE, "to": FULL_OFF, "id": "full_off"},
        # Every 5 min instead of an "empty for 30 min" trigger: that one would never fire if the living room
        # was already empty when the mode was picked (from a bedroom, for example).
        {"trigger": "time_pattern", "minutes": "/5", "id": "controle"},
    ],
    "conditions": [],
    "actions": [{"choose": [
        {"conditions": [{"condition": "trigger", "id": "film"}],
         "sequence": [{"action": "light.turn_off", "target": {"entity_id": SALON}}]},
        {"conditions": [{"condition": "trigger", "id": "soiree"}],
         "sequence": allumer(SALON, 100, 3000)},
        # Full off: living room off; the kitchen, if it is on, drops to 10 % right away.
        {"conditions": [{"condition": "trigger", "id": "full_off"}],
         "sequence": [{"action": "light.turn_off", "target": {"entity_id": SALON}},
                      {"choose": [{"conditions": [{"condition": "state", "entity_id": "light.a19_cuisine", "state": "on"}],
                                   "sequence": allumer("light.a19_cuisine", 10, 2700)}]}]},
        {"conditions": [{"condition": "trigger", "id": "controle"}, mode_est("Film", "Soirée"),
                        {"condition": "state", "entity_id": VIDE_SALON, "state": "off", "for": RETOUR_NORMAL}],
         "sequence": [{"action": "input_select.select_option", "target": {"entity_id": MODE},
                       "data": {"option": "Normal"}}]},
    ]}],
}

# --- 4-button remotes (Zigbee2MQTT, "event" mode): sofa, hallway, spare ---------------------------------------
# Same actions on all three: button 1 = Normal, 2 = Film, 3 = Soirée, 4 = Full off. The trigger is an MQTT
# trigger on the topic of the Zigbee2MQTT device name: renaming a device in Zigbee2MQTT breaks its trigger.
TELECOMMANDES = {"canape": "zigbee2mqtt/Interrupteur 4 Boutons - Canapé",
                 "couloir": "zigbee2mqtt/Interrupteur 4 Boutons - Couloir",
                 "libre": "zigbee2mqtt/Interrupteur 4 Boutons - Libre"}
BOUTONS = {"1_single": "Normal", "2_single": "Film", "3_single": "Soirée", "4_single": FULL_OFF}
TELECOMMANDE_CANAPE = {
    "id": "salon_telecommande_canape",   # first id kept, so that no orphan automation stays in Home Assistant
    "alias": "Salon - telecommandes 4 boutons",
    "description": "Boutons 1 / 2 / 3 / 4 des telecommandes du canape, du couloir et « libre » -> mode du salon Normal / "
                   "Film / Soiree / Full off.",
    "mode": "queued",
    "triggers": [{"trigger": "mqtt", "topic": topic, "value_template": "{{ value_json.action }}",
                  "payload": action, "id": action} for topic in TELECOMMANDES.values() for action in BOUTONS],
    "conditions": [],
    "actions": [{"choose": [
        {"conditions": [{"condition": "trigger", "id": action}],
         "sequence": [{"action": "input_select.select_option", "target": {"entity_id": MODE},
                       "data": {"option": mode}}]}
        for action, mode in BOUTONS.items()]}],
}

# Bathroom: ESPHome sensor "presence salle de bain" (LD2410 radar). No brightness condition (no useful daylight
# in the room). The light turns off as soon as the sensor says "nobody": the delay lives in the radar itself
# (`number.presence_salle_de_bain_delai_radar` = 2 s, max gate 3 = 3 m), not in Home Assistant.
# Shower mode: the room is 2.25 x 2.13 m, the sensor is 1.23 m above the floor and 0.93 m from the left wall,
# the 1.68 x 0.69 m bathtub stands against the back wall and the right wall -> more than 1.56 m straight ahead
# of the sensor means "in the shower"; the light then turns off after 30 s (water and the wet curtain make a
# person who does not move harder to detect).
DOUCHE = "input_boolean.douche_salle_de_bain"
DISTANCE_SDB = "sensor.presence_salle_de_bain_distance"
PRESENCE_SDB = "binary_sensor.presence_salle_de_bain_presence"
SEUIL_DOUCHE_CM = 156
SDB = lumiere_presence("sdb_lumiere_presence", "Salle de bain - lumiere de presence", "light.a19_salle_de_bain",
                       [PRESENCE_SDB], 4000, si_sombre=False, delai_off="00:00:00", prolonge=(DOUCHE, "00:00:30"))
SDB_DOUCHE = {
    "id": "sdb_mode_douche",
    "alias": "Salle de bain - mode douche",
    "description": "Passe en mode douche quand la presence est au-dela de 1,56 m (la baignoire), en sort en deca ou "
                   "quand la lumiere s'eteint.",
    "mode": "queued",
    "triggers": [
        # 15 s: when someone leaves, the radar keeps a still trace around 2.0-2.3 m for about 8 s (with 3 s,
        # shower mode came back on by mistake); in the bathtub, the distance stays above 1.56 m all the time
        # (1.65-2.10 m).
        {"trigger": "numeric_state", "entity_id": DISTANCE_SDB, "above": SEUIL_DOUCHE_CM, "for": "00:00:15", "id": "loin"},
        {"trigger": "numeric_state", "entity_id": DISTANCE_SDB, "above": 0, "below": SEUIL_DOUCHE_CM, "for": "00:00:03",
         "id": "pres"},
        {"trigger": "state", "entity_id": "light.a19_salle_de_bain", "to": "off", "id": "eteinte"},
    ],
    "conditions": [],
    "actions": [{"choose": [
        {"conditions": [{"condition": "trigger", "id": "loin"},
                        {"condition": "state", "entity_id": PRESENCE_SDB, "state": "on"}],
         "sequence": [{"action": "input_boolean.turn_on", "target": {"entity_id": DOUCHE}}]},
        {"conditions": [{"condition": "trigger", "id": "pres"},
                        {"condition": "state", "entity_id": PRESENCE_SDB, "state": "on"}],
         "sequence": [{"action": "input_boolean.turn_off", "target": {"entity_id": DOUCHE}}]},
        {"conditions": [{"condition": "trigger", "id": "eteinte"}],
         "sequence": [{"action": "input_boolean.turn_off", "target": {"entity_id": DOUCHE}}]},
    ]}],
}

# WC and hallway: ESPHome node "presence wc et couloir" (XIAO ESP32-S3) with two sub-devices: "Radar WC"
# (LD2410C, 0.2 m resolution, 1.8 m range) and "Radar couloir" (LD2450 above the front door). As in the
# bathroom, the delay lives in the radars, 2 s each (`number.radar_wc_delai_radar`,
# `number.radar_couloir_delai_presence`), not in Home Assistant: nobody stands still in a hallway.
# WC: no brightness condition; hallway: only when it is dark (`sombre()`, lux of the living room FP2).
# The LD2450 also sees for about 20 s someone who has just entered the WC; accepted, people come back fast.
WC = lumiere_presence("wc_lumiere_presence", "WC - lumiere de presence", "light.a19_wc",
                      ["binary_sensor.radar_wc_presence"], 4000, si_sombre=False, delai_off="00:00:00")
COULOIR = lumiere_presence("couloir_lumiere_presence", "Couloir - lumiere de presence", "light.plafonnier_couloir",
                           ["binary_sensor.radar_couloir_presence"], 4000, delai_off="00:00:00")

AUTOMATIONS = [
    SDB,
    SDB_DOUCHE,
    WC,
    COULOIR,
    TELECOMMANDE_CANAPE,
    lumiere_presence("cuisine_lumiere_presence", "Cuisine - lumiere de presence", "light.a19_cuisine",
                     ["binary_sensor.radar_cuisine_zone_cuisine_presence"], 4000,
                     film=(50, 2700), zones_film=APPROCHE_CUISINE, full_off=(10, 2700)),
    # Living room: turns on from the passage strip along the bottom wall (kitchen radar), held by its own zone.
    lumiere_presence("salon_lumiere_presence", "Salon - lumiere de presence", SALON, ZONES_SALON, 3000,
                     film="eteinte", soiree=True, full_off="eteinte"),
    MODE_SALON,
]

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")   # the output has accents; do not depend on the console code page
    print(json.dumps(AUTOMATIONS, ensure_ascii=False))

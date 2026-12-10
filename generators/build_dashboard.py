"""Build the Lovelace configuration of the "Maison" dashboard and print it as JSON on stdout.

Two views: "Maison" (weather, floor plan, one section per room) and "Radars" (the plan in calibration mode
and the tuning cards of the two Aqara FP2). `deploy.sh dashboard` saves the result in Home Assistant.
"""
import json
import sys

# Weather entity shown in the "Dehors" section: replace it with the one of your own weather integration.
WEATHER = "weather.home"


def R(x0, y0, x1, y1):
    """Rectangle as four corners, clockwise from the top left."""
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


PLAN = {
    "type": "custom:maison-plan-card",
    "title": "Appartement",
    "persons": ["person.habitant_1", "person.habitant_2"],
    # Real frame, in metres: x to the right, y down; the TV wall is x = 0, the top wall is y = 0.
    # Partition walls are 7 cm thick: partition lines are their axes, outer walls are their inner faces.
    # Living room + kitchen measured with a tape: 9.15 x 4.6 m, with a 0.8575 x 0.6625 m notch (a pillar) in
    # the top left corner. The kitchen is a block from x 6.4 to 9.15, open to the west; its bottom wall
    # (y 2.475) is solid from x 7.8 to 9.15. A closet is cut into the wall between the kitchen and the
    # hallway (0.70 x 1.85 m). Doors of the WC, the bathroom, bedroom 2 and the entrance are estimated.
    # `bulb` = the lamp, at the centre of each room; `label` = the room name, just below the lamp
    # (hallway: above; WC: beside).
    "rooms": [
        {"id": "salon", "name": "Salon", "label": [2.99, 2.62], "lights": ["light.h60a6_salon"], "bulb": [2.99, 2.07],
         "shape": [[0.8575, 0], [6.4, 0], [6.4, 4.6], [0, 4.6], [0, 0.6625], [0.8575, 0.6625]]},
        {"id": "cuisine", "name": "Cuisine", "shape": R(6.4, 0, 9.15, 2.475), "label": [7.79, 1.71],
         "lights": ["light.a19_cuisine"], "bulb": [7.79, 1.16]},
        {"id": "couloir", "name": "Couloir", "label": [10.57, 1.85], "lights": ["light.plafonnier_couloir"], "bulb": [10.59, 2.3],
         "presence": ["binary_sensor.radar_couloir_presence"],
         "shape": [[6.4, 2.475], [9.15, 2.475], [9.15, 1.885], [9.885, 1.885], [9.885, 0], [11.22, 0],
                   [11.22, 3.085], [10.005, 3.085], [10.005, 3.425], [6.4, 3.425]]},
        {"id": "wc", "name": "WC", "shape": R(11.22, 0, 13.505, 0.935), "label": [12.55, 0.59],
         "presence": ["binary_sensor.radar_wc_presence"],
         "lights": ["light.a19_wc"], "bulb": [12.08, 0.47]},
        {"id": "sdb", "name": "SdB", "shape": R(11.22, 0.935, 13.505, 3.085), "label": [12.3, 2.35],
         "presence": ["binary_sensor.presence_salle_de_bain_presence"],
         "lights": ["light.a19_salle_de_bain"], "bulb": [12.3, 1.8]},
        {"id": "chambre_1", "name": "Ch. 1", "shape": R(6.4, 3.425, 10.005, 5.95), "label": [8.2, 5.16],
         "lights": ["light.a19_chambre_1"], "bulb": [8.2, 4.61]},
        {"id": "chambre_2", "name": "Ch. 2", "shape": R(10.005, 3.085, 13.505, 5.95), "label": [11.78, 5.0],
         "lights": ["light.a19_chambre_2"], "bulb": [11.78, 4.45]},
        {"id": "balcon", "name": "Balcon", "outdoor": True, "shape": R(0.3, 4.6, 5.5, 6.0), "label": [2.9, 5.32],
         "info": ["sensor.snzb02_balcon_temperature", "sensor.snzb02_balcon_humidity"]},
    ],
    "walls": [
        [[10.12, 0], [0.8575, 0], [0.8575, 0.6625], [0, 0.6625], [0, 4.6], [6.4, 4.6], [6.4, 5.95], [13.505, 5.95], [13.505, 0], [10.95, 0]],
        [[7.8, 2.475], [9.15, 2.475], [9.15, 0]],
        [[9.15, 1.885], [9.885, 1.885]],
        [[11.22, 0], [11.22, 0.12]], [[11.22, 0.82], [11.22, 1.07]], [[11.22, 1.77], [11.22, 3.085]],
        [[11.22, 0.935], [13.505, 0.935]],
        # doors: bedroom 1 from x 8.07 to 8.9, bedroom 2 from x 10.18 to 11.01 (estimated)
        [[10.005, 3.085], [10.18, 3.085]], [[11.01, 3.085], [13.505, 3.085]],
        [[6.4, 3.425], [8.07, 3.425]], [[8.9, 3.425], [10.005, 3.425]],
        [[10.005, 3.085], [10.005, 5.95]],
        [[6.4, 3.425], [6.4, 4.6]],
    ],
    # dotted lines: the kitchen is open onto the living room
    "dividers": [[[6.4, 0], [6.4, 3.425]], [[6.4, 2.475], [7.8, 2.475]]],
    # closet cut into the wall, doors on the hallway side (card >= 1.6.0)
    "closets": [R(9.15, 0, 9.885, 1.885)],
    "radars": [
        # pos = the housings, measured with a tape (living room FP2 in the top left notch: 0.19 m from the TV
        # wall, 0.95 m from the top wall; kitchen FP2: 0.28 m from the back wall, 1.665 m from the top wall).
        # heading / scale (depth) / scale_lateral were fitted on a grid of 5 points marked on the floor
        # (1.5,1.2 - 4.0,1.0 - 4.0,3.6 - 7.0,1.3 - 1.5,3.6), each read with a clear line of sight:
        # mean error 0.19 m for the living room, 0.17 m for the kitchen.
        # flip_x: the lateral axis of the FP2 firmware is positive to the left of the sensor.
        {"prefix": "fp2_salon", "name": "Radar salon (FP2)", "pos": [0.19, 0.95], "heading": 8.2, "flip_x": True,
         "scale": 0.98, "scale_lateral": 1.00, "range": 7},
        {"prefix": "fp2_cuisine", "name": "Radar cuisine (FP2)", "pos": [8.87, 1.665], "heading": 181.4, "flip_x": True,
         "scale": 1.02, "scale_lateral": 0.92, "range": 7},
        # Hallway LD2450 (ESPHome node presence-wc-et-couloir) above the front door, looking toward the
        # bedrooms. NOT calibrated: pos is where it was drawn on the plan, heading 90 (straight ahead), the
        # LD2450 X axis taken as positive to the right (to be confirmed; otherwise add flip_x).
        {"prefix": "radar_couloir", "name": "Radar couloir (LD2450)", "pos": [10.56, 0.09], "heading": 90,
         "presence": "binary_sensor.radar_couloir_presence", "max_targets": 3, "range": 6,
         "target_x": "sensor.radar_couloir_cible_{i}_x", "target_y": "sensor.radar_couloir_cible_{i}_y"},
    ],
    "nodes": [
        # Planned and installed sensor nodes. The hallway LD2450 (10.56, 0.09) is in `radars` (card >= 1.7.0).
        {"name": "N1 couloir (LD2450)", "pos": [11.12, 2.95]},
        # LD2410: no X/Y, the person is drawn at `distance` along the axis of the sensor (card >= 1.7.0)
        {"name": "Radar WC (LD2410C)", "pos": [11.33, 0.1], "entity": "binary_sensor.radar_wc_presence",
         "distance": "sensor.radar_wc_distance", "heading": 12, "max": 2.0},
        {"name": "Capteur salle de bain (LD2410)", "pos": [11.3, 1.9], "entity": "binary_sensor.presence_salle_de_bain_presence",
         "distance": "sensor.presence_salle_de_bain_distance", "heading": 0, "max": 2.1},
        {"name": "N4 ch. 2", "pos": [13.39, 3.2]}, {"name": "N5 ch. 1", "pos": [9.9, 3.53]},
    ],
}


def tile(entity, **options):
    return {"type": "tile", "entity": entity, **options}


def heading(text, icon=None):
    return {"type": "heading", "heading": text, **({"icon": icon} if icon else {})}


maison = {
    "title": "Maison", "path": "maison", "icon": "mdi:home", "type": "sections", "max_columns": 4,
    "sections": [
        # Layout: "Dehors" (weather) on 1 column, the plan beside it on 3 columns, then the rooms.
        {"type": "grid", "cards": [
            heading("Dehors", "mdi:weather-partly-cloudy"),
            {"type": "weather-forecast", "entity": WEATHER, "forecast_type": "hourly", "show_forecast": True},
            tile("sensor.snzb02_balcon_temperature", name="Balcon"),
            tile("sensor.snzb02_balcon_humidity", name="Humidité balcon"),
        ]},
        {"type": "grid", "column_span": 3, "cards": [PLAN]},
        {"type": "grid", "cards": [
            heading("Salon", "mdi:sofa"),
            tile("light.h60a6_salon", name="Plafonnier", features=[{"type": "light-brightness"}]),
            tile("automation.salon_lumiere_de_presence", name="Lumière auto"),
            tile("input_select.mode_salon", name="Mode", features=[{"type": "select-options"}]),
            tile("binary_sensor.fp2_salon_presence", name="Présence"),
            tile("sensor.fp2_salon_people_number", name="Personnes"),
            tile("sensor.fp2_salon_illuminance", name="Luminosité"),
        ]},
        {"type": "grid", "cards": [
            heading("Cuisine", "mdi:countertop"),
            tile("light.a19_cuisine", name="Lumière", features=[{"type": "light-brightness"}]),
            tile("automation.cuisine_lumiere_de_presence", name="Lumière auto"),
            tile("binary_sensor.fp2_cuisine_presence", name="Présence"),
            tile("sensor.fp2_cuisine_people_number", name="Personnes"),
            tile("sensor.fp2_cuisine_illuminance", name="Luminosité"),
        ]},
        {"type": "grid", "cards": [
            heading("Couloir", "mdi:door"),
            tile("light.plafonnier_couloir", name="Plafonnier", features=[{"type": "light-brightness"}]),
        ]},
        {"type": "grid", "cards": [
            heading("Salle de bain et WC", "mdi:shower"),
            tile("light.a19_salle_de_bain", name="Lumière SdB", features=[{"type": "light-brightness"}]),
            tile("automation.salle_de_bain_lumiere_de_presence", name="Lumière auto SdB"),
            tile("binary_sensor.presence_salle_de_bain_presence", name="Présence SdB"),
            tile("input_boolean.douche_salle_de_bain", name="Douche"),
            tile("light.a19_wc", name="Lumière WC", features=[{"type": "light-brightness"}]),
        ]},
        {"type": "grid", "cards": [
            heading("Chambres", "mdi:bed"),
            tile("light.a19_chambre_1", name="Lumière ch. 1", features=[{"type": "light-brightness"}]),
            tile("light.a19_chambre_2", name="Lumière ch. 2", features=[{"type": "light-brightness"}]),
        ]},
    ],
}

calib = dict(PLAN, title="Calibrage", show_fov=True, keep_outside=True, persons=[])


def radar_diag(prefix, name):
    """Tuning section of one FP2 (custom:aqara-fp2-card comes with the ESPHome firmware of the FP2)."""
    return {"type": "grid", "cards": [
        heading(name, "mdi:radar"),
        {"type": "custom:aqara-fp2-card", "entity_prefix": f"sensor.{prefix}", "title": name, "flip_x": True},
        tile(f"switch.{prefix}_report_targets", name="Remonter les cibles"),
        tile(f"sensor.{prefix}_target_count", name="Cibles"),
        tile(f"sensor.{prefix}_radar_temperature", name="Température radar"),
        tile(f"button.{prefix}_calibrate_empty_room", name="Calibrer pièce vide"),
        tile(f"light.{prefix}_status_led", name="LED"),
    ]}


radars = {
    "title": "Radars", "path": "radars", "icon": "mdi:radar", "type": "sections", "max_columns": 4,
    "sections": [
        {"type": "grid", "column_span": 2, "cards": [calib]},
        radar_diag("fp2_salon", "Radar salon"),
        radar_diag("fp2_cuisine", "Radar cuisine"),
    ],
}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")   # the output has accents; do not depend on the console code page
    print(json.dumps({"title": "Maison", "views": [maison, radars]}, ensure_ascii=False))

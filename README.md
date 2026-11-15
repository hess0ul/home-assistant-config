# Home Assistant config

**English** · [Français](README.fr.md)

The Home Assistant side of [home](https://github.com/hess0ul/home): the floor-plan card with people and lights, the automations of each room, the party mode. The sensors come from the other repositories; the rules live here.

> **Status: planned.** No config published yet: this page holds what it will do and the rules already decided.

## What it will hold

- **Floor-plan card:** the flat plan with the people detected (X / Y of the LD2450 and FP2 targets) and the lights that are on.
- **Areas:** one Home Assistant area per room, as tinted on the plan of [home](https://github.com/hess0ul/home).
- **Room automations:** lights on as soon as someone is there, off a set time after the room empties.
- **Bedroom night rule:** between 20:00 and 08:00, someone in bed and alone in the room means lights off, with no delay ([bed-occupancy-sensor](https://github.com/hess0ul/bed-occupancy-sensor)). Entries and exits at the door counted, for the desk at the back of the room.
- **Party mode:** evenings with 8 to 12 people, mostly in the living room: everything on in the living room.
- **The sofa as a third bedroom** when someone sleeps on it.

## Inputs

| Source | Gives | Repository |
|---|---|---|
| LD2410C / LD2450 radars on ESPHome | presence, distance, X / Y of up to 3 targets | [mmwave-presence-enclosures](https://github.com/hess0ul/mmwave-presence-enclosures) |
| Aqara FP2 on ESPHome | zones, X / Y of up to 5 targets | [aqara-fp2-esphome](https://github.com/hess0ul/aqara-fp2-esphome) |
| Bed load cells | 0, 1 or 2 people in bed | [bed-occupancy-sensor](https://github.com/hess0ul/bed-occupancy-sensor) |
| Existing Zigbee / Thread sensors | | |

## No secrets here

`secrets.yaml`, `.storage/`, the databases, the logs and the backups are in `.gitignore`. Anything sensitive goes through `!secret`, and `secrets.yaml` is never committed.

## To do

- [ ] Floor-plan card.
- [ ] Areas and room automations.
- [ ] Bedroom night rule and door counting.
- [ ] Party mode.

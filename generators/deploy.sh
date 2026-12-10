#!/usr/bin/env bash
# Deploy the floor plan card, the dashboard and the automations to Home Assistant.
#
# Usage: bash deploy.sh [card|dashboard|automations|all]
#
# Environment variables:
#   HA_URL                   base address of Home Assistant, for example http://homeassistant.local:8123  (required)
#   HA_TOKEN_FILE            file that holds a long-lived access token, and nothing else                  (required)
#   LOVELACE_RESOURCE_ID     id of the Lovelace resource of the card (needed for "card", see the README)
#   HA_DASHBOARD_URL_PATH    url_path of the dashboard to overwrite (needed for "dashboard")
#   HA_CARD_DIR              folder of the card on Home Assistant (default /homeassistant/www/maison,
#                            served as /local/maison/)
#   PYTHON                   Python 3 command (default python3)
#
# "card" needs the File editor add-on, started. "dashboard" REPLACES the whole dashboard.
set -euo pipefail
export MSYS_NO_PATHCONV=1           # Git Bash: do not rewrite /homeassistant/... into a Windows path
cd "$(dirname "$0")"
what="${1:-all}"

: "${HA_URL:?set HA_URL, for example http://homeassistant.local:8123}"
: "${HA_TOKEN_FILE:?set HA_TOKEN_FILE to the file that holds your long-lived access token}"
export HA_URL="${HA_URL%/}" HA_TOKEN_FILE
PYTHON="${PYTHON:-python3}"
CARD=../www/maison-plan-card.js
CARD_DIR="${HA_CARD_DIR:-/homeassistant/www/maison}"
CARD_URL="/local/${CARD_DIR##*/www/}/maison-plan-card.js"

case "$what" in card|dashboard|automations|all) ;; *) echo "usage: bash deploy.sh [card|dashboard|automations|all]" >&2; exit 2 ;; esac

if [[ "$what" == card || "$what" == all ]]; then
  : "${LOVELACE_RESOURCE_ID:?set LOVELACE_RESOURCE_ID (list the resources with: node ha.mjs '{\"type\":\"lovelace/resources\"}')}"
  ver=$(sed -n "s/^const VERSION = '\(.*\)';/\1/p" "$CARD")
  node fe.mjs save "$CARD_DIR/maison-plan-card.js" "$CARD"
  # Read the file back and compare, then change the ?v= of the resource so that browsers reload the card.
  curl -fsS "$HA_URL$CARD_URL?v=$ver" | cmp - "$CARD"
  node ha.mjs "{\"type\":\"lovelace/resources/update\",\"resource_id\":\"$LOVELACE_RESOURCE_ID\",\"res_type\":\"module\",\"url\":\"$CARD_URL?v=$ver\"}"
  echo "card $ver deployed"
fi

if [[ "$what" == dashboard || "$what" == all ]]; then
  : "${HA_DASHBOARD_URL_PATH:?set HA_DASHBOARD_URL_PATH to the url_path of your dashboard}"
  export HA_DASHBOARD_URL_PATH
  msg=$("$PYTHON" -X utf8 build_dashboard.py | "$PYTHON" -X utf8 -c "import json,os,sys;print(json.dumps({'type':'lovelace/config/save','url_path':os.environ['HA_DASHBOARD_URL_PATH'],'config':json.load(sys.stdin)}))")
  node ha.mjs "$msg"
  echo "dashboard $HA_DASHBOARD_URL_PATH saved"
fi

if [[ "$what" == automations || "$what" == all ]]; then
  # One POST /api/config/automation/config/<id> per automation: Home Assistant rewrites automations.yaml and reloads.
  "$PYTHON" -X utf8 build_automations.py | "$PYTHON" -X utf8 -c "
import json, os, sys, urllib.request
base = os.environ['HA_URL']
tok = open(os.path.expanduser(os.environ['HA_TOKEN_FILE'])).read().strip()
for a in json.load(sys.stdin):
    req = urllib.request.Request(base + '/api/config/automation/config/' + a['id'],
        data=json.dumps(a).encode(), method='POST',
        headers={'Authorization': 'Bearer ' + tok, 'Content-Type': 'application/json'})
    print(a['id'], urllib.request.urlopen(req).read().decode())
"
fi
